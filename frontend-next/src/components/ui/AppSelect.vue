<script setup lang="ts">
import { computed, useId } from 'vue'
import Icon from '@/components/Icon.vue'

interface SelectOption {
  value: string | number
  label: string
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    id?: string
    label?: string
    options: SelectOption[]
    placeholder?: string
    hint?: string
    error?: string
    disabled?: boolean
    required?: boolean
  }>(),
  { disabled: false, required: false },
)

const model = defineModel<string | number>({ default: '' })
const uid = useId()
const selectId = computed(() => props.id ?? uid)
const errorId = computed(() => `${selectId.value}-error`)
const hintId = computed(() => `${selectId.value}-hint`)
const describedBy = computed(() => (props.error ? errorId.value : props.hint ? hintId.value : undefined))
</script>

<template>
  <div class="ui-select" :class="{ 'is-disabled': disabled, 'has-error': Boolean(error) }">
    <label v-if="label" class="ui-select__label" :for="selectId">
      {{ label }}
      <em v-if="required" aria-hidden="true">*</em>
    </label>

    <span class="ui-select__control">
      <select
        :id="selectId"
        v-model="model"
        class="ui-select__input"
        :disabled="disabled"
        :required="required"
        :aria-invalid="error ? true : undefined"
        :aria-describedby="describedBy"
      >
        <option v-if="placeholder" value="" disabled>{{ placeholder }}</option>
        <option
          v-for="option in options"
          :key="String(option.value)"
          :value="option.value"
          :disabled="option.disabled"
        >
          {{ option.label }}
        </option>
      </select>
      <Icon name="chevronDown" :size="15" class="ui-select__chevron" />
    </span>

    <p v-if="error" :id="errorId" class="ui-select__message is-error" role="alert">{{ error }}</p>
    <p v-else-if="hint" :id="hintId" class="ui-select__message">{{ hint }}</p>
  </div>
</template>

<style scoped>
.ui-select {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.ui-select__label {
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.ui-select__label em {
  margin-left: 3px;
  font-style: normal;
  color: var(--color-danger);
}

.ui-select__control {
  position: relative;
  display: flex;
  align-items: center;
  min-height: 44px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  transition:
    border-color var(--dur),
    box-shadow var(--dur),
    background var(--dur);
}

.ui-select__control:focus-within {
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.has-error .ui-select__control {
  border-color: var(--color-danger);
  background: #fffafa;
}

.is-disabled .ui-select__control {
  background: var(--color-paper-2);
  opacity: 0.65;
}

.ui-select__input {
  width: 100%;
  height: 42px;
  padding: 0 38px 0 12px;
  border: 0;
  background: transparent;
  font-size: var(--text-base);
  color: var(--color-ink);
  appearance: none;
  outline: none;
  cursor: pointer;
}

.ui-select__input:disabled {
  cursor: not-allowed;
}

.ui-select__chevron {
  position: absolute;
  right: 12px;
  color: var(--color-ink-3);
  pointer-events: none;
}

.ui-select__message {
  margin: 0;
  font-size: var(--text-xs);
  line-height: 1.5;
  color: var(--color-ink-3);
}

.ui-select__message.is-error {
  color: var(--color-danger);
}

@media (prefers-reduced-motion: reduce) {
  .ui-select__control {
    transition: none;
  }
}
</style>
