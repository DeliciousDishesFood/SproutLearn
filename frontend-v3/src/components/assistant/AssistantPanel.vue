<script setup lang="ts">
// 助手面板：role=dialog、Esc、移动端焦点陷阱；桌面不锁页面滚动（PRD §3.3 / §3.7）。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { useAssistantStore } from '@/stores/assistant'
import { ASSISTANT_ERROR_TEXT } from '@/utils/constants'
import { useFocusTrap } from '@/composables/useFocusTrap'
import AssistantHeader from './AssistantHeader.vue'
import AssistantMessageList from './AssistantMessageList.vue'
import AssistantComposer from './AssistantComposer.vue'
import AssistantErrorBar from './AssistantErrorBar.vue'
import AssistantSessionDrawer from './AssistantSessionDrawer.vue'
import AssistantConfirmDialog from './AssistantConfirmDialog.vue'

const auth = useAuthStore()
const store = useAssistantStore()
const panelRef = ref<HTMLElement | null>(null)
const isMobile = ref(false)
const dialog = ref<'' | 'clear' | 'clearAll'>('')
let media: MediaQueryList | null = null

const panelLabel = computed(() => (auth.isTeacher ? 'AI 助教' : '小芽助手'))

const dialogMeta = computed(() => {
  if (dialog.value === 'clearAll') {
    return {
      title: '清空全部会话',
      message: '将删除本机保存的所有会话记录，服务端数据不受影响。',
      confirmLabel: '全部清空',
      danger: true,
    }
  }
  return {
    title: '清空当前会话',
    message: '将删除本会话消息并开始新对话，服务端不会删除任何数据。',
    confirmLabel: '清空',
    danger: false,
  }
})

useFocusTrap({
  active: () => store.open && isMobile.value,
  container: panelRef,
  onEscape: () => {
    if (dialog.value) dialog.value = ''
    else store.closePanel()
  },
})

function onMediaChange(): void {
  isMobile.value = media?.matches ?? false
}

function onWindowKeydown(event: KeyboardEvent): void {
  if (!store.open) return
  if (event.key !== 'Escape' || isMobile.value) return
  if (dialog.value) {
    dialog.value = ''
    return
  }
  store.closePanel()
}

function confirmDialog(): void {
  if (dialog.value === 'clear') store.clearActiveMessages()
  else if (dialog.value === 'clearAll') store.clearAllSessions()
  dialog.value = ''
}

onMounted(() => {
  media = window.matchMedia('(max-width: 640px)')
  onMediaChange()
  media.addEventListener('change', onMediaChange)
  document.addEventListener('keydown', onWindowKeydown)
  void store.refreshQuota()
})

onBeforeUnmount(() => {
  media?.removeEventListener('change', onMediaChange)
  document.removeEventListener('keydown', onWindowKeydown)
})
</script>

<template>
  <section ref="panelRef" class="panel" role="dialog" aria-modal="true" :aria-label="panelLabel">
    <AssistantHeader />

    <template v-if="store.view === 'chat'">
      <AssistantMessageList />
      <p v-if="store.degradedNotice" class="degraded" role="status">
        {{ ASSISTANT_ERROR_TEXT.DEGRADED }}
        <button type="button" class="degraded__close" aria-label="关闭降级提示" @click="store.degradedNotice = false">
          ×
        </button>
      </p>
      <AssistantErrorBar v-if="store.errorBar" :error="store.errorBar" />
      <AssistantComposer @request-clear="dialog = 'clear'" />
    </template>

    <AssistantSessionDrawer v-else @request-clear-all="dialog = 'clearAll'" />

    <AssistantConfirmDialog
      v-if="dialog"
      :title="dialogMeta.title"
      :message="dialogMeta.message"
      :confirm-label="dialogMeta.confirmLabel"
      :danger="dialogMeta.danger"
      @confirm="confirmDialog"
      @cancel="dialog = ''"
    />
  </section>
</template>

<style scoped>
.panel {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: calc(var(--z-modal) - 5);
  display: flex;
  flex-direction: column;
  width: 400px;
  height: min(640px, calc(100dvh - 48px));
  max-height: calc(100dvh - 48px);
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: var(--surface);
  box-shadow: var(--sheet-shadow);
  animation: panel-in var(--dur-sheet) var(--ease-sheet);
}

@keyframes panel-in {  from {
    opacity: 0;
    transform: translateY(12px) scale(0.98);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.degraded {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0 12px 6px;
  padding: 6px 10px;
  border-radius: 9px;
  background: var(--lime-wash);
  color: var(--lime-text);
  font-size: 11px;
}

.degraded__close {
  margin-left: auto;
  padding: 0 2px;
  border: none;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

@media (max-width: 980px) {
  .panel {
    right: 20px;
    bottom: 20px;
    width: 380px;
    height: min(620px, calc(100dvh - 40px));
    max-height: calc(100dvh - 40px);
    border-radius: 18px;
  }
}

@media (max-width: 640px) {
  .panel {
    inset: 0;
    width: 100%;
    height: 100dvh;
    max-height: 100dvh;
    border: none;
    border-radius: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .panel {
    animation: none;
  }
}
</style>
