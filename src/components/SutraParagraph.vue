<!--
  SutraParagraph - 单段经文渲染
  逐行呼吸式高亮：
  - 监听 currentTime，比对 line.lineStart/lineEnd 确定激活行
  - 整行容器 opacity 过渡，绝不逐字闪烁
  - 激活行自动 scrollIntoView 居中
-->
<script setup>
import { ref, computed, watch, nextTick } from 'vue'

const props = defineProps({
  paragraph: Object,
  active: Boolean,
  index: Number,
  currentTime: { type: Number, default: 0 },
  /** 'reading' | 'listening' */
  mode: { type: String, default: 'reading' },
})

const lineRefs = ref([])
const paragraphEl = ref(null)

/**
 * 当前激活的行索引（-1 表示无）
 * 仅禅听模式下生效
 */
const activeLineIndex = computed(() => {
  if (props.mode !== 'listening') return -1
  const t = props.currentTime
  const lines = props.paragraph?.lines
  if (!lines || lines.length === 0) return -1
  
  let lo = 0, hi = lines.length - 1, result = -1
  while (lo <= hi) {
    const mid = (lo + hi) >>> 1
    if (lines[mid].lineStart <= t) {
      result = mid
      lo = mid + 1
    } else {
      hi = mid - 1
    }
  }
  if (result >= 0) {
    const nextStart = (result + 1 < lines.length) ? lines[result + 1].lineStart : (lines[result].lineEnd + 2.0)
    if (t < nextStart) {
      return result
    }
  }
  return -1
})

let lastScrolledLine = -1

// 模块级单例监听器：全生命周期仅向 window 挂载一次，杜绝多实例重复绑定导致的内存泄露
let isUserTouching = false
let userTouchTimer = null
let isTouchListenerInitialized = false

function initSingletonTouchListener() {
  if (isTouchListenerInitialized || typeof window === 'undefined') return
  const onUserTouchActivity = (e) => {
    // 排除点击控制栏、播放器或导航按钮触发的误判
    if (e?.target?.closest?.('.audio-player-fixed, .audio-player-card, button, .nav-top-btn, .mode-selector')) {
      return
    }
    isUserTouching = true
    if (userTouchTimer) clearTimeout(userTouchTimer)
    userTouchTimer = setTimeout(() => {
      isUserTouching = false
    }, 2000)
  }
  window.addEventListener('touchstart', onUserTouchActivity, { passive: true })
  window.addEventListener('wheel', onUserTouchActivity, { passive: true })
  isTouchListenerInitialized = true
}

initSingletonTouchListener()

/* 仅在激活行真正前进变化时丝滑居中滚动，用户手动翻阅时智能防打架 */
watch([() => props.active, activeLineIndex], async ([isActive, lineIdx]) => {
  if (props.mode !== 'listening' || !isActive) {
    lastScrolledLine = -1
    return
  }
  
  if (lineIdx >= 0 && lineIdx !== lastScrolledLine) {
    lastScrolledLine = lineIdx
    // 用户正在触摸翻阅时，暂停自动强行回拉，避免打架
    if (!isUserTouching) {
      await nextTick()
      const el = lineRefs.value[lineIdx]
      if (el) {
        const rect = el.getBoundingClientRect()
        const vh = window.innerHeight || document.documentElement.clientHeight
        const elementCenter = rect.top + rect.height / 2
        const viewportCenter = vh * 0.48
        // 偏离舒适阅读中心超 45px 时才平滑移动，杜绝紧邻短行每隔一两秒高频微抖
        if (Math.abs(elementCenter - viewportCenter) > 45) {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' })
        }
      }
    }
  }
})

// 对话引号集合：依汉传大藏经精印注音本规范，渲染层剥离对话引号，保留书名号《》与句读标点
const DIALOGUE_QUOTES = new Set(['“', '”', '‘', '’', '「', '」', '『', '』'])

// 避头尾标点符号集合 (W3C CLReq 中文排版国际标准规范)
const LEADING_PUNCT = new Set(['（', '(', '[', '{', '《'])
const TRAILING_PUNCT = new Set(['，', '。', '、', '：', '；', '？', '！', '）', ')', ']', '}', '》', '—', '…'])

