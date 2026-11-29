<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, useAttrs, useId, watch } from 'vue'
import Icon from '@/components/Icon.vue'

defineOptions({ inheritAttrs: false })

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
const attrs = useAttrs()
const uid = useId()
const selectId = computed(() => props.id ?? uid)
const labelId = computed(() => `${selectId.value}-label`)
const listId = computed(() => `${selectId.value}-list`)
const errorId = computed(() => `${selectId.value}-error`)
const hintId = computed(() => `${selectId.value}-hint`)
const describedBy = computed(() => (props.error ? errorId.value : props.hint ? hintId.value : undefined))

const root = ref<HTMLElement | null>(null)
const trigger = ref<HTMLButtonElement | null>(null)
const list = ref<HTMLElement | null>(null)
const open = ref(false)
const activeIndex = ref(-1)

const selectedIndex = computed(() =>
  props.options.findIndex((option) => option.value === model.value),
)
const selectedOption = computed(() =>
  selectedIndex.value >= 0 ? props.options[selectedIndex.value] : undefined,
)
const isPlaceholder = computed(() => !selectedOption.value)
const displayLabel = computed(
  () => selectedOption.value?.label ?? props.placeholder ?? '请选择',
)
const activeDescendant = computed(() =>
  open.value && activeIndex.value >= 0 ? optionId(activeIndex.value) : undefined,
)

/** 只把非 class 属性透传给触发按钮，避免 aria-label 落到外层容器。 */
const buttonAttrs = computed(() => {
  const { class: _class, ...rest } = attrs
  return rest
})

function optionId(index: number): string {
  return `${selectId.value}-opt-${index}`
}

function isEnabled(index: number): boolean {
  const option = props.options[index]
  return Boolean(option) && !option.disabled
}

function firstEnabledIndex(): number {
  return props.options.findIndex((option) => !option.disabled)
}

function lastEnabledIndex(): number {
  for (let index = props.options.length - 1; index >= 0; index -= 1) {
    if (!props.options[index]?.disabled) return index
  }
  return -1
}

function ensureActiveVisible(): void {
  void nextTick(() => {
    const node = list.value?.querySelector<HTMLElement>(`[data-index="${activeIndex.value}"]`)
    node?.scrollIntoView({ block: 'nearest' })
  })
}

function openList(): void {
  if (props.disabled || open.value) return
  open.value = true
  const selected = selectedIndex.value
  activeIndex.value =
    selected >= 0 && isEnabled(selected) ? selected : firstEnabledIndex()
  ensureActiveVisible()
}

function closeList(refocus = true): void {
  if (!open.value) return
  open.value = false
  activeIndex.value = -1
  if (refocus) trigger.value?.focus()
}

function toggle(): void {
  if (open.value) closeList()
  else openList()
}

function move(delta: number): void {
  if (!props.options.length) return
  if (!open.value) {
    openList()
    return
  }
  let index = activeIndex.value
  if (index < 0) index = delta > 0 ? -1 : props.options.length
  for (let step = 0; step < props.options.length; step += 1) {
    index = (index + delta + props.options.length) % props.options.length
    if (isEnabled(index)) {
      activeIndex.value = index
      ensureActiveVisible()
      return
    }
  }
}

function jumpTo(index: number): void {
  if (index < 0 || !isEnabled(index)) return
  activeIndex.value = index
  ensureActiveVisible()
}

function hoverOption(index: number): void {
  if (isEnabled(index)) activeIndex.value = index
}

function selectIndex(index: number): void {
  const option = props.options[index]
  if (!option || option.disabled) return
  model.value = option.value
  closeList()
}

function onKeydown(event: KeyboardEvent): void {
  if (props.disabled) return
  switch (event.key) {
    case 'ArrowDown':
      event.preventDefault()
      move(1)
      break
    case 'ArrowUp':
      event.preventDefault()
      move(-1)
      break
    case 'Home':
      if (!open.value) return
      event.preventDefault()
      jumpTo(firstEnabledIndex())
      break
    case 'End':
      if (!open.value) return
      event.preventDefault()
      jumpTo(lastEnabledIndex())
      break
    case 'Enter':
      event.preventDefault()
      if (open.value && activeIndex.value >= 0) selectIndex(activeIndex.value)
      else openList()
      break
    case ' ':
      event.preventDefault()
      if (open.value && activeIndex.value >= 0) selectIndex(activeIndex.value)
      else openList()
      break
    case 'Escape':
      if (!open.value) return
      event.preventDefault()
      closeList()
      break
    case 'Tab':
      if (open.value) closeList(false)
      break
  }
}

