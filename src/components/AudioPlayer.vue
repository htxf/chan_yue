<!--
  AudioPlayer - 底部固定音频播放控制条
  磨砂玻璃效果，极简禅风设计
-->
<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'

const props = defineProps({
  currentTime: Number,
  duration: Number,
  isPlaying: Boolean,
  progress: Number,
  trafficNotice: { type: String, default: '' }
})

const emit = defineEmits(['toggle', 'seek'])

const noticeVisible = ref(Boolean(props.trafficNotice))
let noticeTimer = null

watch(() => props.trafficNotice, (val) => {
  if (val) {
    noticeVisible.value = true
    if (noticeTimer) clearTimeout(noticeTimer)
    noticeTimer = setTimeout(() => {
      noticeVisible.value = false
    }, 6000)
  }
}, { immediate: true })

onUnmounted(() => {
  if (noticeTimer) {
    clearTimeout(noticeTimer)
    noticeTimer = null
  }
})

/** 格式化时间 mm:ss */
function fmt(sec) {
  if (!sec || isNaN(sec)) return '0:00'
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${s.toString().padStart(2, '0')}`
}

const timeDisplay = computed(() => `${fmt(props.currentTime)} / ${fmt(props.duration)}`)

/** 进度条点击 seek */
function onProgressClick(e) {
  const rect = e.currentTarget.getBoundingClientRect()
  const pct = ((e.clientX - rect.left) / rect.width) * 100
  emit('seek', Math.max(0, Math.min(100, pct)))
}
</script>

<template>
  <div class="audio-player-wrapper">
    <transition name="notice-pop">
      <div v-if="noticeVisible && trafficNotice" class="traffic-notice-badge" role="status">
        <svg class="traffic-icon" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M5 12.55a11 11 0 0 1 14.08 0"/>
          <path d="M1.42 9a16 16 0 0 1 21.16 0"/>
          <path d="M8.53 16.11a6 6 0 0 1 6.95 0"/>
          <line x1="12" y1="20" x2="12.01" y2="20"/>
        </svg>
        <span class="traffic-text">{{ trafficNotice }}</span>
        <button class="traffic-close-btn" @click="noticeVisible = false" aria-label="关闭流量提示">×</button>
      </div>
    </transition>

    <div class="audio-player" id="audio-player">
      <button
        id="play-btn"
        class="play-btn"
        :class="{ playing: isPlaying }"
        @click="emit('toggle')"
        :aria-label="isPlaying ? '暂停' : '播放'"
      >
        <!-- 播放图标 -->
        <svg v-if="!isPlaying" viewBox="0 0 24 24" fill="currentColor" width="22" height="22">
          <path d="M8 5v14l11-7z"/>
        </svg>
        <!-- 暂停图标 -->
        <svg v-else viewBox="0 0 24 24" fill="currentColor" width="22" height="22">
          <rect x="6" y="4" width="4" height="16" rx="1"/>
          <rect x="14" y="4" width="4" height="16" rx="1"/>
        </svg>
      </button>

      <div class="progress-area" @click="onProgressClick">
        <div class="progress-track">
          <div
            class="progress-fill"
            :style="{ width: `${progress}%` }"
          ></div>
          <div
            class="progress-thumb"
            :style="{ left: `${progress}%` }"
          ></div>
        </div>
      </div>

      <span class="time-display">{{ timeDisplay }}</span>
    </div>
  </div>
</template>

<style scoped>
.audio-player-wrapper {
  position: fixed;
  bottom: calc(20px + env(safe-area-inset-bottom, 0px));
  left: 50%;
  transform: translateX(-50%);
  width: calc(100% - 32px);
  max-width: 680px;
  z-index: 100;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  pointer-events: none;
  transition: max-width 0.3s ease;
}

@media (min-width: 1024px) {
  .audio-player-wrapper {
    width: min(92vw, 860px);
    max-width: 860px;
  }
}

@media (min-width: 1440px) {
  .audio-player-wrapper {
    width: min(90vw, 940px);
    max-width: 940px;
  }
}

.traffic-notice-badge {
  pointer-events: auto;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  max-width: 100%;
  padding: 6px 12px;
  border-radius: 16px;
  background: rgba(22, 19, 16, 0.94);
  border: 1px solid rgba(212, 165, 116, 0.25);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.45);
}

.traffic-icon {
  color: var(--gold);
  flex-shrink: 0;
}

.traffic-text {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  font-size: 11.5px;
  line-height: 1.4;
  color: var(--text-primary);
  opacity: 0.9;
  letter-spacing: 0.2px;
}

.traffic-close-btn {
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 14px;
  line-height: 1;
  min-width: 22px;
  min-height: 22px;
  padding: 2px;
  margin-right: -4px;
  flex-shrink: 0;
  touch-action: manipulation;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.traffic-close-btn:hover {
  color: var(--gold);
}

.notice-pop-enter-active,
.notice-pop-leave-active {
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.notice-pop-enter-from,
.notice-pop-leave-to {
  opacity: 0;
  transform: translateY(8px) scale(0.95);
}

.audio-player {
  pointer-events: auto;
  width: 100%;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 20px;
  border-radius: 9999px;
  background: rgba(15, 15, 23, 0.84);
  backdrop-filter: blur(28px) saturate(1.6);
  -webkit-backdrop-filter: blur(28px) saturate(1.6);
  border: 1px solid rgba(212, 165, 116, 0.16);
  box-shadow:
    0 16px 36px -4px rgba(0, 0, 0, 0.65),
    0 0 0 1px rgba(255, 255, 255, 0.04),
    0 0 24px rgba(212, 165, 116, 0.06);
  transition: all 0.35s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
}

.audio-player::before {
  content: '';
  position: absolute;
  top: 0;
  left: 18%;
  right: 18%;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(212, 165, 116, 0.45), transparent);
  pointer-events: none;
}

.play-btn {
  flex-shrink: 0;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  border: 1.5px solid var(--gold-dim);
  background: rgba(212, 165, 116, 0.08);
  color: var(--gold);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  position: relative;
  transition: all 0.3s cubic-bezier(0.32, 0.72, 0, 1);
}

/* 扩展移动端触控热区至 44px×44px 工业标准 */
.play-btn::after {
  content: '';
  position: absolute;
  inset: -6px;
  border-radius: 50%;
}

.play-btn:hover {
  background: rgba(212, 165, 116, 0.18);
  border-color: var(--gold-muted);
  transform: scale(1.05);
}

.play-btn:active {
  transform: scale(0.95);
}

.play-btn.playing {
  border-color: var(--gold);
  background: rgba(212, 165, 116, 0.14);
}

.progress-area {
  flex: 1;
  padding: 12px 0;
  cursor: pointer;
}

.progress-track {
  position: relative;
  height: 3px;
  background: rgba(255, 255, 255, 0.08);
  border-radius: 2px;
  overflow: visible;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--gold-dim), var(--gold));
  border-radius: 2px;
  transition: width 0.1s linear;
}

.progress-thumb {
  position: absolute;
  top: 50%;
  transform: translate(-50%, -50%) scale(0);
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--gold);
  transition: transform 0.2s cubic-bezier(0.32, 0.72, 0, 1);
  box-shadow: 0 0 10px rgba(212, 165, 116, 0.5);
}

.progress-area:hover .progress-thumb {
  transform: translate(-50%, -50%) scale(1);
}

/* 触屏无 hover 界面：保持温润小滑块可见，便于用户精准定位当前进度 */
@media (hover: none) {
  .progress-thumb {
    transform: translate(-50%, -50%) scale(0.85);
    opacity: 0.9;
  }
}

.time-display {
  flex-shrink: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', monospace;
  font-variant-numeric: tabular-nums;
  font-size: 12px;
  color: var(--text-muted);
  min-width: 76px;
  text-align: right;
  letter-spacing: 0.5px;
}

@media (max-width: 640px) {
  .audio-player-wrapper {
    bottom: calc(12px + env(safe-area-inset-bottom, 0px));
    width: calc(100% - 24px);
    gap: 10px;
  }
  .audio-player {
    width: 100%;
    padding: 8px 12px;
    gap: 8px;
    border-radius: 28px;
  }
  .play-btn {
    width: 36px;
    height: 36px;
  }
  .time-display {
    font-size: 11px;
    min-width: 62px;
  }
}
</style>
