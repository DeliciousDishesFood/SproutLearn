<script setup lang="ts">
// 按钮组式单选：radiogroup 语义 + roving tabindex，方向键切换并选中（符合 ARIA APG）。
// 选中态用主色描边 + 浅底；禁用/错误态齐全，移动端保持 44px 触摸目标。
import { computed, ref } from 'vue'

type RadioValue = string | number

interface RadioOption {
  label: string
  value: RadioValue
  disabled?: boolean
}

const props = withDefaults(
  defineProps<{
    options: RadioOption[]
    disabled?: boolean
    invalid?: boolean
    size?: 'sm' | 'md'
    ariaLabel?: string
  }>(),
  { disabled: false, invalid: false, size: 'md', ariaLabel: '' },
)

const model = defineModel<RadioValue>({ default: '' })
const items = ref<HTMLButtonElement[]>([])

function same(a: RadioValue, b: RadioValue): boolean {
  if (a === b) return true
  if (a === null || b === null || a === undefined || b === undefined) return false
  return String(a) === String(b)
}

const selectedIndex = computed(() => props.options.findIndex((item) => same(item.value, model.value)))

function tabIndex(index: number): number {
  const selected = selectedIndex.value
  if (selected >= 0) return index === selected ? 0 : -1
  const first = props.options.findIndex((item) => !item.disabled)
  return index === first ? 0 : -1
}

function choose(index: number): void {
  const option = props.options[index]
  if (!option || option.disabled || props.disabled) return
  model.value = option.value
}

function step(from: number, direction: number): void {
  const total = props.options.length
  let next = from
  for (let i = 0; i < total; i += 1) {
    next = (next + direction + total) % total
    if (!props.options[next]?.disabled) {
      choose(next)
      items.value[next]?.focus()
      return
    }
  }
}

function jump(from: number, direction: number): void {
  const total = props.options.length
  for (let i = 0; i < total; i += 1) {
    const index = (from + direction * i + total * 2) % total
    if (!props.options[index]?.disabled) {
      choose(index)
      items.value[index]?.focus()
      return
    }
  }
}

function onKeydown(event: KeyboardEvent, index: number): void {
  if (props.disabled) return
  const { key } = event
  if (key === 'ArrowRight' || key === 'ArrowDown') {
    event.preventDefault()
    step(index, 1)
  } else if (key === 'ArrowLeft' || key === 'ArrowUp') {
    event.preventDefault()
    step(index, -1)
  } else if (key === 'Home') {
    event.preventDefault()
    jump(0, 1)
  } else if (key === 'End') {
    event.preventDefault()
    jump(props.options.length - 1, -1)
  }
}
</script>

<template>
  <div
    class="radios"
    :class="[`radios--${size}`, { 'is-disabled': disabled, 'is-invalid': invalid }]"
    role="radiogroup"
    :aria-label="ariaLabel || undefined"
    :aria-invalid="invalid ? 'true' : undefined"
  >
    <button
      v-for="(option, index) in options"
      :key="String(option.value) + index"
      ref="items"
      class="radios__item"
      :class="{ 'is-selected': same(option.value, model) }"
      type="button"
      role="radio"
      :aria-checked="same(option.value, model)"
      :tabindex="tabIndex(index)"
      :disabled="disabled || option.disabled"
      @click="choose(index)"
      @keydown="onKeydown($event, index)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<style scoped>
.radios {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 6px;
}

.radios__item {
  min-height: 32px;
  padding: 0 12px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface);
  color: var(--muted);
  font: inherit;
  font-size: 12.5px;
  cursor: pointer;
  transition: background 140ms ease, border-color 140ms ease, color 140ms ease;
}

.radios__item:hover:not(:disabled) {
  border-color: var(--line-strong);
  color: var(--text);
}

.radios__item:focus-visible {
  outline: var(--focus-ring);
  outline-offset: 1px;
}

.radios__item.is-selected {
  border-color: var(--lime);
  background: var(--lime-wash);
  color: var(--lime-text);
  font-weight: 600;
}

.radios__item:disabled {
  border-color: var(--line);
  background: var(--surface-sunken);
  color: var(--tertiary);
  cursor: not-allowed;
}

.radios--sm .radios__item {
  min-height: 30px;
  padding: 0 9px;
  font-size: 12px;
}

.radios.is-invalid .radios__item:not(.is-selected) {
  border-color: var(--danger);
}

@media (max-width: 640px) {
  .radios__item,
  .radios--sm .radios__item {
    min-height: 44px;
    padding: 0 14px;
  }
}
</style>
