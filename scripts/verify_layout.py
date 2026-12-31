"""Automated multi-viewport, multi-state geometric collision checks for ChanYue.

Covers:
1. Reading flow on 360x780, 390x844, 1280x800 (no overflow, header spacing,
   standard paragraph/line breaks, centered verses/mantra).
2. Scroll state machine on 390x844 (/jingangjing/chapter_3 at scrollY=55/180/100).
3. Cellular network + listening mode on 360x780, 390x844, 1280x800
   (traffic notice badge vs audio player gap and width).
4. WeChat in-app browser UA on 360x780, 390x844
   (banner / topbar / header stacking and dismiss recovery).
"""

import os
import subprocess
import sys
import time
import urllib.request

from playwright.sync_api import sync_playwright

PORT = 4179
BASE_URL = f"http://127.0.0.1:{PORT}"
WECHAT_UA = (
    "Mozilla/5.0 (Linux; Android 13; M2102K1C) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Version/4.0 Chrome/116.0.0.0 Mobile Safari/537.36 "
    "MicroMessenger/8.0.49.2600"
)
CELLULAR_INIT_SCRIPT = """
(() => {
  const fakeConn = {
    type: 'cellular',
    saveData: false,
    addEventListener() {},
    removeEventListener() {},
  };
  try {
    Object.defineProperty(Navigator.prototype, 'connection', {
      get: () => fakeConn,
      configurable: true,
    });
  } catch (e) {
    Object.defineProperty(navigator, 'connection', {
      get: () => fakeConn,
      configurable: true,
    });
  }
})();
"""


def wait_for_server(url, timeout=20.0):
    """Poll preview server until it serves HTTP 200."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError(f"Preview server did not start at {url} within {timeout}s")


def start_preview_server():
    """Start Vite preview server on dedicated local port."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cmd = ["npx", "vite", "preview", "--port", str(PORT), "--strictPort", "--host", "127.0.0.1"]
    proc = subprocess.Popen(
        cmd,
        cwd=root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        shell=(os.name == "nt"),
    )
    wait_for_server(BASE_URL)
    return proc


def stop_process_tree(proc):
    """Terminate preview server and any spawned child node processes."""
    if not proc or proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def launch_browser(p):
    """Launch Playwright browser, falling back to system Chrome or Edge."""
    attempts = [
        {"headless": True},
        {"headless": True, "channel": "chrome"},
        {"headless": True, "channel": "msedge"},
    ]
    last_err = None
    for kwargs in attempts:
        try:
            return p.chromium.launch(**kwargs)
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Unable to launch any Chromium/Chrome/Edge browser: {last_err}")


def assert_cond(failures, label, cond, detail):
    if cond:
        print(f"  PASS {label}")
    else:
        msg = f"  FAIL {label}: {detail}"
        print(msg)
        failures.append(msg)


def wait_reader_ready(page, url):
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector(".sutra-paragraph", timeout=8000)
    page.wait_for_timeout(750)