function onDocumentPointerDown(event: PointerEvent): void {
  const target = event.target
  if (!(target instanceof Node)) return
  if (root.value?.contains(target)) return
  closeList(false)
}

watch(open, (value) => {
  if (value) document.addEventListener('pointerdown', onDocumentPointerDown, true)
  else document.removeEventListener('pointerdown', onDocumentPointerDown, true)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown, true)
})
</script>

<template>
  <div
    ref="root"
    class="ui-select"
    :class="[$attrs.class, { 'is-disabled': disabled, 'has-error': Boolean(error), 'is-open': open }]"
  >
    <label v-if="label" :id="labelId" class="ui-select__label" :for="selectId">
      {{ label }}
      <em v-if="required" aria-hidden="true">*</em>
    </label>

    <span class="ui-select__control">
      <button
        :id="selectId"
        ref="trigger"
        v-bind="buttonAttrs"
        type="button"
        class="ui-select__button"
        role="combobox"
        aria-haspopup="listbox"
        :aria-expanded="open"
        :aria-controls="listId"
        :aria-activedescendant="activeDescendant"
        :aria-required="required ? true : undefined"
        :aria-invalid="error ? true : undefined"
        :aria-describedby="describedBy"
        :disabled="disabled"
        @click="toggle"
        @keydown="onKeydown"
      >
        <span class="ui-select__value" :class="{ 'is-placeholder': isPlaceholder }">
          {{ displayLabel }}
        </span>
        <Icon name="chevronDown" :size="15" class="ui-select__chevron" />
      </button>

      <ul
        v-if="open"
        :id="listId"
        ref="list"
        class="ui-select__list"
        role="listbox"
        :aria-labelledby="label ? labelId : undefined"
      >
        <li v-if="!options.length" class="ui-select__empty">暂无选项</li>
        <li
          v-for="(option, index) in options"
          :id="optionId(index)"
          :key="String(option.value)"
          class="ui-select__option"
          :class="{
            'is-active': activeIndex === index,
            'is-selected': selectedIndex === index,
            'is-disabled': option.disabled,
          }"
          :data-index="index"
          role="option"
          :aria-selected="selectedIndex === index"
          :aria-disabled="option.disabled ? true : undefined"
          @click="selectIndex(index)"
          @pointermove="hoverOption(index)"
        >
          <span>{{ option.label }}</span>
          <Icon v-if="selectedIndex === index" name="check" :size="13" :stroke="2.2" />
        </li>
      </ul>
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

.ui-select__button {
  display: flex;
  align-items: center;
  width: 100%;
  height: 42px;
  padding: 0 38px 0 12px;
  border: 0;
  border-radius: inherit;
  background: transparent;
  font-size: var(--text-base);
  color: var(--color-ink);
  text-align: left;
  outline: none;
  cursor: pointer;
}

.ui-select__button:disabled {
  cursor: not-allowed;
}

.ui-select__value {
  overflow: hidden;
  flex: 1;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ui-select__value.is-placeholder {
  color: #93a197;
}

.ui-select__chevron {
  position: absolute;
  right: 12px;
  color: var(--color-ink-3);
  pointer-events: none;
  transition: transform var(--dur) var(--ease-out);
}

.is-open .ui-select__chevron {
  transform: rotate(180deg);
}

.ui-select__list {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  z-index: 40;
  max-height: 264px;
  margin: 0;
  padding: 5px;
  overflow-y: auto;
  border-radius: var(--radius-md);
  background: #fff;
  box-shadow:
    inset 0 0 0 1px var(--color-line),
    0 18px 38px -18px rgba(13, 23, 18, 0.32);
  list-style: none;
  animation: ui-select-in 140ms var(--ease-out) both;
}

.ui-select__option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 10px;
  border-radius: 8px;
  font-size: var(--text-sm);
  color: var(--color-ink-2);
  cursor: pointer;
}

.ui-select__option.is-active {
  background: var(--color-lime-wash);
  color: var(--color-ink);
}

.ui-select__option.is-selected {
  font-weight: 650;
  color: var(--color-ink);
}

.ui-select__option.is-disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.ui-select__empty {
  padding: 10px;
  font-size: var(--text-sm);
  color: var(--color-ink-3);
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

@keyframes ui-select-in {
  from {
    opacity: 0;
    transform: translateY(-4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ui-select__control,
  .ui-select__chevron {
    transition: none;
  }

  .ui-select__list {
    animation: none;
  }
}
</style>
