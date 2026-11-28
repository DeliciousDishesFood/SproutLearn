<script setup lang="ts">
// 本地二次确认：仅用于清空/删除会话，不复用 confirm_request 事件（PRD §5.9）。
withDefaults(
  defineProps<{
    title: string
    message: string
    confirmLabel?: string
    danger?: boolean
  }>(),
  { confirmLabel: '确认', danger: false },
)

const emit = defineEmits<{ (event: 'confirm'): void; (event: 'cancel'): void }>()
</script>

<template>
  <div class="confirm" role="alertdialog" aria-modal="true" :aria-label="title">
    <div class="confirm__panel">
      <h3 class="confirm__title">{{ title }}</h3>
      <p class="confirm__message">{{ message }}</p>
      <div class="confirm__actions">
        <button type="button" class="btn btn--sm" autofocus @click="emit('cancel')">取消</button>
        <button
          type="button"
          class="btn btn--sm"
          :class="danger ? 'btn--danger' : 'btn--primary'"
          @click="emit('confirm')"
        >
          {{ confirmLabel }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.confirm {
  position: absolute;
  inset: 0;
  z-index: 4;
  display: grid;
  place-items: center;
  padding: 20px;
  background: var(--overlay);
  animation: confirm-fade var(--dur-fast) var(--ease-out);
}

.confirm__panel {
  width: 100%;
  max-width: 300px;
  padding: 16px;
  border: 1px solid var(--line);
  border-radius: 16px;
  background: var(--surface);
  box-shadow: var(--sheet-shadow);
}

.confirm__title {
  margin: 0;
  font-size: 14px;
  color: var(--text);
}

.confirm__message {
  margin: 8px 0 14px;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.confirm__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

@keyframes confirm-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .confirm {
    animation: none;
  }
}
</style>
