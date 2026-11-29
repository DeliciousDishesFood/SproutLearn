<script setup lang="ts">
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    id?: string
    label?: string
    type?: 'text' | 'email' | 'password' | 'search' | 'tel' | 'url' | 'number'
    placeholder?: string
    hint?: string
    error?: string
    autocomplete?: string
    inputmode?: 'text' | 'numeric' | 'decimal' | 'email' | 'tel' | 'url' | 'search'
    name?: string
    maxlength?: number
    disabled?: boolean
    readonly?: boolean
    required?: boolean
  }>(),
  {
    type: 'text',
    disabled: false,
    readonly: false,
    required: false,
  },
)

const model = defineModel<string>({ default: '' })
const emit = defineEmits<{ focus: [event: FocusEvent]; blur: [event: FocusEvent] }>()

const uid = useId()
const inputId = computed(() => props.id ?? uid)
const errorId = computed(() => `${inputId.value}-error`)
const hintId = computed(() => `${inputId.value}-hint`)
const describedBy = computed(() => {
  if (props.error) return errorId.value
  if (props.hint) return hintId.value
  return undefined
})
</script>

<template>
  <div class="ui-field" :class="{ 'is-disabled': disabled, 'has-error': Boolean(error) }">
    <label v-if="label" class="ui-field__label" :for="inputId">
      {{ label }}
      <em v-if="required" aria-hidden="true">*</em>
    </label>

    <span class="ui-field__control">
      <span v-if="$slots.prefix" class="ui-field__affix" aria-hidden="true"><slot name="prefix" /></span>
      <input
        :id="inputId"
        v-model="model"
        class="ui-field__input"
        :type="type"
        :name="name"
        :placeholder="placeholder"
        :autocomplete="autocomplete"
        :inputmode="inputmode"
        :maxlength="maxlength"
        :disabled="disabled"
        :readonly="readonly"
        :required="required"
        :aria-invalid="error ? true : undefined"
        :aria-describedby="describedBy"
        @focus="emit('focus', $event)"
        @blur="emit('blur', $event)"
      />
      <span v-if="$slots.suffix" class="ui-field__affix" aria-hidden="true"><slot name="suffix" /></span>
    </span>

    <p v-if="error" :id="errorId" class="ui-field__message is-error" role="alert">{{ error }}</p>
    <p v-else-if="hint" :id="hintId" class="ui-field__message">{{ hint }}</p>
  </div>
</template>

<style scoped>
.ui-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.ui-field__label {
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.ui-field__label em {
  margin-left: 3px;
  font-style: normal;
  color: var(--color-danger);
}

.ui-field__control {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-height: 44px;
  padding: 0 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  transition:
    border-color var(--dur),
    box-shadow var(--dur),
    background var(--dur);
}

.ui-field__control:focus-within {
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.has-error .ui-field__control {
  border-color: var(--color-danger);
  background: #fffafa;
}

.is-disabled .ui-field__control {
  background: var(--color-paper-2);
  opacity: 0.65;
}

.ui-field__input {
  flex: 1;
  min-width: 0;
  height: 42px;
  padding: 0;
  border: 0;
  background: transparent;
  font-size: var(--text-base);
  color: var(--color-ink);
  outline: none;
}

.ui-field__input::placeholder {
  color: #93a197;
}

.ui-field__input:disabled {
  cursor: not-allowed;
}

.ui-field__affix {
  display: inline-grid;
  place-items: center;
  flex: none;
  color: var(--color-ink-3);
}

.ui-field__message {
  margin: 0;
  font-size: var(--text-xs);
  line-height: 1.5;
  color: var(--color-ink-3);
}

.ui-field__message.is-error {
  color: var(--color-danger);
}

@media (prefers-reduced-motion: reduce) {
  .ui-field__control {
    transition: none;
  }
}
</style>