function getPunctClass(ch) {
  if (ch === '，') return 'punct-comma'
  if (ch === '、') return 'punct-enum'
  if (ch === '。') return 'punct-period'
  if (ch === '：' || ch === '；') return 'punct-colon'
  if (ch === '！' || ch === '？') return 'punct-exclaim'
  if (ch === '《' || ch === '（' || ch === '(' || ch === '[' || ch === '{') return 'punct-open'
  if (ch === '》' || ch === '）' || ch === ')' || ch === ']' || ch === '}') return 'punct-close'
  return 'punct-dash'
}

/**
 * 将行内字符与标点组合为不可拆分的字标物理单元 (GlyphUnit)
 */
function getLineUnits(chars) {
  if (!chars || chars.length === 0) return []
  const units = []
  let pendingLeading = []

  for (let i = 0; i < chars.length; i++) {
    const c = chars[i]
    const t = c.text
    if (!t || t === '\n' || t === '\r' || t.trim() === '' || DIALOGUE_QUOTES.has(t)) continue

    // 前置避尾标点：暂存并与下一个汉字绑定
    if (LEADING_PUNCT.has(t)) {
      pendingLeading.push({ text: t, cls: getPunctClass(t) })
      continue
    }

    // 后置避头标点：紧密粘合在上一个汉字后面
    if (TRAILING_PUNCT.has(t)) {
      const token = { text: t, cls: getPunctClass(t) }
      if (units.length > 0) {
        units[units.length - 1].trailing.push(token)
      } else {
        pendingLeading.push(token)
      }
      continue
    }

    // 汉字主体
    units.push({
      char: c,
      leading: pendingLeading,
      trailing: []
    })
    pendingLeading = []
  }

  // 极端纯标点兜底
  if (units.length === 0 && pendingLeading.length > 0) {
    units.push({
      char: { text: pendingLeading.map(p => p.text).join('') },
      leading: [],
      trailing: []
    })
  }

  return units
}

const CHUNK_BREAK_PUNCT = new Set(['、', '，', '。', '；', '！', '？', '：', '”', '’', '』', '」', '》', '—'])

/**
 * 语义意群包裹算法 (Semantic Phrase Chunking)
 * 仅在经文出现天然标点句读（如“若卵生、”、“须陀洹能作是念：”、“我得须陀洹果不？”）处切分语义块
 * 绝不在无标点的完整词句（如“我得须陀洹果不？”）中间机械按字数切断，杜绝“果”与“不”之间出现异常空格
 */
function getLineChunks(chars) {
  const units = getLineUnits(chars)
  if (!units || units.length === 0) return []

  const chunks = []
  let curChunk = []

  for (let i = 0; i < units.length; i++) {
    const u = units[i]
    curChunk.push(u)

    const hasBreakPunct = u.trailing.some(p => CHUNK_BREAK_PUNCT.has(p.text))

    // 仅在遇到顿号、逗号、句号、分号、冒号、问号、感叹号等自然停顿，或极长无标点短语（>=16字）或行尾时切分
    if (hasBreakPunct || curChunk.length >= 16 || i === units.length - 1) {
      chunks.push({ units: curChunk })
      curChunk = []
    }
  }

  if (curChunk.length > 0) {
    chunks.push({ units: curChunk })
  }

  return chunks
}

function isHanChar(ch) {
  if (!ch) return false
  const cp = ch.codePointAt(0)
  return (cp >= 0x4e00 && cp <= 0x9fff) || (cp >= 0x3400 && cp <= 0x4dbf) || (cp >= 0x20000 && cp <= 0x2ebef)
}

/**
 * 智能判定段落是否为古典诗偈（如四言、五言、七言偈颂）
 */
const isVerse = computed(() => {
  if (props.paragraph?.type === 'verse') return true
  const lines = props.paragraph?.lines
  if (!lines || lines.length < 2) return false

  const hanLengths = lines.map(l => {
    return (l.chars || []).filter(c => isHanChar(c.text)).length
  })

  // 1. 标准四句/多句偈颂：4/5/7 言全部等长，行数 >= 4
  if (lines.length >= 4 && new Set(hanLengths).size === 1 && (hanLengths[0] === 4 || hanLengths[0] === 5 || hanLengths[0] === 7)) {
    return true
  }

  // 2. 带引言的偈颂（如“尔时，世尊而说偈言：”，后 4 行等长）
  if (lines.length >= 5) {
    const firstTxt = (lines[0].chars || []).map(c => c.text).join('')
    if (firstTxt.includes('偈')) {
      const rest = hanLengths.slice(1)
      if (new Set(rest).size === 1 && (rest[0] === 4 || rest[0] === 5 || rest[0] === 7)) {
        return true
      }
    }
  }

  return false
})
</script>

