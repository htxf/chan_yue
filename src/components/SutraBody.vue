<!--
  SutraBody - 经文段落容器
  承载所有段落的滚动区域
-->
<script setup>
import SutraParagraph from './SutraParagraph.vue'

defineProps({
  paragraphs: Array,
  currentParagraphId: Number,
  currentTime: { type: Number, default: 0 },
  mode: String,
})
</script>

<template>
  <div class="sutra-body">
    <SutraParagraph
      v-for="(p, i) in paragraphs"
      :key="p.id ?? i"
      :paragraph="p"
      :active="(p.id ?? (i + 1)) === currentParagraphId"
      :index="i"
      :currentTime="currentTime"
      :mode="mode"
    />
    
    <slot name="footer"></slot>
    
    <!-- 底部自适应留白：禅听模式预留播放条96px，纯阅读模式仅留28px -->
    <div class="bottom-spacer" :class="{ 'mode-listening': mode === 'listening' }"></div>
  </div>
</template>

<style scoped>
.sutra-body {
  flex: 1;
  padding: 0 16px 20px;
  width: 100%;
  max-width: 100%;
  margin: 0 auto;
  box-sizing: border-box;
}

@media (min-width: 1024px) {
  .sutra-body {
    padding: 0 24px 28px;
  }
}

@media (min-width: 1440px) {
  .sutra-body {
    padding: 0 32px 32px;
  }
}

.bottom-spacer {
  height: 28px;
  transition: height 0.35s ease;
}

.bottom-spacer.mode-listening {
  height: 96px;
}

/* 自定义滚动条 */
.sutra-body::-webkit-scrollbar {
  width: 4px;
}
.sutra-body::-webkit-scrollbar-track {
  background: transparent;
}
.sutra-body::-webkit-scrollbar-thumb {
  background: rgba(212, 165, 116, 0.15);
  border-radius: 2px;
}
.sutra-body::-webkit-scrollbar-thumb:hover {
  background: rgba(212, 165, 116, 0.3);
}
</style>