def check_reading_matrix(browser, failures):
    print("[1/4] Reading mode matrix (360x780, 390x844, 1280x800)")
    viewports = [(360, 780), (390, 844), (1280, 800)]
    routes = ["/", "/jingangjing/chapter_1", "/jingangjing/chapter_3", "/jingangjing/chapter_13", "/xinjing/chapter_1", "/dizangjing/chapter_12"]

    for w, h in viewports:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        tag = f"{w}x{h}"

        for route in routes:
            page.goto(f"{BASE_URL}{route}", wait_until="domcontentloaded")
            if route == "/":
                page.wait_for_selector(".home-header", timeout=8000)
                page.wait_for_timeout(450)
            else:
                page.wait_for_selector(".sutra-paragraph", timeout=8000)
                page.wait_for_timeout(750)

            overflow = page.evaluate("() => ({ sw: document.documentElement.scrollWidth, iw: window.innerWidth })")
            assert_cond(
                failures,
                f"{tag} {route} no-horizontal-overflow",
                overflow["sw"] <= overflow["iw"],
                f"scrollWidth={overflow['sw']} > innerWidth={overflow['iw']}",
            )

            if route == "/jingangjing/chapter_3":
                m = page.evaluate(
                    """() => {
                      const tb = document.querySelector('.reader-topbar').getBoundingClientRect();
                      const badge = document.querySelector('.book-badge').getBoundingClientRect();
                      const btns = [...document.querySelectorAll('.nav-top-btn')].map(b => {
                        const r = b.getBoundingClientRect();
                        return { text: b.innerText.trim(), top: r.top, bottom: r.bottom, left: r.left, right: r.right };
                      });
                      const lines = [...document.querySelectorAll('.sutra-line')];
                      return {
                        tbBottom: tb.bottom,
                        badgeTop: badge.top,
                        btns,
                        pCount: document.querySelectorAll('.sutra-paragraph').length,
                        lCount: lines.length,
                        allBlock: lines.every(el => getComputedStyle(el).display === 'block'),
                      };
                    }"""
                )
                assert_cond(failures, f"{tag} ch3 paragraph-count=2", m["pCount"] == 2, f"got {m['pCount']}")
                assert_cond(failures, f"{tag} ch3 line-count=7", m["lCount"] == 7, f"got {m['lCount']}")
                assert_cond(failures, f"{tag} ch3 lines-display-block", m["allBlock"], "not all .sutra-line are block")

                btns = m["btns"]
                same_row = len(btns) == 3 and all(abs(b["top"] - btns[0]["top"]) < 2 for b in btns)
                assert_cond(failures, f"{tag} ch3 topbar-buttons-same-row", same_row, f"btns={btns}")
                if len(btns) == 3:
                    g1 = btns[1]["left"] - btns[0]["right"]
                    g2 = btns[2]["left"] - btns[1]["right"]
                    assert_cond(failures, f"{tag} ch3 topbar-button-gaps>=8", g1 >= 8 and g2 >= 8, f"g1={g1:.1f}, g2={g2:.1f}")
                    btn_gap = m["badgeTop"] - btns[0]["bottom"]
                    if (w, h) == (390, 844):
                        assert_cond(failures, f"{tag} ch3 btn-to-badge>=42", btn_gap >= 42, f"gap={btn_gap:.1f}")
                tb_gap = m["badgeTop"] - m["tbBottom"]
                assert_cond(failures, f"{tag} ch3 topbar-to-badge>=30", tb_gap >= 30, f"gap={tb_gap:.1f}")

                pm = page.evaluate(
                    """() => {
                      const puncts = [...document.querySelectorAll('.sutra-punct')];
                      const sampleChar = document.querySelector('.sutra-char');
                      const charFs = parseFloat(getComputedStyle(sampleChar).fontSize);
                      let sizeMismatch = null;
                      let lightWeight = null;
                      let prevOverlap = null;
                      let nextOverlap = null;
                      for (const p of puncts) {
                        const cs = getComputedStyle(p);
                        const fs = parseFloat(cs.fontSize);
                        if (Math.abs(fs - charFs) >= 0.5 && !sizeMismatch) {
                          sizeMismatch = `${p.textContent}: ${fs} vs ${charFs}`;
                        }
                        if (parseInt(cs.fontWeight, 10) < 600 && !lightWeight) {
                          lightWeight = `${p.textContent}: ${cs.fontWeight}`;
                        }
                        if (p.classList.contains('trailing')) {
                          const pr = p.getBoundingClientRect();
                          const unit = p.closest('.sutra-glyph-unit');
                          const prevEl = unit?.querySelector('.sutra-char');
                          if (prevEl && !p.previousElementSibling?.classList.contains('trailing')) {
                            const cr = prevEl.getBoundingClientRect();
                            if (pr.left < cr.right - 2 && !prevOverlap) {
                              prevOverlap = `${p.textContent} left=${pr.left.toFixed(1)} prevRight=${cr.right.toFixed(1)}`;
                            }
                          }
                          const allUnits = [...unit.closest('.sutra-line').querySelectorAll('.sutra-glyph-unit')];
                          const ui = allUnits.indexOf(unit);
                          const nextUnit = ui >= 0 && ui + 1 < allUnits.length ? allUnits[ui + 1] : null;
                          const nextChar = nextUnit?.querySelector('.sutra-char');
                          if (nextChar) {
                            const nr = nextChar.getBoundingClientRect();
                            if (Math.abs(nr.top - pr.top) < 12 && nr.left < pr.right - 1 && !nextOverlap) {
                              nextOverlap = `${p.textContent} right=${pr.right.toFixed(1)} nextLeft=${nr.left.toFixed(1)}`;
                            }
                          }
                        }
                      }
                      return { count: puncts.length, sizeMismatch, lightWeight, prevOverlap, nextOverlap };
                    }"""
                )
                assert_cond(failures, f"{tag} ch3 punct-size-matches-char", pm["count"] > 0 and not pm["sizeMismatch"], f"got {pm}")
                assert_cond(failures, f"{tag} ch3 punct-weight>=600", not pm["lightWeight"], f"got {pm}")
                assert_cond(failures, f"{tag} ch3 punct-no-prev-overlap", not pm["prevOverlap"], f"got {pm}")
                assert_cond(failures, f"{tag} ch3 punct-no-next-overlap", not pm["nextOverlap"], f"got {pm}")

            elif route == "/jingangjing/chapter_13":
                bm = page.evaluate(
                    """() => {
                      const puncts = [...document.querySelectorAll('.sutra-punct')];
                      const hasOpen = puncts.some(p => p.textContent === '《');
                      const hasClose = puncts.some(p => p.textContent === '》');
                      const sampleChar = document.querySelector('.sutra-char');
                      const charFs = parseFloat(getComputedStyle(sampleChar).fontSize);
                      let sizeMismatch = null;
                      let prevOverlap = null;
                      let nextOverlap = null;
                      for (const p of puncts) {
                        const fs = parseFloat(getComputedStyle(p).fontSize);
                        if (Math.abs(fs - charFs) >= 0.5 && !sizeMismatch) {
                          sizeMismatch = `${p.textContent}: ${fs} vs ${charFs}`;
                        }
                        if (p.classList.contains('trailing')) {
                          const pr = p.getBoundingClientRect();
                          const unit = p.closest('.sutra-glyph-unit');
                          const prevEl = unit?.querySelector('.sutra-char');
                          if (prevEl && !p.previousElementSibling?.classList.contains('trailing')) {
                            const cr = prevEl.getBoundingClientRect();
                            if (pr.left < cr.right - 2 && !prevOverlap) {
                              prevOverlap = `${p.textContent} left=${pr.left.toFixed(1)} prevRight=${cr.right.toFixed(1)}`;
                            }
                          }
                          const allUnits = [...unit.closest('.sutra-line').querySelectorAll('.sutra-glyph-unit')];
                          const ui = allUnits.indexOf(unit);
                          const nextUnit = ui >= 0 && ui + 1 < allUnits.length ? allUnits[ui + 1] : null;
                          const nextChar = nextUnit?.querySelector('.sutra-char');
                          if (nextChar) {
                            const nr = nextChar.getBoundingClientRect();
                            if (Math.abs(nr.top - pr.top) < 12 && nr.left < pr.right - 1 && !nextOverlap) {
                              nextOverlap = `${p.textContent} right=${pr.right.toFixed(1)} nextLeft=${nr.left.toFixed(1)}`;
                            }
                          }
                        }
                      }
                      return { hasOpen, hasClose, sizeMismatch, prevOverlap, nextOverlap };
                    }"""
                )
                assert_cond(failures, f"{tag} ch13 book-title-marks-present", bm["hasOpen"] and bm["hasClose"], f"got {bm}")
                assert_cond(failures, f"{tag} ch13 punct-size-matches-char", not bm["sizeMismatch"], f"got {bm}")
                assert_cond(failures, f"{tag} ch13 punct-no-prev-overlap", not bm["prevOverlap"], f"got {bm}")
                assert_cond(failures, f"{tag} ch13 punct-no-next-overlap", not bm["nextOverlap"], f"got {bm}")

            elif route == "/jingangjing/chapter_1":
                m = page.evaluate(
                    """() => {
                      const grand = document.querySelector('.book-grand-title').getBoundingClientRect();
                      const author = document.querySelector('.sutra-author').getBoundingClientRect();
                      const hero = document.querySelector('.chapter-hero-title').getBoundingClientRect();
                      return {
                        grandToAuthor: author.top - grand.bottom,
                        authorToHero: hero.top - author.bottom,
                      };
                    }"""
                )
                assert_cond(failures, f"{tag} ch1 grand-to-author>=12", m["grandToAuthor"] >= 12, f"got {m['grandToAuthor']:.1f}")
                assert_cond(failures, f"{tag} ch1 author-to-hero>=16", m["authorToHero"] >= 16, f"got {m['authorToHero']:.1f}")

            elif route == "/xinjing/chapter_1":
                m = page.evaluate(
                    """() => {
                      const paras = [...document.querySelectorAll('.sutra-paragraph')];
                      const last = paras[paras.length - 1];
                      return {
                        pCount: paras.length,
                        lastIsVerse: last?.classList.contains('is-verse') || false,
                        lastLines: last ? last.querySelectorAll('.sutra-line').length : 0,
                      };
                    }"""
                )
                assert_cond(failures, f"{tag} xinjing paragraph-count=7", m["pCount"] == 7, f"got {m['pCount']}")
                assert_cond(failures, f"{tag} xinjing mantra-verse-4-lines", m["lastIsVerse"] and m["lastLines"] == 4, f"got {m}")

            elif route == "/dizangjing/chapter_12":
                m = page.evaluate(
                    """() => {
                      const verses = [...document.querySelectorAll('.sutra-paragraph.is-verse')];
                      const line = verses[0]?.querySelector('.sutra-line');
                      return {
                        verseCount: verses.length,
                        firstLineJustify: line ? getComputedStyle(line).justifyContent : null,
                      };
                    }"""
                )
                assert_cond(
                    failures,
                    f"{tag} dz12 centered-verses",
                    m["verseCount"] >= 1 and m["firstLineJustify"] == "center",
                    f"got {m}",
                )

        ctx.close()


