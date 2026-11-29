<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'quiet'
    size?: 'sm' | 'md' | 'lg'
    type?: 'button' | 'submit' | 'reset'
    loading?: boolean
    disabled?: boolean
    block?: boolean
    iconOnly?: boolean
  }>(),
  {
    variant: 'primary',
    size: 'md',
    type: 'button',
    loading: false,
    disabled: false,
    block: false,
    iconOnly: false,
  },
)

const emit = defineEmits<{ click: [event: MouseEvent] }>()

const classes = computed(() => [
  `ui-btn--${props.variant}`,
  `ui-btn--${props.size}`,
  {
    'is-block': props.block,
    'is-icon': props.iconOnly,
    'is-loading': props.loading,
  },
])

function onClick(event: MouseEvent): void {
  if (props.disabled || props.loading) {
    event.preventDefault()
    return
  }
  emit('click', event)
}
</script>

<template>
  <button
    :type="type"
    class="ui-btn"
    :class="classes"
    :disabled="disabled || loading"
    :aria-busy="loading || undefined"
    @click="onClick"
  >
    <span v-if="loading" class="ui-btn__spinner" aria-hidden="true" />
    <span v-else-if="$slots.icon" class="ui-btn__icon" aria-hidden="true">
      <slot name="icon" />
    </span>
    <span v-if="$slots.default" class="ui-btn__label"><slot /></span>
    <span v-if="$slots.trailing" class="ui-btn__trailing" aria-hidden="true">
      <slot name="trailing" />
    </span>
  </button>
</template>

<style scoped>
.ui-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  border: 1px solid transparent;
  border-radius: var(--radius-full);
  font-weight: 600;
  letter-spacing: 0.005em;
  white-space: nowrap;
  transition:
    background var(--dur),
    border-color var(--dur),
    color var(--dur),
    transform var(--dur) var(--ease-out),
    opacity var(--dur);
}

.ui-btn:active:not(:disabled) {
  transform: translateY(1px) scale(0.995);
}

.ui-btn:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.ui-btn--sm {
  height: 32px;
  padding: 0 12px;
  font-size: var(--text-xs);
}

.ui-btn--md {
  height: 40px;
  padding: 0 17px;
  font-size: var(--text-base);
}

.ui-btn--lg {
  height: 48px;
  padding: 0 22px;
  font-size: var(--text-md);
}

.ui-btn--primary {
  background: var(--color-lime);
  color: #16200a;
  box-shadow: inset 0 0 0 1px rgba(20, 22, 15, 0.08);
}

.ui-btn--primary:hover:not(:disabled) {
  background: var(--color-lime-hi);
}

.ui-btn--secondary {
  border-color: var(--color-line);
  background: rgba(255, 255, 255, 0.6);
  color: var(--color-ink);
}

.ui-btn--secondary:hover:not(:disabled) {
  border-color: rgba(19, 26, 21, 0.24);
  background: #fff;
}

.ui-btn--ghost {
  background: transparent;
  color: var(--color-ink-2);
}

.ui-btn--ghost:hover:not(:disabled) {
  background: rgba(19, 26, 21, 0.055);
  color: var(--color-ink);
}

.ui-btn--danger {
  border-color: var(--color-danger);
  background: transparent;
  color: var(--color-danger);
}

.ui-btn--danger:hover:not(:disabled) {
  background: #fdf1ef;
}

.ui-btn--quiet {
  background: transparent;
  color: var(--color-lime-deep);
  padding-inline: var(--space-2);
}

.ui-btn--quiet:hover:not(:disabled) {
  background: var(--color-lime-wash);
}

.ui-btn.is-block {
  width: 100%;
}

.ui-btn.is-icon {
  width: 40px;
  padding: 0;
}

.ui-btn--sm.is-icon {
  width: 32px;
}

.ui-btn--lg.is-icon {
  width: 48px;
}

.ui-btn__label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.ui-btn__icon,
.ui-btn__trailing {
  display: inline-grid;
  place-items: center;
  flex: none;
}

.ui-btn__spinner {
  width: 14px;
  height: 14px;
  border: 2px solid currentColor;
  border-top-color: transparent;
  border-radius: 50%;
  animation: ui-btn-spin 700ms linear infinite;
}

@keyframes ui-btn-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ui-btn,
  .ui-btn__spinner {
    animation: none;
    transition: none;
  }
}
</style>
