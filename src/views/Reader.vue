<script setup>
import { ref, onMounted, onUnmounted, watch, shallowRef, computed, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import SutraHeader from '../components/SutraHeader.vue'
import ModeSelector from '../components/ModeSelector.vue'
import SutraBody from '../components/SutraBody.vue'
import AudioPlayer from '../components/AudioPlayer.vue'
import SearchModal from '../components/SearchModal.vue'
import { useAudioSync } from '../composables/useAudioSync.js'
import { useNetworkNotice } from '../composables/useNetworkNotice.js'

const route = useRoute()
const router = useRouter()

const bookMeta = shallowRef(null)
const chapterData = shallowRef(null)
const mode = ref(route.query.mode || 'reading')
const showDrawer = ref(false)
const isLoading = ref(true)
const isSearchOpen = ref(false)

function extractText(val) {
  if (!val) return ''
  if (typeof val === 'string') return val
  if (Array.isArray(val)) {
    return val.map(item => typeof item === 'object' ? item.text : item).join('')
  }
  return String(val)
}

const bookId = computed(() => route.params.bookId)
const chapterId = computed(() => route.params.chapterId || 'chapter_1')

const { getTrafficNotice } = useNetworkNotice()
const currentTrafficNotice = computed(() => getTrafficNotice(bookId.value))

const activeParagraphs = computed(() => chapterData.value?.paragraphs || [])
const paragraphsRef = activeParagraphs

function getVoiceAudioUrl(rawUrl) {
  return rawUrl || ''
}

function resolveChapterAudioUrl(chData, meta, bId, chId) {
  if (chData?.audioUrl) return chData.audioUrl
  if (meta?.audioUrl && (!meta.chapters || meta.chapters.length <= 1)) {
    return meta.audioUrl
  }
  if (bId === 'xinjing') return '/audio/xinjing.mp3'
  return `/audio/${bId}/${chId}.mp3`
}

const {
  currentTime,
  duration,
  isPlaying,
  currentParagraphId,
  progress,
  loadAudio,
  play,
  toggle,
  pause,
  seekByPercent,
  updateMediaSession,
  playNextTrack,
  switchVoiceTrack,
  resetAudio,
} = useAudioSync(paragraphsRef, {
  getCurrentAudioUrl: () => resolveChapterAudioUrl(chapterData.value, bookMeta.value, bookId.value, chapterId.value),
  onEnded: () => {
    // 播完单品自然停止
  },
  onNext: () => goToNextChapter(),
  onPrev: () => goToPrevChapter()
})

const isTopbarHidden = ref(false)
let lastScrollY = 0

function handleWindowScroll() {
  const currentY = window.scrollY
  if (currentY > 120 && currentY > lastScrollY + 15) {
    isTopbarHidden.value = true
  } else if (currentY < lastScrollY - 15 || currentY < 80) {
    isTopbarHidden.value = false
  }
  lastScrollY = currentY
}

function handleShortcut(e) {
  if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
    e.preventDefault()
    isSearchOpen.value = true
  }
}

onMounted(() => {
  window.addEventListener('scroll', handleWindowScroll, { passive: true })
  window.addEventListener('keydown', handleShortcut)
  checkNavOverflow()
  setupNavObserver()
  if (typeof document !== 'undefined' && document.fonts && document.fonts.ready) {
    document.fonts.ready.then(() => checkNavOverflow())
  }
  window.addEventListener('resize', checkNavOverflow, { passive: true })
})

onUnmounted(() => {
  if (autoPlayTimer) clearTimeout(autoPlayTimer)
  window.removeEventListener('scroll', handleWindowScroll)
  window.removeEventListener('keydown', handleShortcut)
  window.removeEventListener('resize', checkNavOverflow)
  if (navResizeObserver) {
    navResizeObserver.disconnect()
    navResizeObserver = null
  }
})

// --- Scroll to Top Helper ---
function scrollToTop() {
  window.scrollTo({ top: 0, left: 0, behavior: 'instant' })
  if (document.documentElement) document.documentElement.scrollTop = 0
  if (document.body) document.body.scrollTop = 0
  const sutraBody = document.querySelector('.sutra-body')
  if (sutraBody) {
    sutraBody.scrollTop = 0
  }
}

// --- Interaction & UI Hide Logic ---
function goBack() {
  router.push('/')
}

function toggleDrawer() {
  showDrawer.value = !showDrawer.value
}

function selectChapter(id) {
  showDrawer.value = false
  resetAudio()
  scrollToTop()
  if (typeof document !== 'undefined' && document.activeElement && typeof document.activeElement.blur === 'function') {
    document.activeElement.blur()
  }
  router.push({ path: `/${bookId.value}/${id}`, query: { mode: mode.value } })
}

