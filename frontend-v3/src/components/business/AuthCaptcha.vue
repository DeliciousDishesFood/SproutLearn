<script setup lang="ts">
// 图形验证码：一次性 SVG，点击图片刷新；校验失败由父组件调用 refresh() 重新获取。
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import { authApi } from '@/api/auth'
import { sanitizeCaptchaSvg } from '@/utils/sanitizeSvg'
import { toUserMessage } from '@/api/client'

const props = withDefaults(
  defineProps<{
    /** 用户输入的验证码文本。 */
    modelValue: string
    /** 自动在挂载时获取一次。 */
    autoLoad?: boolean
  }>(),
  { autoLoad: true },
)

const emit = defineEmits<{
  (event: 'update:modelValue', value: string): void
  (event: 'update:captchaId', value: string): void
}>()

const svg = ref('')
const loading = ref(false)
const errorText = ref('')
let disposed = false

async function refresh(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const result = await authApi.captcha()
    if (disposed) return
    svg.value = sanitizeCaptchaSvg(result.svg)
    emit('update:captchaId', result.captcha_id)
    emit('update:modelValue', '')
  } catch (error) {
    if (disposed) return
    svg.value = ''
    emit('update:captchaId', '')
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

function onInput(event: Event): void {
  const value = (event.target as HTMLInputElement).value
    .replace(/[^A-Za-z0-9]/g, '')
    .toUpperCase()
    .slice(0, 4)
  emit('update:modelValue', value)
}

onMounted(() => {
  if (props.autoLoad) void refresh()
})

onBeforeUnmount(() => {
  disposed = true
})

defineExpose({ refresh })
</script>

<template>
  <span class="captcha">
    <input
      :value="modelValue"
      type="text"
      inputmode="text"
      maxlength="4"
      autocomplete="off"
      autocapitalize="characters"
      spellcheck="false"
      aria-label="图形验证码"
      placeholder="4 位验证码"
      @input="onInput"
    />
    <button
      class="captcha__img"
      type="button"
      :aria-label="svg ? '点击刷新验证码' : '重新获取验证码'"
      :title="svg ? '点击刷新验证码' : '重新获取验证码'"
      @click="refresh"
    >
      <span v-if="loading" class="captcha__hint">加载中…</span>
      <span v-else-if="svg" class="captcha__svg" v-html="svg" />
      <span v-else class="captcha__hint">
        <RefreshCw :size="13" aria-hidden="true" />
        点击获取
      </span>
    </button>
  </span>
  <span v-if="errorText" class="captcha__error" role="alert">{{ errorText }}</span>
</template>

<style scoped>
.captcha {
  display: flex;
  align-items: center;
  gap: 8px;
}

.captcha input {
  flex: 1 1 auto;
  min-width: 0;
}

.captcha__img {
  flex: 0 0 120px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 120px;
  height: 42px;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-alt);
  cursor: pointer;
  overflow: hidden;
}

.captcha__img:focus-visible {
  outline: none;
  box-shadow: var(--focus-halo);
}

.captcha__svg {
  display: block;
  width: 120px;
  height: 40px;
}

.captcha__svg :deep(svg) {
  display: block;
  width: 120px;
  height: 40px;
}

.captcha__hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--muted);
  font-size: 12px;
  white-space: nowrap;
}

.captcha__error {
  display: block;
  margin-top: 6px;
  color: var(--danger-text, #b42318);
  font-size: 12px;
}
</style>
