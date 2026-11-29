<script setup lang="ts">
// 单条消息：用户气泡（纯文本）/ 助手气泡（Markdown 唯一出口 + 思考条 + 工具卡）。
import { computed } from 'vue'
import { useAssistantStore } from '@/stores/assistant'
import { ASSISTANT_ERROR_TEXT } from '@/utils/constants'
import { renderMarkdown } from '@/utils/markdown'
import type { AssistantMessageRecord } from '@/stores/assistant'
import AssistantThinking from './AssistantThinking.vue'
import AssistantToolCard from './AssistantToolCard.vue'

const props = defineProps<{
  message: AssistantMessageRecord
  index: number
  isLast: boolean
}>()

const store = useAssistantStore()
const rendered = computed(() => renderMarkdown(props.message.content))
const streaming = computed(() => props.isLast && store.busy)
const waiting = computed(() => streaming.value && !props.message.content && !props.message.tool)
const hasContent = computed(() => props.message.content.length > 0)
</script>

<template>
  <div class="msg" :class="`msg--${message.role}`">
    <template v-if="message.role === 'user'">
      <p class="bubble bubble--user">{{ message.content }}</p>
    </template>

    <template v-else>
      <AssistantThinking
        v-if="message.thinking?.length"
        :steps="message.thinking"
        :live="streaming"
        :has-content="hasContent"
      >
        <AssistantToolCard v-if="message.tool" :tool="message.tool" :message-index="index" />
      </AssistantThinking>
      <AssistantToolCard
        v-else-if="message.tool"
        :tool="message.tool"
        :message-index="index"
      />

      <div v-if="waiting" class="bubble bubble--assistant bubble--waiting" aria-label="正在思考">
        <span class="dot" />
        <span class="dot" />
        <span class="dot" />
      </div>

      <div v-else-if="hasContent" class="bubble bubble--assistant">
        <!-- eslint-disable-next-line vue/no-v-html -- 唯一出口已过 DOMPurify -->
        <div class="md" v-html="rendered" />
        <span v-if="streaming" class="caret" aria-hidden="true" />
      </div>

      <p v-if="message.stopped" class="msg__note">{{ ASSISTANT_ERROR_TEXT.STOPPED }}</p>
      <p v-else-if="message.truncated" class="msg__note">{{ ASSISTANT_ERROR_TEXT.TRUNCATED }}</p>
    </template>
  </div>
</template>

<style scoped>
.msg {
  display: flex;
  flex-direction: column;
  max-width: 100%;
}

.msg--user {
  align-items: flex-end;
}

.msg--assistant {
  align-items: flex-start;
}

.bubble {
  margin: 0;
  padding: 8px 12px;
  border-radius: 14px;
  font-size: 13.5px;
  line-height: 1.68;
  overflow-wrap: anywhere;
}

.bubble--user {
  max-width: 85%;
  background: var(--lime-wash);
  border: 1px solid var(--lime-line);
  color: var(--text);
  white-space: pre-wrap;
}

.bubble--assistant {
  max-width: 100%;
  background: var(--surface-alt);
  border: 1px solid var(--line-soft);
  color: var(--text);
}

.bubble--waiting {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 34px;
  padding: 0 14px;
}

.dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--lime-text);
  animation: dot-blink 1.1s ease-in-out infinite;
}

.dot:nth-child(2) {
  animation-delay: 0.16s;
}

.dot:nth-child(3) {
  animation-delay: 0.32s;
}

.caret {
  display: inline-block;
  width: 6px;
  height: 13px;
  margin-left: 2px;
  background: var(--lime-text);
  vertical-align: -2px;
  animation: caret-blink 1s step-end infinite;
}

.msg__note {
  margin: 4px 0 0;
  color: var(--text-3);
  font-size: 11px;
}

/* Markdown 渲染面：代码块/表格内部滚动，不撑破面板（PRD §4.4）。 */
.md {
  font-size: 13.5px;
  line-height: 1.7;
}

.md :deep(p) {
  margin: 0 0 6px;
}

.md :deep(p:last-child) {
  margin-bottom: 0;
}

.md :deep(h1),
.md :deep(h2),
.md :deep(h3),
.md :deep(h4),
.md :deep(h5),
.md :deep(h6) {
  margin: 10px 0 6px;
  font-size: 14px;
  line-height: 1.4;
}

.md :deep(ul),
.md :deep(ol) {
  margin: 4px 0;
  padding-left: 18px;
}

.md :deep(blockquote) {
  margin: 6px 0;
  padding: 2px 10px;
  border-left: 2px solid var(--lime-line);
  color: var(--text-3);
}

.md :deep(a) {
  color: var(--lime-text);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.md :deep(hr) {
  margin: 10px 0;
  border: none;
  border-top: 1px solid var(--line);
}

.md :deep(code) {
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--code-bg);
  color: var(--code-text);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px;
}

.md :deep(pre) {
  max-width: 100%;
  max-height: 320px;
  margin: 6px 0;
  padding: 10px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--code-bg);
  overflow: auto;
}

.md :deep(pre code) {
  padding: 0;
  background: transparent;
  font-size: 12px;
  line-height: 1.55;
  white-space: pre;
}

.md :deep(table) {
  display: block;
  max-width: 100%;
  margin: 6px 0;
  border-collapse: collapse;
  overflow-x: auto;
  font-size: 12.5px;
}

.md :deep(th),
.md :deep(td) {
  padding: 4px 8px;
  border: 1px solid var(--line);
  white-space: nowrap;
}

.md :deep(th) {
  background: var(--surface-sunken);
  font-weight: 600;
}

@keyframes dot-blink {
  0%,
  100% {
    opacity: 0.25;
    transform: translateY(0);
  }
  50% {
    opacity: 1;
    transform: translateY(-2px);
  }
}

@keyframes caret-blink {
  0%,
  50% {
    opacity: 1;
  }
  51%,
  100% {
    opacity: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .dot,
  .caret {
    animation: none;
  }
}
</style>