const prevChapter = computed(() => {
  if (!bookMeta.value || !bookMeta.value.chapters) return null
  const chapters = bookMeta.value.chapters
  const currentIndex = chapters.findIndex(c => (c.id || c.chapterId) === chapterId.value)
  if (currentIndex > 0) return chapters[currentIndex - 1]
  return null
})

const nextChapter = computed(() => {
  if (!bookMeta.value || !bookMeta.value.chapters) return null
  const chapters = bookMeta.value.chapters
  const currentIndex = chapters.findIndex(c => (c.id || c.chapterId) === chapterId.value)
  if (currentIndex >= 0 && currentIndex < chapters.length - 1) {
    const next = chapters[currentIndex + 1]
    if (next && !next.isUpcoming) return next
  }
  return null
})

const prevTrackRef = ref(null)
const nextTrackRef = ref(null)
const prevTitleRef = ref(null)
const nextTitleRef = ref(null)
const isPrevTitleOverflow = ref(false)
const isNextTitleOverflow = ref(false)

let navResizeObserver = null

function checkNavOverflow() {
  nextTick(() => {
    if (prevTrackRef.value && prevTitleRef.value) {
      const unit = prevTitleRef.value.querySelector('.nav-title-unit')
      if (unit) {
        const unitWidth = unit.scrollWidth || unit.getBoundingClientRect().width
        const trackWidth = prevTrackRef.value.clientWidth
        isPrevTitleOverflow.value = unitWidth > (trackWidth + 1)
      }
    } else {
      isPrevTitleOverflow.value = false
    }

    if (nextTrackRef.value && nextTitleRef.value) {
      const unit = nextTitleRef.value.querySelector('.nav-title-unit')
      if (unit) {
        const unitWidth = unit.scrollWidth || unit.getBoundingClientRect().width
        const trackWidth = nextTrackRef.value.clientWidth
        isNextTitleOverflow.value = unitWidth > (trackWidth + 1)
      }
    } else {
      isNextTitleOverflow.value = false
    }
  })
}

function setupNavObserver() {
  if (typeof ResizeObserver !== 'undefined') {
    if (!navResizeObserver) {
      navResizeObserver = new ResizeObserver(() => {
        checkNavOverflow()
      })
    }
    navResizeObserver.disconnect()
    if (prevTrackRef.value) navResizeObserver.observe(prevTrackRef.value)
    if (nextTrackRef.value) navResizeObserver.observe(nextTrackRef.value)
  }
}

watch([chapterId, prevChapter, nextChapter], () => {
  nextTick(() => {
    checkNavOverflow()
    setupNavObserver()
  })
})

let isAutoPlayingNext = false

function goToNextChapter(isAutoPlay = false) {
  if (nextChapter.value) {
    if (isAutoPlay || isPlaying.value) isAutoPlayingNext = true
    selectChapter(nextChapter.value.id || nextChapter.value.chapterId)
  }
}

function goToPrevChapter() {
  if (prevChapter.value) {
    if (isPlaying.value) isAutoPlayingNext = true
    selectChapter(prevChapter.value.id || prevChapter.value.chapterId)
  }
}

watch([bookId, chapterId], async ([newBookId, newChapterId], [oldBookId, oldChapterId]) => {
  if (newBookId !== oldBookId) {
    await loadBookData()
  }
  if (newChapterId !== oldChapterId || newBookId !== oldBookId) {
    await loadChapterData()
  }
})

// --- Data Loading ---
async function loadBookData() {
  try {
    const metaModule = await import(`../data/${bookId.value}/index.json`)
    bookMeta.value = metaModule.default || metaModule
  } catch (err) {
    console.error('Failed to load book metadata', err)
    router.push('/')
  }
}

