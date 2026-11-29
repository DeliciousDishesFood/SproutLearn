<script setup lang="ts">
// 工具调用卡：中文工具名 + 参数摘要 + 状态 + 耗时；不展示内部 ID 与英文工具名（PRD §4.6）。
import { computed } from 'vue'
import { ChevronDown, CircleCheck, Loader2, Lock, SearchX, TriangleAlert, Wrench } from 'lucide-vue-next'
import type { AssistantToolState } from '@/stores/assistant'
import { ASSISTANT_ERROR_TEXT, ASSISTANT_TOOL_LABEL } from '@/utils/constants'
import { useAssistantStore } from '@/stores/assistant'

const props = defineProps<{
  tool: AssistantToolState
  messageIndex: number
}>()

const store = useAssistantStore()

const label = computed(() => ASSISTANT_TOOL_LABEL[props.tool.toolName] ?? '查询')
// 契约只有 ok/denied/error 三态；服务端工具超时以 status=error + summary 承载，
// 前端只据服务端给的摘要识别「超时」，不新增字段、不推断内容（PRD §5.7 / AC-M1-27）。
const timedOut = computed(
  () => props.tool.status === 'error' && (props.tool.summary ?? '').includes('超时'),
)
/** 知识库检索返回 denied：是「查不到」而不是权限问题，文案不吓人、给替代路径。 */
const knowledgeMissed = computed(
  () => props.tool.toolName === 'knowledge_search' && props.tool.status === 'denied',
)
const statusText = computed(() => {
  if (timedOut.value) return ASSISTANT_ERROR_TEXT.TOOL_TIMEOUT
  if (knowledgeMissed.value) return ASSISTANT_ERROR_TEXT.KNOWLEDGE_MISSED_STATUS
  switch (props.tool.status) {
    case 'running':
      return '查询中'
    case 'ok':
      return '完成'
    case 'denied':
      return '无权访问'
    default:
      return '失败'
  }
})
const summary = computed(() => {
  if (knowledgeMissed.value) return ASSISTANT_ERROR_TEXT.KNOWLEDGE_MISSED
  if (props.tool.summary) return props.tool.summary
  if (props.tool.status === 'denied') return ASSISTANT_ERROR_TEXT.TOOL_DENIED
  if (props.tool.status === 'error') return ASSISTANT_ERROR_TEXT.TOOL_UNAVAILABLE
  if (props.tool.status === 'running') return '正在查询…'
  return '已返回结果'
})
const argText = computed(() => {
  const args = props.tool.args
  if (!args) return ''
  const parts: string[] = []
  const range = args.range_days
  if (typeof range === 'number') parts.push(`最近 ${range} 天`)
  const status = args.status
  if (typeof status === 'string') parts.push(status === 'published' ? '已发布' : status)
  const tag = args.knowledge_tag
  if (typeof tag === 'string' && tag) parts.push(`知识点「${tag}」`)
  const keyword = args.keyword ?? args.query
  if (typeof keyword === 'string' && keyword.trim()) parts.push(`关键词「${keyword.trim().slice(0, 40)}」`)
  return parts.join(' · ')
})
const elapsedText = computed(() =>
  props.tool.elapsedMs === undefined ? '' : `${props.tool.elapsedMs} ms`,
)

function toggle(): void {
  store.toggleTool(props.messageIndex)
}
</script>

<template>
  <section class="tool" :class="[`tool--${tool.status}`, { 'tool--timeout': timedOut, 'tool--missed': knowledgeMissed }]">
    <button type="button" class="tool__head" :aria-expanded="tool.expanded === true" @click="toggle">
      <span class="tool__icon" aria-hidden="true">
        <Loader2 v-if="tool.status === 'running'" :size="14" class="tool__spin" />
        <SearchX v-else-if="knowledgeMissed" :size="14" />
        <CircleCheck v-else-if="tool.status === 'ok'" :size="14" />
        <Lock v-else-if="tool.status === 'denied'" :size="14" />
        <TriangleAlert v-else-if="tool.status === 'error'" :size="14" />
        <Wrench v-else :size="14" />
      </span>
      <span class="tool__name">{{ label }}</span>
      <span class="tool__chip">{{ statusText }}</span>
      <span v-if="elapsedText" class="tool__elapsed">{{ elapsedText }}</span>
      <ChevronDown :size="13" class="tool__chevron" :class="{ 'is-open': tool.expanded }" aria-hidden="true" />
    </button>
    <div v-show="tool.expanded" class="tool__body">
      <p v-if="argText"><b>参数摘要</b>{{ argText }}</p>
      <p><b>结果摘要</b>{{ summary }}</p>
      <p v-if="timedOut" class="tool__note">{{ ASSISTANT_ERROR_TEXT.TOOL_TIMEOUT_HINT }}</p>
    </div>
  </section>
</template>

<style scoped>
.tool {
  margin: 6px 0;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-alt);
  overflow: hidden;
}

.tool__head {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  min-height: 44px;
  padding: 0 10px;
  border: none;
  background: transparent;
  color: var(--text);
  font: inherit;
  font-size: 12.5px;
  text-align: left;
  cursor: pointer;
}

.tool__icon {
  display: grid;
  place-items: center;
  color: var(--lime-text);
}

.tool--denied .tool__icon {
  color: var(--danger);
}

.tool--error .tool__icon {
  color: var(--amber);
}

.tool__name {
  font-weight: 600;
}

.tool__chip {
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--surface-sunken);
  color: var(--text-3);
  font-size: 10.5px;
}

.tool--ok .tool__chip {
  background: var(--lime-wash);
  color: var(--lime-text);
}

.tool--denied .tool__chip {
  background: var(--danger-soft);
  color: var(--danger);
}

.tool--error .tool__chip {
  background: var(--amber-soft);
  color: var(--amber);
}

.tool--timeout .tool__chip {
  background: var(--amber-soft);
  color: var(--amber);
}

/* 「暂时查不到」是中性结果，不用拒绝态的红色。 */
.tool--missed .tool__icon,
.tool--missed .tool__chip {
  color: var(--amber);
}

.tool--missed .tool__chip {
  background: var(--amber-soft);
}

.tool__note {
  margin: 6px 0 0;
  color: var(--amber);
  font-size: 11px;
}

.tool__elapsed {
  margin-left: auto;
  color: var(--text-3);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
}

.tool__chevron {
  color: var(--muted);
  transition: transform var(--dur-fast) var(--ease-out);
}

.tool__chevron.is-open {
  transform: rotate(180deg);
}

.tool__body {
  padding: 0 10px 10px;
  color: var(--text-3);
  font-size: 12px;
  line-height: 1.6;
}

.tool__body p {
  margin: 4px 0 0;
}

.tool__body b {
  display: block;
  color: var(--muted);
  font-size: 10.5px;
  font-weight: 600;
}

.tool__spin {
  animation: tool-spin 0.9s linear infinite;
}

@keyframes tool-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .tool__spin {
    animation: none;
  }

  .tool__chevron {
    transition: none;
  }
}
</style>
