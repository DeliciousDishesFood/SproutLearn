<script setup lang="ts">
// 思考折叠条：展示服务端 thinking.text 编排摘要 + 工具卡；有正文后自动折叠为一行（任务包 32 C 段）。
import { computed, ref, watch } from 'vue'
import { ChevronDown, Sparkles } from 'lucide-vue-next'
import type { AssistantThinkingPayload } from '@/api/assistant'

const props = defineProps<{
  steps: AssistantThinkingPayload[]
  live: boolean
  hasContent: boolean
}>()

const open = ref(false)

watch(
  () => props.steps.length,
  () => {
    if (props.live && !props.hasContent) open.value = true
  },
  { immediate: true },
)

// 首个 delta 到达后自动收起；done 之后保持收起，不闪烁。
watch(
  () => props.hasContent,
  (value) => {
    if (value) open.value = false
  },
)

// 折叠态文案：进行中「思考过程（N 步）」→ 出正文后「已完成 N 步思考」。
const label = computed(() =>
  props.hasContent ? `已完成 ${props.steps.length} 步思考` : `思考过程（${props.steps.length} 步）`,
)
</script>

<template>
  <section class="thinking">
    <button type="button" class="thinking__head" :aria-expanded="open" @click="open = !open">
      <Sparkles :size="13" aria-hidden="true" />
      <span>{{ label }}</span>
      <ChevronDown :size="13" class="thinking__chevron" :class="{ 'is-open': open }" aria-hidden="true" />
    </button>
    <div v-show="open" class="thinking__body">
      <p v-for="step in steps.slice(0, 3)" :key="step.step">{{ step.text }}</p>
      <slot />
    </div>
  </section>
</template>

<style scoped>
.thinking {
  margin: 2px 0 4px;
}

.thinking__head {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-height: 32px;
  padding: 2px 8px 2px 6px;
  border: 1px dashed var(--line-strong);
  border-radius: 999px;
  background: transparent;
  color: var(--text-3);
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
}

.thinking__head:hover {
  border-color: var(--lime-line);
  color: var(--text);
}

.thinking__chevron {
  transition: transform var(--dur-fast) var(--ease-out);
}

.thinking__chevron.is-open {
  transform: rotate(180deg);
}

.thinking__body {
  margin: 6px 0 0;
  padding: 8px 10px;
  border-left: 2px solid var(--lime-line);
  border-radius: 0 8px 8px 0;
  background: var(--surface-alt);
  color: var(--text-3);
  font-size: 12px;
  line-height: 1.6;
}

.thinking__body p {
  margin: 0;
}

.thinking__body p + p {
  margin-top: 2px;
}

.thinking__body :deep(.tool) {
  margin-top: 8px;
}

@media (prefers-reduced-motion: reduce) {
  .thinking__chevron {
    transition: none;
  }
}
</style>
