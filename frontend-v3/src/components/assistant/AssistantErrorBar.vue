<script setup lang="ts">
// 错误条：42901 不给“重试”（后端 retryable=false），只给配额说明与入口引导（PRD §3.6 / §11.3）。
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { X } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useAssistantStore, type AssistantErrorState } from '@/stores/assistant'
import { ASSISTANT_ERROR_TEXT, ERROR_CODE } from '@/utils/constants'

const props = defineProps<{ error: AssistantErrorState }>()

const auth = useAuthStore()
const store = useAssistantStore()
const router = useRouter()

const title = computed(() => {
  if (props.error.kind === 'quota') return props.error.message || ASSISTANT_ERROR_TEXT.QUOTA_DAILY
  if (props.error.kind === 'start') return ASSISTANT_ERROR_TEXT.START_FAILED
  if (props.error.code === ERROR_CODE.RATE_LIMITED) return props.error.message || ASSISTANT_ERROR_TEXT.QUOTA_DAILY
  if (props.error.code === ERROR_CODE.DEPENDENCY_UNAVAILABLE) return ASSISTANT_ERROR_TEXT.UNAVAILABLE
  if (props.error.code === ERROR_CODE.INTERNAL_ERROR) return ASSISTANT_ERROR_TEXT.SERVER
  return props.error.message || ASSISTANT_ERROR_TEXT.INTERRUPTED
})

const detail = computed(() => {
  if (props.error.kind === 'quota') return store.quotaText || '明日 0 点恢复'
  if (props.error.kind === 'interrupted') return '已生成内容已保留'
  return ''
})

const homeLabel = computed(() => (auth.isTeacher ? '去工作台' : '去学习台'))

function goHome(): void {
  store.closePanel()
  void router.push(auth.isTeacher ? '/teacher' : '/student')
}
</script>

<template>
  <div class="err" :class="`err--${error.kind}`" role="alert">
    <div class="err__text">
      <strong>{{ title }}</strong>
      <span v-if="detail">{{ detail }}</span>
    </div>
    <div class="err__actions">
      <button v-if="error.kind === 'quota'" type="button" class="err__btn" @click="goHome">
        {{ homeLabel }}
      </button>
      <button
        v-else-if="error.retryable"
        type="button"
        class="err__btn err__btn--primary"
        @click="store.retry()"
      >
        重试
      </button>
      <button type="button" class="err__close" aria-label="关闭错误提示" @click="store.errorBar = null">
        <X :size="13" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.err {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 12px 6px;
  padding: 8px 8px 8px 12px;
  border: 1px solid var(--amber-line);
  border-radius: 12px;
  background: var(--amber-soft);
}

.err--quota {
  border-color: var(--line-strong);
  background: var(--surface-sunken);
}

.err__text {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
  font-size: 12px;
  color: var(--text);
}

.err__text strong {
  font-weight: 600;
}

.err__text span {
  color: var(--text-3);
  font-size: 11px;
}

.err__actions {
  display: flex;
  align-items: center;
  gap: 2px;
  margin-left: auto;
}

.err__btn {
  min-height: 32px;
  padding: 0 10px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface);
  color: var(--text);
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
  white-space: nowrap;
}

.err__btn--primary {
  border-color: var(--lime-line);
  background: var(--lime-wash);
  color: var(--lime-text);
}

.err__close {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}

.err__close:hover {
  background: var(--surface);
}
</style>