async function loadChapterData() {
  isLoading.value = true
  
  if (!isAutoPlayingNext) {
    resetAudio()
    scrollToTop()
  }

  // 只有当这是『切章』（原本已经有数据了）时，才等待 350ms 播完淡出动画。
  // 如果是『首次从首页进入』，不需要等，直接去拉数据。
  // 注意：连播模式下不暂停——音频已经在 playNextTrack 中同步切换了
  if (chapterData.value) {
    await new Promise(resolve => setTimeout(resolve, 350))
    if (!isAutoPlayingNext) {
      pause()
    }
  }

  try {
    const chId = chapterId.value
    const dataModule = await import(`../data/${bookId.value}/${chId}.json`)
    chapterData.value = dataModule.default || dataModule
    
    // Update Media Session API Metadata
    updateMediaSession({
      title: extractText(chapterData.value?.title),
      artist: extractText(bookMeta.value?.title),
      album: '禅阅'
    })
    
    // 优雅解析章节音频（数据源优先，规范路径确定性兜底）
    const resolvedUrl = resolveChapterAudioUrl(chapterData.value, bookMeta.value, bookId.value, chId)
    const audioUrl = getVoiceAudioUrl(resolvedUrl)
    if (audioUrl) {
      loadAudio(audioUrl)
      if (isAutoPlayingNext) {
        play()
      }
    } else {
      if (!isAutoPlayingNext) pause()
      mode.value = 'reading'
    }
    isAutoPlayingNext = false
    
    // 等待 Vue 渲染出新 DOM 的高度，重置滚动位置置顶
    await nextTick()
    scrollToTop()

    // 记录最近一次持诵进度供首页“续读浮舟”一键直达
    try {
      localStorage.setItem('chanyue_last_read', JSON.stringify({
        bookId: bookId.value,
        chapterId: chId,
        chapterTitle: extractText(chapterData.value?.title),
        bookTitle: extractText(bookMeta.value?.title),
        time: Date.now()
      }))
    } catch (e) {}

    // 若携带索经定位参数 hl，平滑滚动至对应经文并微光闪烁
    if (route.query.hl) {
      scrollToHighlightedSnippet(route.query.hl)
    }
  } catch (err) {
    console.error('Failed to load chapter data', err)
  } finally {
    // 双重 requestAnimationFrame 确保过渡动画结束后视图稳固置顶
    requestAnimationFrame(() => {
      scrollToTop()
      requestAnimationFrame(() => {
        isLoading.value = false
        scrollToTop()
        nextTick(() => {
          checkNavOverflow()
          setTimeout(checkNavOverflow, 350)
        })
      })
    })
  }
}

onMounted(async () => {
  await loadBookData()
  await loadChapterData()
  checkNavOverflow()
  window.addEventListener('resize', checkNavOverflow)
})

// 平滑滚动定位至索经命中语句并微光呼吸闪烁（最多重试3次应对移动端DOM挂载延迟）
function scrollToHighlightedSnippet(rawNeedle, retries = 3) {
  if (!rawNeedle) return
  const needle = decodeURIComponent(rawNeedle).trim()
  if (!needle) return

  const attemptScroll = (remainingRetries) => {
    const allLines = document.querySelectorAll('.sutra-line')
    let matched = false
    for (const el of allLines) {
      if (el.textContent.includes(needle)) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' })
        el.classList.add('search-jump-flash')
        setTimeout(() => el.classList.remove('search-jump-flash'), 2500)
        matched = true
        break
      }
    }
    if (!matched && remainingRetries > 0) {
      setTimeout(() => attemptScroll(remainingRetries - 1), 150)
    }
  }

  nextTick(() => {
    attemptScroll(retries)
  })
}

// 实时监听索经参数，支持同品内检索实时跳转与高亮
watch(() => route.query.hl, (newHl) => {
  if (newHl) {
    scrollToHighlightedSnippet(newHl)
  }
})

/* 模式切换响应：切换到阅读模式暂停播放；切换到禅听模式即刻就绪音频管道并起播 */
function handleModeChange(newMode) {
  mode.value = newMode
  if (newMode === 'reading') {
    pause()
  } else if (newMode === 'listening') {
    const chId = chapterId.value
    const resolvedUrl = resolveChapterAudioUrl(chapterData.value, bookMeta.value, bookId.value, chId)
    const audioUrl = getVoiceAudioUrl(resolvedUrl)
    if (audioUrl) {
      loadAudio(audioUrl)
      if (!isPlaying.value) {
        play()
      }
    }
  }
}

watch(mode, (newMode) => {
  if (newMode === 'reading') {
    pause()
  } else if (newMode === 'listening') {
    const chId = chapterId.value
    const resolvedUrl = resolveChapterAudioUrl(chapterData.value, bookMeta.value, bookId.value, chId)
    const audioUrl = getVoiceAudioUrl(resolvedUrl)
    if (audioUrl) {
      loadAudio(audioUrl)
      if (!isPlaying.value) {
        play()
      }
    }
  }
})

const currentFirstPStart = computed(() => {
  const p0 = activeParagraphs.value?.[0]
  return p0?.startTime ?? 3.0
})

const isTitleActive = computed(() => isPlaying.value && currentTime.value < currentFirstPStart.value)

