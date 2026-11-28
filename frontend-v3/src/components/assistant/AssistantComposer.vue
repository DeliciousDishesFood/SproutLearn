<script setup lang="ts">
// 输入区：Enter 发送、Shift+Enter 换行、发送中变停止；状态行给剩余次数与冷却（PRD §3.4）。
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { ArrowUp, Square } from 'lucide-vue-next'
import { useAssistantStore } from '@/stores/assistant'
import { ASSISTANT_ERROR_TEXT } from '@/utils/constants'

const emit = defineEmits<{ (event: 'request-clear'): void }>()

const store = useAssistantStore()
const areaRef = ref<HTMLTextAreaElement | null>(null)

const canSubmit = computed(() => store.canSend && store.draft.trim().length > 0)
const placeholder = computed(() => store.lockReason || (store.isTeacher ? '问问 AI 助教…' : '问问小芽…'))
const statusText = computed(() => {
  const parts: string[] = []
  if (store.lockReason) parts.push(store.lockReason)
  else if (store.quotaText) parts.push(store.quotaText)
  if (store.storageDegraded) parts.push(ASSISTANT_ERROR_TEXT.STORAGE_DEGRADED)
  return parts.join(' · ')
})

function autosize(): void {
  const el = areaRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 120)}px`
}

function submit(): void {
  if (!canSubmit.value) return
  void store.send()
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Enter' || event.shiftKey) return
  // 中文输入法确认候选词时不发送。
  if (event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  submit()
}

watch(
  () => store.draft,
  () => void nextTick(autosize),
)

onMounted(() => {
  autosize()
  areaRef.value?.focus({ preventScroll: true })
})
</script>

<template>
  <div class="composer">
    <div class="composer__row">
      <textarea
        ref="areaRef"
        v-model="store.draft"
        class="composer__input"
        rows="1"
        maxlength="2000"
        :placeholder="placeholder"
        :disabled="store.busy || !store.canSend"
        aria-label="输入问题"
        @input="autosize"
        @keydown="onKeydown"
      />
      <button
        v-if="store.busy"
        type="button"
        class="send send--stop"
        aria-label="停止生成"
        title="停止生成"
        @click="store.stop()"
      >
        <Square :size="13" />
      </button>
      <button
        v-else
        type="button"
        class="send"
        aria-label="发送问题"
        title="发送"
        :disabled="!canSubmit"
        @click="submit"
      >
        <ArrowUp :size="16" />
      </button>
    </div>
    <div class="composer__meta">
      <span class="composer__status">{{ statusText }}</span>
      <button type="button" class="composer__clear" @click="emit('request-clear')">清空会话</button>
    </div>
  </div>
</template>

<style scoped>
.composer {
  flex: 0 0 auto;
  padding: 8px 12px max(10px, env(safe-area-inset-bottom));
  border-top: 1px solid var(--line-soft);
  background: var(--surface);
}

.composer__row {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 5px 5px 5px 12px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--surface-alt);
}

.composer__row:focus-within {
  border-color: var(--lime-line);
  background: var(--surface);
  box-shadow: var(--focus);
}

.composer__input {
  flex: 1 1 auto;
  min-height: 32px;
  max-height: 120px;
  padding: 6px 0;
  border: none;
  background: transparent;
  color: var(--text);
  font: inherit;
  font-size: 13.5px;
  line-height: 1.55;
  resize: none;
  outline: none;
}

.composer__input::placeholder {
  color: var(--tertiary);
}

.send {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 44px;
  height: 44px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: var(--lime);
  color: var(--lime-ink);
  cursor: pointer;
  transition: filter var(--dur-fast) var(--ease-out), transform var(--dur-fast) var(--ease-out);
}

.send:hover:not(:disabled) {
  filter: brightness(1.04);
  transform: translateY(-1px);
}

.send:disabled {
  background: var(--surface-sunken);
  color: var(--tertiary);
  cursor: not-allowed;
}

.send--stop {
  background: var(--graphite);
  color: var(--graphite-ink);
}

.composer__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-height: 20px;
  margin-top: 4px;
  padding: 0 2px;
  font-size: 10.5px;
  color: var(--text-3);
}

.composer__status {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.composer__clear {
  flex: 0 0 auto;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--muted);
  font: inherit;
  font-size: 10.5px;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (max-width: 640px) {
  .composer {
    padding: 8px 12px max(12px, env(safe-area-inset-bottom));
  }

  /* iOS 聚焦输入框不缩放：移动端 16px。 */
  .composer__input {
    font-size: 16px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .send {
    transition: none;
  }

  .send:hover:not(:disabled) {
    transform: none;
  }
}
</style>
