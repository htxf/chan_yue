/**
 * useNetworkNotice - 网络环境与长篇音频流量感知
 * 仅依据真实物理连接类型 (type === 'cellular') 判定蜂窝网络，
 * 避免将带宽估算字段 effectiveType ('4g') 误判为桌面端移动网络。
 */
import { ref } from 'vue'

const isCellular = ref(false)
const isKnownWifiOrWired = ref(false)
const isSaveData = ref(false)
let initialized = false

function getConnection() {
  if (typeof navigator === 'undefined') return null
  return navigator.connection || navigator.mozConnection || navigator.webkitConnection || null
}

function isMobileDevice() {
  if (typeof navigator === 'undefined') return false
  return /Android|iPhone|iPad|iPod|Mobile/i.test(navigator.userAgent || '')
}

function syncConnectionState() {
  const conn = getConnection()
  if (!conn) {
    isCellular.value = false
    isKnownWifiOrWired.value = false
    isSaveData.value = false
    return
  }
  isCellular.value = conn.type === 'cellular'
  isKnownWifiOrWired.value = conn.type === 'wifi' || conn.type === 'ethernet'
  isSaveData.value = conn.saveData === true
}

function ensureListenerInitialized() {
  if (initialized) return
  initialized = true
  try {
    syncConnectionState()
    const conn = getConnection()
    if (conn && typeof conn.addEventListener === 'function') {
      conn.addEventListener('change', syncConnectionState)
    }
  } catch (e) {
    // 忽略受限环境下的 API 访问异常
  }
}

export function useNetworkNotice() {
  ensureListenerInitialized()

  /**
   * 获取针对特定经典的流量提示信息
   * @param {string} bookId 经卷 ID
   * @returns {string|null} 提示文案，null 表示无需提示
   */
  function getTrafficNotice(bookId) {
    const isLongSutra = bookId === 'dizangjing'

    if (isCellular.value) {
      return isLongSutra
        ? '当前处于移动蜂窝网络，长篇经文单品约 15MB，建议在 Wi-Fi 环境下持诵。'
        : '当前处于移动蜂窝网络，持诵音频将消耗移动流量。'
    }
    if (isKnownWifiOrWired.value) {
      return null
    }
    if (isSaveData.value) {
      return '已开启省流量模式，持诵音频将消耗数据流量。'
    }
    if (isMobileDevice() && isLongSutra) {
      return '长篇经文音频单品约 15MB，建议在 Wi-Fi 环境下持诵。'
    }
    return null
  }

  return {
    isCellular,
    getTrafficNotice
  }
}