/* 诵读题目期间聚焦：当开始播放且处于诵读题目阶段时，第一时间聚焦滚动至顶部经题 */
watch(isTitleActive, (active) => {
  if (active && mode.value === 'listening') {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
})

/* 点击播放/暂停浮动条：自动切换到禅听模式并在当前用户手势栈中直接触发播放 */
function handleToggle() {
  if (mode.value === 'reading') {
    mode.value = 'listening'
  }
  const chId = chapterId.value
  const resolvedUrl = resolveChapterAudioUrl(chapterData.value, bookMeta.value, bookId.value, chId)
  const audioUrl = getVoiceAudioUrl(resolvedUrl)
  if (audioUrl) {
    loadAudio(audioUrl)
  }
  if (!isPlaying.value && currentTime.value < currentFirstPStart.value) {
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }
  toggle()
}

</script>

<template>
  <div class="reader-wrapper min-h-screen w-full bg-[var(--bg-primary)] pb-6 md:pb-8">
    
    <!-- Top Controls (自适应智能微缩浮动顶栏) -->
    <div 
      class="fixed top-3.5 left-4 right-4 md:top-5 md:left-6 md:right-6 z-[100] flex justify-between pointer-events-none transition-all duration-500 ease-out"
      :class="[
        isLoading ? 'opacity-0' : '',
        isTopbarHidden ? 'opacity-20 hover:opacity-100 -translate-y-2' : 'opacity-100 translate-y-0'
      ]"
    >
      <button class="nav-top-btn" @click.stop="goBack">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" width="12" height="12" class="nav-btn-icon">
          <path d="M15 18l-6-6 6-6"/>
        </svg>
        <span class="nav-btn-text">返回书阁</span>
      </button>

      <div class="flex items-center gap-2 pointer-events-auto">
        <!-- 索经 -->
        <button class="nav-top-btn" @click.stop="isSearchOpen = true" title="跨经全文检索 (Cmd/Ctrl+K)">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="12" height="12" class="nav-btn-icon">
            <circle cx="11" cy="11" r="7"/>
            <line x1="21" y1="21" x2="16.65" y2="16.65"/>
          </svg>
          <span class="nav-btn-text">索经</span>
        </button>

        <!-- 经卷目录 (仅多章节经典显示，单卷经如心经直接沉浸阅读) -->
        <button v-if="bookMeta && bookMeta.chapters && bookMeta.chapters.length > 1" class="nav-top-btn" @click.stop="toggleDrawer">
          <span class="nav-btn-text">经卷目录</span>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" width="12" height="12" class="nav-btn-icon">
            <path d="M4 6h16M4 12h16M4 18h16"/>
          </svg>
        </button>
      </div>
    </div>

    <!-- Chapter Drawer (器物级经卷目录抽屉) -->
    <transition name="slide-right">
      <div v-if="showDrawer && bookMeta?.chapters?.length > 1" class="drawer-overlay" @click.stop="toggleDrawer">
        <div class="drawer-content" @click.stop>
          <div class="drawer-header">
            <div class="drawer-title-box">
              <h3>经卷目录</h3>
              <p class="drawer-subtitle">{{ extractText(bookMeta?.title) }} · 共 {{ bookMeta?.chapters?.length }} 品</p>
            </div>
            <button class="close-btn" @click="toggleDrawer" aria-label="关闭">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="16" height="16">
                <path d="M18 6L6 18M6 6l12 12"/>
              </svg>
            </button>
          </div>
          <div class="drawer-body">
            <template v-for="(chapter, idx) in bookMeta.chapters" :key="chapter.id || chapter.chapterId">
              <!-- 分卷标牌（若经文定义了 volume 卷次） -->
              <div 
                v-if="chapter.volume && (idx === 0 || chapter.volume !== bookMeta.chapters[idx - 1]?.volume)" 
                class="volume-divider"
              >
                <span>{{ chapter.volume }}</span>
              </div>

              <div 
                class="chapter-item"
                :class="{ 
                  active: (chapter.id || chapter.chapterId) === chapterId,
                  disabled: chapter.isUpcoming
                }"
                @click="!chapter.isUpcoming && selectChapter(chapter.id || chapter.chapterId)"
              >
                <div class="ch-left">
                  <span class="ch-num">{{ String(idx + 1).padStart(2, '0') }}</span>
                  <span class="ch-title">{{ chapter.title }}</span>
                </div>
                <span v-if="chapter.isUpcoming" class="ch-upcoming-badge">待演录</span>
              </div>
            </template>
          </div>
        </div>
      </div>
    </transition>

    <div 
      :class="isLoading ? 'opacity-0 scale-[0.99] blur-sm' : 'opacity-100 scale-100 blur-0'" 
      class="transition-all duration-500 ease-out flex flex-col items-center sutra-view-container"
      style="backface-visibility: hidden; transform: translateZ(0);"
    >
      <div v-if="bookMeta && chapterData" class="sutra-leaf-card">
        <!-- 典雅古典角花饰纹 (Corner Ornaments) -->
        <div class="leaf-corner corner-tl" aria-hidden="true"></div>
        <div class="leaf-corner corner-tr" aria-hidden="true"></div>
        <div class="leaf-corner corner-bl" aria-hidden="true"></div>
        <div class="leaf-corner corner-br" aria-hidden="true"></div>

        <!-- We only show header if it's the first chapter or if chapter has no title, but let's show the book title and chapter title -->
        <SutraHeader
          :title="bookMeta.title"
          :subtitle="chapterData.title"
          :author="bookMeta.author || chapterData.author"
          :isFirstChapter="chapterId === 'chapter_1' || !chapterId"
          :isMultiChapter="Boolean(bookMeta?.chapters && bookMeta.chapters.length > 1)"
          :isTitleActive="isTitleActive"
        />

        <ModeSelector :mode="mode" @update:mode="handleModeChange" />

        <SutraBody
          :paragraphs="activeParagraphs"
          :currentParagraphId="currentParagraphId"
          :currentTime="currentTime"
          :mode="mode"
        >
          <template #footer>
            <!-- 经文诵毕 · 结经尾花印（古典经本落卷法印，一品圆满） -->
            <div class="chapter-end-seal">
              <span class="seal-glyph">◈</span>
            </div>

            <!-- 极简轻雅经品翻卷条（告别厚重大框，单侧居中，长品名自适应平滑跑马灯） -->
            <nav 
              v-if="prevChapter || nextChapter" 
              class="chapter-nav-bar" 
              :class="{ 
                'is-both': prevChapter && nextChapter, 
                'is-single': (!prevChapter && nextChapter) || (prevChapter && !nextChapter) 
              }"
              aria-label="经品导航"
            >
              <!-- 上一品 -->
              <button 
                v-if="prevChapter" 
                :key="`prev-${prevChapter.id || prevChapter.chapterId}`"
                @click.stop="selectChapter(prevChapter.id || prevChapter.chapterId)"
                class="nav-btn prev"
                :title="`上一品：${prevChapter.title}`"
              >
                <span class="nav-arrow">←</span>
                <span class="nav-label">上一品</span>
                <span class="nav-sep">·</span>
                <div ref="prevTrackRef" class="nav-title-track" :class="{ 'is-scrolling': isPrevTitleOverflow }">
                  <div ref="prevTitleRef" class="nav-marquee-loop">
                    <div class="nav-marquee-part">
                      <span class="nav-title-unit">{{ prevChapter.title }}</span>
                      <span v-if="isPrevTitleOverflow" class="nav-marquee-sep">···</span>
                    </div>
                    <div v-if="isPrevTitleOverflow" class="nav-marquee-part" aria-hidden="true">
                      <span class="nav-title-unit">{{ prevChapter.title }}</span>
                      <span class="nav-marquee-sep">···</span>
                    </div>
                  </div>
                </div>
              </button>

              <!-- 下一品 -->
              <button 
                v-if="nextChapter" 
                :key="`next-${nextChapter.id || nextChapter.chapterId}`"
                @click.stop="selectChapter(nextChapter.id || nextChapter.chapterId)"
                class="nav-btn next"
                :title="`下一品：${nextChapter.title}`"
              >
                <div ref="nextTrackRef" class="nav-title-track" :class="{ 'is-scrolling': isNextTitleOverflow }">
                  <div ref="nextTitleRef" class="nav-marquee-loop">
                    <div class="nav-marquee-part">
                      <span class="nav-title-unit">{{ nextChapter.title }}</span>
                      <span v-if="isNextTitleOverflow" class="nav-marquee-sep">···</span>
                    </div>
                    <div v-if="isNextTitleOverflow" class="nav-marquee-part" aria-hidden="true">
                      <span class="nav-title-unit">{{ nextChapter.title }}</span>
                      <span class="nav-marquee-sep">···</span>
                    </div>
                  </div>
                </div>
                <span class="nav-sep">·</span>
                <span class="nav-label">下一品</span>
                <span class="nav-arrow">→</span>
              </button>
            </nav>
          </template>
        </SutraBody>
      </div>
    </div>

    <template v-if="bookMeta && chapterData">
      <!-- 禅听模式下显示播放条 -->
      <transition name="fade">
        <AudioPlayer
          v-if="mode === 'listening'"
          :currentTime="currentTime"
          :duration="duration"
          :isPlaying="isPlaying"
          :progress="progress"
          :trafficNotice="currentTrafficNotice"
          @toggle="handleToggle"
          @seek="seekByPercent"
          class="audio-player-fixed"
        />
      </transition>
    </template>

    <!-- 全藏索经弹窗 -->
    <SearchModal v-model:visible="isSearchOpen" />
  </div>
