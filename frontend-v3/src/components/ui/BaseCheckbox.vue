<script setup lang="ts">
// 自制勾选框：原生 input 透明覆盖（保留键盘/读屏语义），视觉由 .checkbox__box 承担。
// 根节点保持 span，兼容老页面把它放进 <label> 的用法；有默认插槽时用内部 label 关联。
// indeterminate 只能通过 DOM 属性设置，故用 ref 同步。
import { computed, onMounted, ref, watch } from 'vue'
import { Check, Minus } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    disabled?: boolean
    indeterminate?: boolean
    invalid?: boolean
    ariaLabel?: string
    id?: string
  }>(),
  { disabled: false, indeterminate: false, invalid: false, ariaLabel: '', id: undefined },
)

const model = defineModel<boolean>({ default: false })
const input = ref<HTMLInputElement | null>(null)
const inputId = computed(() => props.id ?? `checkbox-${Math.random().toString(36).slice(2, 8)}`)

function syncIndeterminate(): void {
  if (input.value) input.value.indeterminate = props.indeterminate
}

function onChange(event: Event): void {
  model.value = (event.target as HTMLInputElement).checked
}

onMounted(syncIndeterminate)
watch(() => props.indeterminate, syncIndeterminate)
</script>

<template>
  <span
    class="checkbox"
    :class="{ 'is-checked': model || indeterminate, 'is-disabled': disabled, 'is-invalid': invalid }"
  >
    <input
      :id="inputId"
      ref="input"
      class="checkbox__native"
      type="checkbox"
      :checked="model"
      :disabled="disabled"
      :aria-label="ariaLabel || undefined"
      :aria-invalid="invalid ? 'true' : undefined"
      @change="onChange"
    />
    <span class="checkbox__box" aria-hidden="true">
      <Minus v-if="indeterminate" :size="13" :stroke-width="3" />
      <Check v-else-if="model" :size="13" :stroke-width="3" />
    </span>
    <label v-if="$slots.default" class="checkbox__label" :for="inputId"><slot /></label>
  </span>
</template>

<style scoped>
.checkbox {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  color: var(--text);
  font-size: 13px;
  line-height: 1.4;
  cursor: pointer;
}

.checkbox__native {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  margin: 0;
  opacity: 0;
  cursor: inherit;
}

.checkbox__box {
  display: grid;
  flex: 0 0 auto;
  place-items: center;
  width: 20px;
  height: 20px;
  border: 1.5px solid var(--line-strong);
  border-radius: 6px;
  background: var(--surface);
  color: transparent;
  transition: background 140ms ease, border-color 140ms ease, color 140ms ease;
}

.checkbox:hover .checkbox__box {
  border-color: var(--lime);
}

.checkbox.is-checked .checkbox__box {
  border-color: var(--lime);
  background: var(--lime);
  color: var(--lime-ink);
}

.checkbox__native:focus-visible + .checkbox__box {
  outline: var(--focus-ring);
  outline-offset: 2px;
}

.checkbox__label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  cursor: inherit;
}

.checkbox.is-invalid .checkbox__box {
  border-color: var(--danger);
}

.checkbox.is-disabled {
  color: var(--text-3);
  cursor: not-allowed;
}

.checkbox.is-disabled .checkbox__box {
  border-color: var(--line);
  background: var(--surface-sunken);
  color: var(--tertiary);
}

@media (max-width: 640px) {
  .checkbox {
    min-height: 44px;
  }
}
</style>