def check_scroll_state_machine(browser, failures):
    print("[2/4] Mobile scroll state machine (390x844 /jingangjing/chapter_3)")
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    wait_reader_ready(page, f"{BASE_URL}/jingangjing/chapter_3")

    def sample_at(y, wait_ms=400):
        page.evaluate(f"window.scrollTo({{ top: {y}, behavior: 'instant' }})")
        page.wait_for_timeout(wait_ms)
        return page.evaluate(
            """() => {
              const tb = document.querySelector('.reader-topbar');
              const r = tb.getBoundingClientRect();
              const cs = getComputedStyle(tb);
              return {
                y: window.scrollY,
                cls: tb.className,
                bg: cs.backgroundColor,
                blur: cs.backdropFilter,
                opacity: cs.opacity,
                bottom: r.bottom,
              };
            }"""
        )

    s55 = sample_at(55)
    assert_cond(
        failures,
        "scrollY=55 topbar-opaque",
        "is-scrolled" in s55["cls"] and s55["bg"] == "rgb(10, 10, 15)" and s55["blur"] == "none",
        f"got {s55}",
    )

    s180 = sample_at(180)
    assert_cond(
        failures,
        "scrollY=180 topbar-fully-hidden",
        "is-hidden" in s180["cls"] and s180["opacity"] == "0" and s180["bottom"] <= 1,
        f"got {s180}",
    )

    s100 = sample_at(100)
    assert_cond(
        failures,
        "scrollY=100 topbar-restored",
        "is-hidden" not in s100["cls"] and s100["opacity"] == "1" and s100["bottom"] > 48,
        f"got {s100}",
    )
    ctx.close()


