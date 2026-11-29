<script setup lang="ts">
import { useId } from 'vue'

interface RadioOption {
  value: string | number
  label: string
  description?: string
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    name: string
    legend?: string
    options: RadioOption[]
    direction?: 'row' | 'column'
    disabled?: boolean
  }>(),
  { direction: 'column', disabled: false },
)

const model = defineModel<string | number>({ default: '' })
const uid = useId()
const idFor = (index: number) => `${uid}-${index}`
</script>

<template>
  <fieldset class="ui-radio" :disabled="disabled">
    <legend v-if="legend" class="ui-radio__legend">{{ legend }}</legend>
    <div class="ui-radio__options" :class="`is-${direction}`">
      <label
        v-for="(option, index) in options"
        :key="String(option.value)"
        class="ui-radio__option"
        :class="{ 'is-disabled': option.disabled || disabled, 'is-checked': model === option.value }"
        :for="idFor(index)"
      >
        <input
          :id="idFor(index)"
          v-model="model"
          class="ui-radio__input"
          type="radio"
          :name="name"
          :value="option.value"
          :disabled="option.disabled || disabled"
        />
        <span class="ui-radio__dot" aria-hidden="true"><span /></span>
        <span class="ui-radio__copy">
          <span class="ui-radio__label">{{ option.label }}</span>
          <span v-if="option.description" class="ui-radio__desc">{{ option.description }}</span>
        </span>
      </label>
    </div>
  </fieldset>
</template>

<style scoped>
.ui-radio {
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

.ui-radio__legend {
  padding: 0;
  margin-bottom: 8px;
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.ui-radio__options {
  display: flex;
  gap: var(--space-2);
}

.ui-radio__options.is-column {
  flex-direction: column;
}

.ui-radio__options.is-row {
  flex-wrap: wrap;
}

.ui-radio__option {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.6);
  cursor: pointer;
  transition:
    border-color var(--dur),
    background var(--dur);
}

.ui-radio__option:hover {
  border-color: rgba(19, 26, 21, 0.24);
  background: #fff;
}

.ui-radio__option.is-checked {
  border-color: var(--color-lime-deep);
  background: var(--color-lime-wash);
}

.ui-radio__option.is-disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.ui-radio__input {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.ui-radio__dot {
  display: grid;
  place-items: center;
  flex: none;
  width: 18px;
  height: 18px;
  margin-top: 1px;
  border: 1.5px solid #b8c5bc;
  border-radius: 50%;
  background: #fff;
  transition:
    border-color var(--dur),
    box-shadow var(--dur);
}

.ui-radio__dot span {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: transparent;
  transition: background var(--dur);
}

.ui-radio__option.is-checked .ui-radio__dot {
  border-color: var(--color-lime-deep);
}

.ui-radio__option.is-checked .ui-radio__dot span {
  background: var(--color-lime-deep);
}

.ui-radio__input:focus-visible + .ui-radio__dot {
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.3);
}

.ui-radio__copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.ui-radio__label {
  font-size: var(--text-base);
  font-weight: 550;
  line-height: 1.4;
}

.ui-radio__desc {
  font-size: var(--text-xs);
  line-height: 1.5;
  color: var(--color-ink-3);
}

@media (prefers-reduced-motion: reduce) {
  .ui-radio__option,
  .ui-radio__dot,
  .ui-radio__dot span {
    transition: none;
  }
}
</style>
