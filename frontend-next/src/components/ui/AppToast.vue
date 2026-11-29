<script setup lang="ts">
import Icon from '@/components/Icon.vue'
import { toast, type ToastItem, type ToastTone } from '@/composables/useToast'

const iconFor: Record<ToastTone, string> = {
  success: 'check',
  error: 'alert',
  warning: 'alert',
  info: 'info',
}

function isAssertive(item: ToastItem): boolean {
  return item.tone === 'error' || item.tone === 'warning'
}
</script>

<template>
  <Teleport to="body">
    <div class="ui-toasts" role="region" aria-label="通知">
      <TransitionGroup name="ui-toast" tag="div" class="ui-toasts__stack">
        <div
          v-for="item in toast.items"
          :key="item.id"
          class="ui-toast"
          :class="`ui-toast--${item.tone}`"
          :role="isAssertive(item) ? 'alert' : 'status'"
          :aria-live="isAssertive(item) ? 'assertive' : 'polite'"
        >
          <span class="ui-toast__icon" aria-hidden="true">
            <Icon :name="iconFor[item.tone]" :size="16" :stroke="2" />
          </span>
          <div class="ui-toast__copy">
            <p class="ui-toast__title">{{ item.title }}</p>
            <p v-if="item.description" class="ui-toast__desc">{{ item.description }}</p>
          </div>
          <button
            class="ui-toast__close"
            type="button"
            aria-label="关闭通知"
            @click="toast.dismiss(item.id)"
          >
            <Icon name="close" :size="14" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<style scoped>
.ui-toasts {
  position: fixed;
  top: 18px;
  right: 18px;
  z-index: 90;
  width: min(380px, calc(100vw - 36px));
  pointer-events: none;
}

.ui-toasts__stack {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}

.ui-toast {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 12px 12px 13px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.94);
  box-shadow: var(--shadow-pop);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  pointer-events: auto;
}

.ui-toast--success {
  border-color: var(--color-success-line);
}

.ui-toast--error {
  border-color: #f0cfcb;
}

.ui-toast--warning {
  border-color: var(--color-warn-line);
}

.ui-toast--info {
  border-color: var(--color-info-line);
}

.ui-toast__icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 28px;
  height: 28px;
  border-radius: 50%;
}

.ui-toast--success .ui-toast__icon {
  background: var(--color-success-wash);
  color: var(--color-success);
}

.ui-toast--error .ui-toast__icon {
  background: #fdf1ef;
  color: var(--color-danger);
}

.ui-toast--warning .ui-toast__icon {
  background: var(--color-warn-wash);
  color: var(--color-warn);
}

.ui-toast--info .ui-toast__icon {
  background: var(--color-info-wash);
  color: var(--color-info);
}

.ui-toast__copy {
  flex: 1;
  min-width: 0;
  padding-top: 2px;
}

.ui-toast__title {
  margin: 0;
  font-size: var(--text-base);
  font-weight: 650;
  line-height: 1.4;
  color: var(--color-ink);
}

.ui-toast__desc {
  margin: 3px 0 0;
  font-size: var(--text-xs);
  line-height: 1.55;
  color: var(--color-ink-2);
}

.ui-toast__close {
  display: grid;
  place-items: center;
  flex: none;
  width: 24px;
  height: 24px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--color-ink-3);
  transition:
    background var(--dur),
    color var(--dur);
}

.ui-toast__close:hover {
  background: rgba(19, 26, 21, 0.06);
  color: var(--color-ink);
}

.ui-toast-enter-active,
.ui-toast-leave-active {
  transition:
    opacity 180ms ease,
    transform 220ms var(--ease-out);
}

.ui-toast-enter-from,
.ui-toast-leave-to {
  opacity: 0;
  transform: translateY(-6px) scale(0.985);
}

.ui-toast-move {
  transition: transform 220ms var(--ease-out);
}

@media (max-width: 560px) {
  .ui-toasts {
    top: auto;
    right: 12px;
    bottom: max(12px, env(safe-area-inset-bottom));
    left: 12px;
    width: auto;
  }
}

@media (prefers-reduced-motion: reduce) {
  .ui-toast-enter-active,
  .ui-toast-leave-active,
  .ui-toast-move {
    transition: none;
  }
}
</style>