<template>
  <div
    ref="paragraphEl"
    class="sutra-paragraph"
    :class="[`mode-${mode}`, { active, 'is-verse': isVerse }]"
  >
    <div
      v-for="(line, li) in paragraph.lines"
      :key="li"
      :ref="(el) => { lineRefs[li] = el }"
      class="sutra-line"
      :class="{
        'line-active': mode === 'listening' && activeLineIndex === li,
        'line-dim':    mode === 'listening' && activeLineIndex !== li,
      }"
    >
      <!-- 语义意群块 (Semantic Chunk)：禅听与诗偈整块护持，阅读模式由单字原子自然流式折行 -->
      <span
        v-for="(chunk, ci) in getLineChunks(line.chars)"
        :key="ci"
        class="sutra-semantic-chunk"
      >
        <span
          v-for="(unit, ui) in chunk.units"
          :key="ui"
          class="sutra-glyph-unit"
        >
          <span
            v-for="(p, pi) in unit.leading"
            :key="`l-${pi}`"
            class="sutra-punct leading"
            :class="p.cls"
          >{{ p.text }}</span>
          <span class="sutra-char-slot">
            <ruby v-if="unit.char.pinyin" class="sutra-char">
              {{ unit.char.text }}<rt>{{ unit.char.pinyin }}</rt>
            </ruby>
            <span v-else class="sutra-char">{{ unit.char.text }}</span>
          </span>
          <span
            v-for="(p, pi) in unit.trailing"
            :key="`t-${pi}`"
            class="sutra-punct trailing"
            :class="p.cls"
          >{{ p.text }}</span>
        </span>
      </span>
    </div>
  </div>
</template>

<style scoped>
/* ===== 段落容器 ===== */
.sutra-paragraph {
  --sutra-char-size: 26px;
  --sutra-slot-w: 1.38em;
  --sutra-slot-pad: calc((var(--sutra-slot-w) - 1em) / 2);
  padding: 16px 8px;
  border-radius: 8px;
  transition: opacity 0.6s cubic-bezier(0.4, 0, 0.2, 1),
              transform 0.6s cubic-bezier(0.4, 0, 0.2, 1);
}

/* 阅读模式：全亮 */
.sutra-paragraph.mode-reading {
  opacity: 1;
  transform: scale(1);
}

/* 禅听模式：非激活段落整体淡出 */
.sutra-paragraph.mode-listening:not(.active) {
  opacity: 0.25;
  transform: scale(0.97);
}

/* 禅听模式：激活段落容器全亮 */
.sutra-paragraph.mode-listening.active {
  opacity: 1;
  transform: scale(1);
}

/* ===== 行级呼吸高亮与对齐（禅听模式及诗偈默认生效） ===== */
.sutra-line {
  display: flex;
  justify-content: center;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 0;
  line-height: 2.15;
  margin-bottom: 8px;
  transition: opacity 0.8s ease-in-out,
              text-shadow 0.8s ease-in-out;
}

.sutra-line:last-child {
  margin-bottom: 0;
}

/* ===== 阅读模式：散文按句读分行 + 自然分段 (左对齐防大白洞) ===== */
.sutra-paragraph.mode-reading:not(.is-verse) {
  text-align: left;
  padding: 4px 4px;
  margin-bottom: 24px;
}

.sutra-paragraph.mode-reading:not(.is-verse):last-of-type {
  margin-bottom: 0;
}

.sutra-paragraph.mode-reading:not(.is-verse) .sutra-line {
  display: block;
  text-align: left;
  line-height: 2.2;
  margin-bottom: 9px;
}

.sutra-paragraph.mode-reading:not(.is-verse) .sutra-line:last-child {
  margin-bottom: 0;
}

