<script setup lang="ts">
import { useId } from 'vue'

const props = withDefaults(
  defineProps<{
    id?: string
    label: string
    description?: string
    disabled?: boolean
  }>(),
  { disabled: false },
)

const model = defineModel<boolean>({ default: false })
const uid = useId()
const inputId = props.id ?? uid
</script>

<template>
  <label
    class="ui-checkbox"
    :class="{ 'is-disabled': disabled, 'is-checked': model }"
    :for="inputId"
  >
    <input
      :id="inputId"
      v-model="model"
      class="ui-checkbox__input"
      type="checkbox"
      :disabled="disabled"
    />
    <span class="ui-checkbox__box" aria-hidden="true">
      <svg viewBox="0 0 16 16" fill="none">
        <path d="m3.5 8.2 3 3 6-6.4" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
      </svg>
    </span>
    <span class="ui-checkbox__copy">
      <span class="ui-checkbox__label">{{ label }}</span>
      <span v-if="description" class="ui-checkbox__desc">{{ description }}</span>
    </span>
  </label>
</template>

<style scoped>
.ui-checkbox {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  min-width: 0;
  cursor: pointer;
  user-select: none;
}

.ui-checkbox.is-disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.ui-checkbox__input {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.ui-checkbox__box {
  display: grid;
  place-items: center;
  flex: none;
  width: 19px;
  height: 19px;
  margin-top: 1px;
  border: 1.5px solid #b8c5bc;
  border-radius: 5px;
  background: #fff;
  color: transparent;
  transition:
    border-color var(--dur),
    background var(--dur),
    color var(--dur);
}

.ui-checkbox__box svg {
  width: 13px;
  height: 13px;
}

.ui-checkbox.is-checked .ui-checkbox__box {
  border-color: var(--color-lime-deep);
  background: var(--color-lime);
  color: #16200a;
}

.ui-checkbox__input:focus-visible + .ui-checkbox__box {
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.3);
}

.ui-checkbox__copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.ui-checkbox__label {
  font-size: var(--text-base);
  font-weight: 550;
  line-height: 1.4;
}

.ui-checkbox__desc {
  font-size: var(--text-xs);
  line-height: 1.5;
  color: var(--color-ink-3);
}

@media (prefers-reduced-motion: reduce) {
  .ui-checkbox__box {
    transition: none;
  }
}
</style>