</template>

<style scoped>
.reader-wrapper {
  min-height: 100vh;
  position: relative;
  overflow-x: hidden;
}

/* ===== 大屏古典经折册页版心 (Scripture Leaf Panel) ===== */
.sutra-view-container {
  width: 100%;
  min-height: 100vh;
  padding: 0 0 40px;
  position: relative;
  z-index: 10;
}

@media (min-width: 768px) {
  .sutra-view-container {
    padding: 36px 24px 64px;
  }
}

.sutra-leaf-card {
  width: 100%;
  max-width: 100%;
  margin: 0 auto;
  position: relative;
  transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

@media (min-width: 768px) {
  .sutra-leaf-card {
    max-width: 860px;
    background: radial-gradient(circle at 50% 20%, rgba(26, 23, 33, 0.72) 0%, rgba(13, 12, 18, 0.88) 100%);
    border: 1px solid rgba(212, 165, 116, 0.22);
    border-radius: 20px;
    box-shadow: 
      0 24px 64px -12px rgba(0, 0, 0, 0.85),
      inset 0 1px 0 rgba(255, 255, 255, 0.09),
      0 0 100px -20px rgba(212, 165, 116, 0.08);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    padding: 16px 28px 36px;
  }
}

@media (min-width: 1200px) {
  .sutra-leaf-card {
    max-width: 960px;
    padding: 24px 44px 44px;
    border-color: rgba(212, 165, 116, 0.28);
    box-shadow: 
      0 32px 80px -16px rgba(0, 0, 0, 0.9),
      inset 0 1.5px 0 rgba(212, 165, 116, 0.24),
      inset 0 -1px 0 rgba(212, 165, 116, 0.1),
      0 0 140px -30px rgba(212, 165, 116, 0.12);
  }
}

@media (min-width: 1600px) {
  .sutra-leaf-card {
    max-width: 1040px;
    padding: 32px 56px 52px;
  }
}

/* 古典经折四方回纹护角 (Corner Ornaments) */
.leaf-corner {
  display: none;
  position: absolute;
  width: 18px;
  height: 18px;
  pointer-events: none;
}

@media (min-width: 768px) {
  .leaf-corner {
    display: block;
  }
  .corner-tl {
    top: 10px;
    left: 10px;
    border-top: 1.5px solid rgba(212, 165, 116, 0.5);
    border-left: 1.5px solid rgba(212, 165, 116, 0.5);
    border-top-left-radius: 4px;
  }
  .corner-tr {
    top: 10px;
    right: 10px;
    border-top: 1.5px solid rgba(212, 165, 116, 0.5);
    border-right: 1.5px solid rgba(212, 165, 116, 0.5);
    border-top-right-radius: 4px;
  }
  .corner-bl {
    bottom: 10px;
    left: 10px;
    border-bottom: 1.5px solid rgba(212, 165, 116, 0.5);
    border-left: 1.5px solid rgba(212, 165, 116, 0.5);
    border-bottom-left-radius: 4px;
  }
  .corner-br {
    bottom: 10px;
    right: 10px;
    border-bottom: 1.5px solid rgba(212, 165, 116, 0.5);
    border-right: 1.5px solid rgba(212, 165, 116, 0.5);
    border-bottom-right-radius: 4px;
  }
}

/* Top Navigation Buttons */
.nav-top-btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 18px;
  border-radius: 9999px;
  background: rgba(18, 18, 24, 0.78);
  border: 1px solid rgba(212, 165, 116, 0.28);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.08);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  color: #ebdcc8;
  font-family: 'Noto Serif SC', serif;
  font-size: 13px;
  line-height: 1;
  letter-spacing: 1px;
  pointer-events: auto;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}