.sutra-paragraph.mode-reading:not(.is-verse) .sutra-semantic-chunk {
  display: inline;
  white-space: normal;
  margin-right: 0;
}

/* ===== 诗偈段落：中轴居中对仗 ===== */
.sutra-paragraph.mode-reading.is-verse {
  padding: 10px 8px;
  margin-bottom: 26px;
}

.sutra-paragraph.mode-reading.is-verse:last-of-type {
  margin-bottom: 0;
}

.sutra-paragraph.is-verse .sutra-line {
  display: flex;
  justify-content: center;
  margin-bottom: 8px;
}

.sutra-paragraph.is-verse .sutra-line:last-child {
  margin-bottom: 0;
}

/* 未激活行：半透明沉睡 */
.sutra-line.line-dim {
  opacity: 0.35;
}

/* 当前激活行：缓缓亮起 + 双层烛火微光暖晕 */
.sutra-line.line-active {
  opacity: 1;
  text-shadow: 0 0 10px rgba(212, 165, 116, 0.65),
               0 0 28px rgba(212, 165, 116, 0.22);
}

/* ===== 语义意群块 (Semantic Chunk)：禅听与诗偈时保持短语同进退 ===== */
.sutra-semantic-chunk {
  display: inline-flex;
  flex-wrap: nowrap;
  white-space: nowrap;
  align-items: baseline;
  gap: 0;
  flex-shrink: 0;
}

/* ===== 等宽活字槽（消除长拼音撑裂相邻汉字字距） ===== */
.sutra-char-slot {
  display: inline-flex;
  justify-content: center;
  align-items: baseline;
  min-width: var(--sutra-slot-w);
  font-size: var(--sutra-char-size);
  line-height: 1.2;
}

/* ===== 字符样式 ===== */
.sutra-char {
  font-family: 'Noto Serif SC', 'SimSun', serif;
  font-weight: 700;
  font-size: 1em;
  color: var(--text-primary);
  letter-spacing: 0;
}

/* 禅听模式激活行：字色提亮为温暖金砂 */
.sutra-line.line-active .sutra-char {
  color: var(--gold);
  transition: color 0.8s ease-in-out;
}

/* 禅听模式非激活行：字色回归深邃中性 */
.sutra-line.line-dim .sutra-char {
  color: var(--text-muted);
  transition: color 0.8s ease-in-out;
}

.sutra-char rt {
  font-family: var(--font-pinyin);
  font-weight: 400;
  font-size: 11.5px;
  color: var(--text-primary);
  padding-bottom: 3px;
  letter-spacing: -0.02em;
  white-space: nowrap;
  transition: color 0.8s ease-in-out;
}

.sutra-line.line-active rt {
  color: var(--gold-muted);
}

.sutra-line.line-dim rt {
  color: var(--text-muted);
  opacity: 0.8;
}

/* ===== 字标原子粘合单元 (Glyph Unit) ===== */
.sutra-glyph-unit {
  display: inline-flex;
  align-items: baseline;
  white-space: nowrap;
  flex-shrink: 0;
}

/* 标点光学微排印：同字号、近字重、纯半角 halt，并按 CLReq 分级补偿活字槽半边留白 */
.sutra-punct {
  font-family: 'Noto Serif SC', 'SimSun', serif;
  font-weight: 600;
  font-size: var(--sutra-char-size);
  font-feature-settings: "halt" 1;
  color: rgba(242, 236, 226, 0.74);
  display: inline-block;
  line-height: 1.2;
  transition: opacity 0.8s ease-in-out, color 0.8s ease-in-out;
}

/* 顿号：轻停顿，紧跟前字、适度拉开后字 */
.sutra-punct.punct-enum {
  margin-left: calc(-1 * var(--sutra-slot-pad) + 0.04em);
  margin-right: 0.08em;
}

/* 逗号：句内呼吸停顿 */
.sutra-punct.punct-comma {
  margin-left: calc(-1 * var(--sutra-slot-pad) + 0.04em);
  margin-right: 0.16em;
}

/* 冒号 / 分号：总起与分合停顿 */
.sutra-punct.punct-colon {
  margin-left: calc(-1 * var(--sutra-slot-pad) + 0.08em);
  margin-right: 0.22em;
}