def check_cellular_listening(browser, failures):
    print("[3/4] Cellular + listening mode (360x780, 390x844, 1280x800)")
    viewports = [(360, 780), (390, 844), (1280, 800)]
    routes = ["/jingangjing/chapter_9?mode=listening", "/dizangjing/chapter_1?mode=listening"]

    for w, h in viewports:
        ctx = browser.new_context(viewport={"width": w, "height": h})
        ctx.add_init_script(CELLULAR_INIT_SCRIPT)
        page = ctx.new_page()
        tag = f"{w}x{h}"

        for route in routes:
            page.goto(f"{BASE_URL}{route}", wait_until="domcontentloaded")
            page.wait_for_selector(".traffic-notice-badge", timeout=6000)
            page.wait_for_timeout(500)
            m = page.evaluate(
                """() => {
                  const br = document.querySelector('.traffic-notice-badge').getBoundingClientRect();
                  const pr = document.querySelector('.audio-player').getBoundingClientRect();
                  return {
                    gap: pr.top - br.bottom,
                    badgeW: br.width,
                    playerW: pr.width,
                    playerBottom: pr.bottom,
                    ih: window.innerHeight,
                    sw: document.documentElement.scrollWidth,
                    iw: window.innerWidth,
                  };
                }"""
            )
            assert_cond(failures, f"{tag} {route} badge-player-gap>=9.5", m["gap"] >= 9.5, f"gap={m['gap']:.2f}")
            assert_cond(failures, f"{tag} {route} badge-fits-player", m["badgeW"] <= m["playerW"] + 1, f"badgeW={m['badgeW']:.1f}, playerW={m['playerW']:.1f}")
            assert_cond(failures, f"{tag} {route} player-in-viewport", m["playerBottom"] <= m["ih"] + 0.5, f"bottom={m['playerBottom']:.1f}, ih={m['ih']}")
            assert_cond(failures, f"{tag} {route} no-overflow", m["sw"] <= m["iw"], f"sw={m['sw']} > iw={m['iw']}")

        ctx.close()


