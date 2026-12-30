<!--
  WeChatEnvNotice - 微信内置环境提示组件
  仅在微信内置浏览器内唤起，提示用户在系统浏览器中打开或添加到主屏幕以保持息屏连播
-->
<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'

const isWeChat = ref(false)
const isDismissed = ref(false)
const bannerRef = ref(null)
let resizeObserver = null

function resetBannerVars() {
  if (typeof document === 'undefined') return
  const root = document.documentElement.style
  root.setProperty('--wechat-banner-h', '0px')
  root.setProperty('--topbar-safe-pad', 'env(safe-area-inset-top, 0px)')
}

function syncBannerMetrics() {
  if (typeof document === 'undefined') return
  if (isWeChat.value && !isDismissed.value && bannerRef.value) {
    const h = Math.ceil(bannerRef.value.getBoundingClientRect().height)
    const root = document.documentElement.style
    root.setProperty('--wechat-banner-h', `${h}px`)
    root.setProperty('--topbar-safe-pad', '0px')
  } else {
    resetBannerVars()
  }
}

function observeBanner() {
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (typeof ResizeObserver !== 'undefined' && bannerRef.value) {
    resizeObserver = new ResizeObserver(() => {
      syncBannerMetrics()
    })
    resizeObserver.observe(bannerRef.value)
  }
}

watch([isWeChat, isDismissed], async () => {
  await nextTick()
  observeBanner()
  syncBannerMetrics()
})

onMounted(() => {
  try {
    const ua = navigator.userAgent.toLowerCase()
    const inWechat = ua.includes('micromessenger')
    const dismissed = localStorage.getItem('chanyue_wechat_notice_dismissed') === 'true'
    isWeChat.value = inWechat
    isDismissed.value = dismissed
  } catch (e) {}
  window.addEventListener('resize', syncBannerMetrics, { passive: true })
})

onUnmounted(() => {
  window.removeEventListener('resize', syncBannerMetrics)
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  resetBannerVars()
})

function dismiss() {
  isDismissed.value = true
  resetBannerVars()
  try {
    localStorage.setItem('chanyue_wechat_notice_dismissed', 'true')
  } catch (e) {}
}
</script>

<template>
  <transition name="notice-slide">
    <aside
      v-if="isWeChat && !isDismissed"
      ref="bannerRef"
      class="wechat-notice-banner"
      role="status"
      aria-live="polite"
    >
      <div class="notice-inner">
        <div class="notice-main">
          <svg class="notice-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2">
            <circle cx="12" cy="12" r="10"/>
            <line x1="12" y1="8" x2="12" y2="12"/>
            <line x1="12" y1="16" x2="12.01" y2="16"/>
          </svg>
          <span class="notice-text">
            微信内置环境受系统策略限制，息屏可能中断播放。建议点击右上角「···」选择「在浏览器打开」或「添加到主屏幕」以保持后台连播。
          </span>
        </div>
        <button class="notice-close-btn" @click="dismiss" aria-label="关闭提示">
          <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2">
            <line x1="18" y1="6" x2="6" y2="18"/>
            <line x1="6" y1="6" x2="18" y2="18"/>
          </svg>
        </button>
      </div>
    </aside>
  </transition>
</template>

<style scoped>
.wechat-notice-banner {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 250;
  padding-top: env(safe-area-inset-top, 0px);
  background: #161310;
  border-bottom: 1px solid rgba(212, 165, 116, 0.2);
  pointer-events: auto;
}

.notice-inner {
  width: 100%;
  max-width: 1120px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 14px;
}

@media (min-width: 768px) {
  .notice-inner {
    padding: 9px 24px;
  }
}

.notice-main {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  flex: 1;
}

.notice-icon {
  color: var(--gold);
  flex-shrink: 0;
  margin-top: 2px;
}

.notice-text {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--text-primary);
  opacity: 0.92;
  letter-spacing: 0.2px;
}

.notice-close-btn {
  flex-shrink: 0;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  border: none;
  background: rgba(255, 255, 255, 0.06);
  color: var(--text-muted);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  touch-action: manipulation;
  transition: all 0.2s ease;
  padding: 0;
}

.notice-close-btn:hover {
  background: rgba(212, 165, 116, 0.18);
  color: var(--gold);
}

.notice-close-btn:active {
  transform: scale(0.92);
}

/* 动效 */
.notice-slide-enter-active,
.notice-slide-leave-active {
  transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.25s ease;
}

.notice-slide-enter-from,
.notice-slide-leave-to {
  opacity: 0;
  transform: translateY(-100%);
}

@media (max-width: 640px) {
  .notice-text {
    font-size: 11.5px;
    line-height: 1.45;
  }
  .notice-inner {
    padding: 7px 12px;
  }
}
</style>