/* 句号：句末完整停顿 */
.sutra-punct.punct-period {
  margin-left: calc(-1 * var(--sutra-slot-pad) + 0.04em);
  margin-right: 0.26em;
}

/* 感叹号 / 问号：全高竖向标点，前留微隙防碰笔、后留句末呼吸 */
.sutra-punct.punct-exclaim {
  margin-left: calc(-1 * var(--sutra-slot-pad) + 0.12em);
  margin-right: 0.26em;
}

/* 开闭书名号 / 括号：对称紧附被括正文 */
.sutra-punct.punct-open {
  margin-left: 0.14em;
  margin-right: calc(-1 * var(--sutra-slot-pad) + 0.04em);
}

.sutra-punct.punct-close {
  margin-left: calc(-1 * var(--sutra-slot-pad) + 0.04em);
  margin-right: 0.14em;
}

.sutra-punct.punct-dash {
  margin-left: 0.04em;
  margin-right: 0.08em;
}

/* 连续后置标点挤压（如《金刚般若波罗蜜》，） */
.sutra-punct.trailing + .sutra-punct.trailing {
  margin-left: -0.06em;
}

/* 行尾标点归零右距，保证居中诗偈与禅听行视觉真正居中 */
.sutra-semantic-chunk:last-child .sutra-glyph-unit:last-child .sutra-punct.trailing:last-child {
  margin-right: 0;
}

.sutra-line.line-active .sutra-punct {
  color: var(--gold-muted);
  opacity: 0.92;
}

.sutra-line.line-dim .sutra-punct {
  color: var(--text-muted);
  opacity: 0.72;
}

/* ===== 移动端 ===== */
@media (max-width: 640px) {
  .sutra-paragraph {
    --sutra-char-size: 20px;
    --sutra-slot-w: 1.46em;
    padding: 10px 4px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) {
    padding: 4px 4px;
    margin-bottom: 24px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) .sutra-line {
    line-height: 2.08;
    margin-bottom: 7px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) .sutra-line:last-child {
    margin-bottom: 0;
  }
  .sutra-paragraph.mode-listening .sutra-line,
  .sutra-paragraph.is-verse .sutra-line { gap: 3px 0; line-height: 2.1; }
  .sutra-char rt { font-size: 8.5px; letter-spacing: -0.04em; padding-bottom: 2px; }
}

/* ===== 宽屏桌面端：庄严大字排版 ===== */
@media (min-width: 1024px) {
  .sutra-paragraph {
    --sutra-char-size: 30px;
    padding: 18px 8px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) {
    padding: 6px 8px;
    margin-bottom: 28px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) .sutra-line {
    line-height: 2.25;
    margin-bottom: 10px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) .sutra-line:last-child {
    margin-bottom: 0;
  }
  .sutra-paragraph.mode-reading.is-verse {
    margin-bottom: 32px;
  }
  .sutra-paragraph.mode-listening .sutra-line,
  .sutra-paragraph.is-verse .sutra-line { gap: 6px 0; line-height: 2.3; margin-bottom: 12px; }
  .sutra-paragraph.is-verse .sutra-line:last-child { margin-bottom: 0; }
  .sutra-char rt { font-size: 12px; padding-bottom: 4px; }
}

/* ===== 2K / 4K / 超大屏端 ===== */
@media (min-width: 1440px) {
  .sutra-paragraph {
    --sutra-char-size: 32px;
    padding: 22px 12px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) {
    padding: 8px 12px;
    margin-bottom: 32px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) .sutra-line {
    line-height: 2.3;
    margin-bottom: 12px;
  }
  .sutra-paragraph.mode-reading:not(.is-verse) .sutra-line:last-child {
    margin-bottom: 0;
  }
  .sutra-paragraph.mode-reading.is-verse {
    margin-bottom: 32px;
  }
  .sutra-paragraph.mode-listening .sutra-line,
  .sutra-paragraph.is-verse .sutra-line { gap: 8px 0; line-height: 2.35; margin-bottom: 14px; }
  .sutra-paragraph.is-verse .sutra-line:last-child { margin-bottom: 0; }
  .sutra-char rt { font-size: 12.5px; padding-bottom: 4px; }
}
</style>