def check_wechat_banner(browser, failures):
    print("[4/4] WeChat in-app browser banner (360x780, 390x844)")
    for w, h in [(360, 780), (390, 844)]:
        ctx = browser.new_context(viewport={"width": w, "height": h}, user_agent=WECHAT_UA)
        page = ctx.new_page()
        tag = f"{w}x{h}"

        # Home page
        page.goto(f"{BASE_URL}/", wait_until="domcontentloaded")
        page.evaluate("localStorage.clear()")
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector(".wechat-notice-banner", timeout=6000)
        page.wait_for_timeout(450)
        hm = page.evaluate(
            """() => {
              const br = document.querySelector('.wechat-notice-banner').getBoundingClientRect();
              const hr = document.querySelector('.home-header').getBoundingClientRect();
              return {
                bannerBottom: br.bottom,
                headerTop: hr.top,
                gap: hr.top - br.bottom,
                sw: document.documentElement.scrollWidth,
                iw: window.innerWidth,
              };
            }"""
        )
        assert_cond(failures, f"{tag} wechat home header-gap>=20", hm["gap"] >= 20, f"got {hm}")
        assert_cond(failures, f"{tag} wechat home no-overflow", hm["sw"] <= hm["iw"], f"got {hm}")

        # Reader page
        wait_reader_ready(page, f"{BASE_URL}/jingangjing/chapter_3")
        page.wait_for_selector(".wechat-notice-banner", timeout=6000)
        page.wait_for_timeout(400)
        rm = page.evaluate(
            """() => {
              const br = document.querySelector('.wechat-notice-banner').getBoundingClientRect();
              const tr = document.querySelector('.reader-topbar').getBoundingClientRect();
              const bad = document.querySelector('.book-badge').getBoundingClientRect();
              return {
                bannerBottom: br.bottom,
                topbarTop: tr.top,
                topbarBottom: tr.bottom,
                badgeTop: bad.top,
                sw: document.documentElement.scrollWidth,
                iw: window.innerWidth,
              };
            }"""
        )
        assert_cond(failures, f"{tag} wechat ch3 topbar-below-banner", rm["topbarTop"] >= rm["bannerBottom"] - 1, f"got {rm}")
        assert_cond(failures, f"{tag} wechat ch3 badge-below-topbar>=30", rm["badgeTop"] >= rm["topbarBottom"] + 30, f"got {rm}")
        assert_cond(failures, f"{tag} wechat ch3 no-overflow", rm["sw"] <= rm["iw"], f"got {rm}")

        # Dismiss banner and verify recovery
        page.click(".notice-close-btn")
        page.wait_for_timeout(400)
        after = page.evaluate(
            """() => {
              const cssVar = getComputedStyle(document.documentElement).getPropertyValue('--wechat-banner-h').trim();
              const tr = document.querySelector('.reader-topbar').getBoundingClientRect();
              return { cssVar, topbarTop: tr.top };
            }"""
        )
        assert_cond(
            failures,
            f"{tag} wechat dismiss-resets-topbar",
            after["cssVar"] == "0px" and after["topbarTop"] <= 1,
            f"got {after}",
        )

        ctx.close()


def main():
    failures = []
    proc = start_preview_server()
    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            try:
                check_reading_matrix(browser, failures)
                check_scroll_state_machine(browser, failures)
                check_cellular_listening(browser, failures)
                check_wechat_banner(browser, failures)
            finally:
                browser.close()
    finally:
        stop_process_tree(proc)

    if failures:
        print(f"\nLayout verification FAILED ({len(failures)} checks failed).")
        sys.exit(1)
    print("\nALL LAYOUT VERIFICATION CHECKS PASSED.")


if __name__ == "__main__":
    main()
