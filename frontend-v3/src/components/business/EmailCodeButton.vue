<script setup lang="ts">
// 邮箱验证码按钮：前置校验邮箱/图形验证码 → 调 /auth/email-code → 冷却倒计时。
// 42902 冷却、42903 配额、50302 邮件不可用统一交给父组件展示。
import { computed, onBeforeUnmount, ref } from 'vue'
import { authApi } from '@/api/auth'
import { isApiError, toUserMessage } from '@/api/client'
import { ERROR_CODE } from '@/utils/constants'
import type { EmailPurpose } from '@/api/contract'

const props = withDefaults(
  defineProps<{
    email: string
    purpose: EmailPurpose
    captchaId: string
    captchaCode: string
    disabled?: boolean
    /** 初始冷却秒数，实际以服务端返回的 cooldown_seconds 为准。 */
    defaultCooldown?: number
  }>(),
  { disabled: false, defaultCooldown: 60 },
)

const emit = defineEmits<{
  (event: 'sent', payload: { expires_in: number; cooldown_seconds: number }): void
  (event: 'error', message: string): void
}>()

const sending = ref(false)
const remain = ref(0)
let timer: number | null = null

const label = computed(() => {
  if (sending.value) return '发送中…'
  return remain.value > 0 ? `${remain.value}s 后重发` : '获取验证码'
})

const blocked = computed(() => props.disabled || sending.value || remain.value > 0)

function stopTimer(): void {
  if (timer !== null) {
    window.clearInterval(timer)
    timer = null
  }
}

function startCooldown(seconds: number): void {
  stopTimer()
  remain.value = Math.max(1, Math.floor(seconds))
  timer = window.setInterval(() => {
    remain.value -= 1
    if (remain.value <= 0) stopTimer()
  }, 1000)
}

async function request(): Promise<void> {
  if (blocked.value) return
  const email = props.email.trim()
  if (!email) {
    emit('error', '请先填写邮箱')
    return
  }
  if (!props.captchaId || !props.captchaCode.trim()) {
    emit('error', '请先填写图形验证码')
    return
  }
  sending.value = true
  try {
    const result = await authApi.sendEmailCode({
      email,
      purpose: props.purpose,
      captcha_id: props.captchaId,
      captcha_code: props.captchaCode.trim().toUpperCase(),
    })
    startCooldown(result.cooldown_seconds || props.defaultCooldown)
    emit('sent', result)
  } catch (error) {
    // 冷却命中时按默认 60 秒锁住按钮，避免用户连续点击。
    if (isApiError(error) && error.code === ERROR_CODE.EMAIL_CODE_COOLDOWN) {
      startCooldown(props.defaultCooldown)
    }
    emit('error', toUserMessage(error))
  } finally {
    sending.value = false
  }
}

onBeforeUnmount(stopTimer)
</script>

<template>
  <button
    class="btn btn--sm code-btn"
    type="button"
    :disabled="blocked"
    :aria-busy="sending || undefined"
    @click="request"
  >
    {{ label }}
  </button>
</template>

<style scoped>
.code-btn {
  flex: 0 0 auto;
  min-width: 108px;
  white-space: nowrap;
}
</style>