.nav-top-btn:hover {
  background: rgba(28, 28, 38, 0.9);
  border-color: rgba(212, 165, 116, 0.55);
  color: var(--gold);
  transform: translateY(-1px);
}

.nav-top-btn:active {
  transform: scale(0.96);
}

.nav-btn-icon {
  color: var(--gold);
  opacity: 0.85;
  flex-shrink: 0;
}

.nav-btn-text {
  display: inline-block;
  line-height: 1;
}

@media (max-width: 640px) {
  .nav-top-btn {
    padding: 7px 15px;
    font-size: 12px;
    gap: 5px;
  }
}

/* Drawer */
.drawer-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.4);
  z-index: 200;
  backdrop-filter: blur(2px);
}

.drawer-content {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 320px;
  max-width: calc(100vw - 40px);
  background: rgba(14, 14, 20, 0.97);
  backdrop-filter: blur(28px) saturate(1.5);
  -webkit-backdrop-filter: blur(28px) saturate(1.5);
  border-left: 1px solid rgba(212, 165, 116, 0.2);
  box-shadow: -12px 0 40px rgba(0, 0, 0, 0.7);
  display: flex;
  flex-direction: column;
}

.drawer-header {
  padding: 20px 24px;
  border-bottom: 1px solid rgba(212, 165, 116, 0.12);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.drawer-title-box h3 {
  margin: 0 0 4px;
  color: var(--gold);
  font-family: 'Noto Serif SC', serif;
  letter-spacing: 3px;
  font-size: 17px;
  font-weight: 700;
}

.drawer-subtitle {
  margin: 0;
  font-size: 12px;
  color: var(--text-muted);
  font-family: 'Noto Serif SC', 'KaiTi', serif;
  letter-spacing: 1px;
}

.close-btn {
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 24px;
  cursor: pointer;
  padding: 4px;
  line-height: 1;
  transition: color 0.2s;
}

.close-btn:hover {
  color: var(--gold);
}

.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

.chapter-item {
  padding: 13px 20px;
  color: var(--text-primary);
  font-family: 'Noto Serif SC', serif;
  cursor: pointer;
  transition: all 0.25s ease;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.volume-divider {
  padding: 14px 20px 6px;
  font-family: 'Noto Serif SC', serif;
  font-size: 11px;
  color: var(--gold);
  letter-spacing: 2px;
  font-weight: 600;
  opacity: 0.85;
  background: rgba(212, 165, 116, 0.04);
  border-bottom: 1px solid rgba(212, 165, 116, 0.12);
  margin-top: 6px;
  margin-bottom: 2px;
}

.chapter-item:hover:not(.disabled) {
  background: rgba(212, 165, 116, 0.06);
  color: var(--gold);
}

.chapter-item.active {
  color: var(--gold);
  background: rgba(212, 165, 116, 0.12);
}

.chapter-item.disabled {
  opacity: 0.42;
  cursor: not-allowed;
}

.ch-upcoming-badge {
  font-size: 10px;
  color: var(--text-muted);
  background: rgba(255, 255, 255, 0.05);
  padding: 1px 6px;
  border-radius: 9999px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
}

.ch-left {
  display: flex;
  align-items: baseline;
  gap: 10px;
  overflow: hidden;
}

.ch-num {
  font-family: monospace;
  font-size: 11px;
  color: var(--gold);
  opacity: 0.5;
  flex-shrink: 0;
}

.ch-title {
  font-size: 14px;
  letter-spacing: 1px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}


/* 经文诵毕 · 结经尾花印（律动规范：经文末至印章 24px，印章至导航条 12px） */
.chapter-end-seal {
  display: flex;
  justify-content: center;
  align-items: center;
  margin-top: 24px;
  margin-bottom: 12px;
}

.seal-glyph {
  font-size: 14px;
  color: var(--gold);
  opacity: 0.4;
  letter-spacing: 4px;
  transition: all 0.3s ease;
}

.seal-glyph:hover {
  opacity: 0.85;
  text-shadow: 0 0 12px rgba(212, 165, 116, 0.4);
}

/* Chapter Pagination Footer (自适应宽度 + 极限小屏平滑跑马灯) */
.chapter-nav-bar {
  margin-top: 0;
  margin-bottom: 16px;
  padding: 0 12px;
  width: 100%;
  max-width: min(760px, 94%);
  margin-left: auto;
  margin-right: auto;
  display: flex;
  align-items: center;
  gap: 12px;
  box-sizing: border-box;
}

.chapter-nav-bar.is-single {
  justify-content: center;
}

.chapter-nav-bar.is-both {
  justify-content: space-between;
}

.nav-btn {
  flex: 1 1 0;
  min-width: 0;
  max-width: calc(50% - 6px);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 9999px;
  background: rgba(22, 22, 28, 0.55);
  border: 1px solid rgba(212, 165, 116, 0.22);
  color: var(--text-primary);
  font-family: 'Noto Serif SC', serif;
  font-size: 13px;
  letter-spacing: 0.5px;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  overflow: hidden;
  outline: none;
  -webkit-tap-highlight-color: transparent;
}

.chapter-nav-bar.is-single .nav-btn {
  flex: 0 1 auto;
  max-width: min(480px, 88%);
  padding: 8px 24px;
}

@media (hover: hover) and (pointer: fine) {
  .nav-btn:hover {
    background: rgba(32, 32, 44, 0.75);
    border-color: rgba(212, 165, 116, 0.48);
    transform: translateY(-1px);
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.35);
  }

  .nav-btn.prev:hover .nav-arrow {
    transform: translateX(-3px);
  }

  .nav-btn.next:hover .nav-arrow {
    transform: translateX(3px);
  }
}

.nav-btn:active {
  transform: scale(0.97);
  background: rgba(32, 32, 44, 0.8);
}

.nav-btn:focus {
  outline: none;
}

.nav-arrow {
  color: var(--gold);
  opacity: 0.8;
  font-size: 12px;
  flex-shrink: 0;
  transition: transform 0.25s ease;
}

.nav-label {
  flex-shrink: 0;
  color: var(--gold);
  opacity: 0.8;
  font-size: 12px;
  letter-spacing: 1px;
}

.nav-sep {
  flex-shrink: 0;
  color: rgba(212, 165, 116, 0.4);
  font-size: 11px;
}

/* 跑马灯滚动轨道：当文字溢出时两侧柔和羽化遮罩，无缝匀速滚动 */
.nav-title-track {
  flex: 1 1 0;
  min-width: 0;
  overflow: hidden;
  position: relative;
  white-space: nowrap;
}

.nav-btn.next .nav-title-track {
  display: flex;
  justify-content: flex-end;
}

.nav-btn.next .nav-title-track.is-scrolling {
  display: block;
}

.nav-title-track.is-scrolling {
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 8%, #000 92%, transparent 100%);
  mask-image: linear-gradient(90deg, transparent 0%, #000 8%, #000 92%, transparent 100%);
}

.nav-marquee-loop {
  display: inline-flex;
  align-items: center;
  white-space: nowrap;
  line-height: 1.4;
  will-change: transform;
}

.nav-marquee-part {
  display: inline-flex;
  align-items: center;
  white-space: nowrap;
  flex-shrink: 0;
}

.nav-title-track.is-scrolling .nav-marquee-loop {
  animation: continuousNavMarquee 9s linear infinite;
}

@keyframes continuousNavMarquee {
  0% {
    transform: translateX(0);
  }
  100% {
    transform: translateX(-50%);
  }
}

.nav-title-unit {
  display: inline-block;
  white-space: nowrap;
}

.nav-marquee-sep {
  display: inline-block;
  padding: 0 8px;
  color: var(--gold);
  opacity: 0.45;
  font-size: 11px;
  letter-spacing: 2px;
}

@media (max-width: 640px) {
  .chapter-end-seal {
    margin-top: 18px;
    margin-bottom: 10px;
  }
  .chapter-nav-bar {
    padding: 0 8px;
    gap: 8px;
    margin-bottom: 12px;
    max-width: 100%;
  }
  .nav-btn {
    padding: 6px 10px;
    font-size: 12px;
    gap: 4px;
    max-width: calc(50% - 4px);
  }
  .nav-label {
    font-size: 11px;
  }
  .nav-marquee-sep {
    padding: 0 6px;
  }
}

@media (max-width: 360px) {
  .chapter-nav-bar {
    padding: 0 4px;
    gap: 6px;
  }
  .nav-btn {
    padding: 5px 7px;
    font-size: 11.5px;
    gap: 3px;
    max-width: calc(50% - 3px);
  }
  .nav-sep {
    display: none;
  }
}

/* Transitions */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.5s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.slide-right-enter-active,
.slide-right-leave-active {
  transition: opacity 0.3s ease;
}

.slide-right-enter-active .drawer-content,
.slide-right-leave-active .drawer-content {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.slide-right-enter-from .drawer-content,
.slide-right-leave-to .drawer-content {
  transform: translateX(100%);
}

.slide-right-enter-from,
.slide-right-leave-to {
  opacity: 0;
}

.audio-player-fixed {
  z-index: 100;
}

:deep(.search-jump-flash) {
  border-radius: 8px;
  animation: searchGlow 2.5s ease-out;
}

@keyframes searchGlow {
  0% { background: rgba(212, 165, 116, 0.35); box-shadow: 0 0 20px rgba(212, 165, 116, 0.4); }
  100% { background: transparent; box-shadow: none; }
}
</style>
