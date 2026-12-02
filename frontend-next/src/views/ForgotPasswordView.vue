<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AuthPanel from '@/components/AuthPanel.vue'
import CaptchaField from '@/components/CaptchaField.vue'
import EmailCodeField from '@/components/EmailCodeField.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppCheckbox from '@/components/ui/AppCheckbox.vue'
import { authApi } from '@/api'
import type { CaptchaResult } from '@/api/types'
import { toast } from '@/composables/useToast'

const router = useRouter()

const step = ref<1 | 2 | 3 | 4>(1)
const email = ref('')
const captchaCode = ref('')
const captcha = ref<CaptchaResult | null>(null)
const captchaLoading = ref(false)
const emailCode = ref('')
const password = ref('')
const confirm = ref('')
const showPassword = ref(false)
const sendingCode = ref(false)
const submitting = ref(false)
const cooldown = ref(0)
const errorText = ref('')

let cooldownTimer: number | null = null

const emailValid = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.value.trim()))
const canSend = computed(
  () =>
    Boolean(emailValid.value && captcha.value && captchaCode.value.trim()) &&
    !sendingCode.value &&
    cooldown.value <= 0,
)
const canResend = computed(() => Boolean(captcha.value && captchaCode.value.trim()))
const title = computed(() => {
  if (step.value === 4) return '密码已重置。'
  if (step.value === 3) return '设置新密码。'
  if (step.value === 2) return '输入邮箱验证码。'
  return '找回密码。'
})
const subtitle = computed(() => {
  if (step.value === 4) return '所有旧登录状态已失效，请用新密码重新登录。'
  if (step.value === 3) return '8–32 位，必须同时包含字母与数字。'
  if (step.value === 2) return '验证码 10 分钟内有效；如未收到，可更换图形码后重新发送。'
  return '先验证登录邮箱，再设置新密码。邮箱未注册时也会返回一致提示。'
})

function friendlyError(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40002) return '图形验证码不正确，请重新输入'
  if (code === 40003) return '邮箱验证码不正确或已过期'
  if (code === 42901) return '操作太频繁，请稍后再试'
  if (code === 42902) return '验证码发送太频繁，请稍后再试'
  if (code === 42903) return '今天的验证码发送次数已达上限'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return (cause as Error)?.message || fallback
}

async function loadCaptcha(): Promise<void> {
  captchaLoading.value = true
  // 旧图形码可能已被上一次请求消费，先清空避免用户继续提交。
  captcha.value = null
  try {
    captcha.value = await authApi.captcha()
    captchaCode.value = ''
  } catch {
    captcha.value = null
  } finally {
    captchaLoading.value = false
  }
}

function startCooldown(seconds: number): void {
  cooldown.value = Math.max(1, seconds)
  if (cooldownTimer !== null) window.clearInterval(cooldownTimer)
  cooldownTimer = window.setInterval(() => {
    cooldown.value -= 1
    if (cooldown.value <= 0 && cooldownTimer !== null) {
      window.clearInterval(cooldownTimer)
      cooldownTimer = null
    }
  }, 1000)
}

async function sendCode(): Promise<void> {
  if (!canSend.value || !captcha.value) return
  errorText.value = ''
  sendingCode.value = true
  try {
    const result = await authApi.sendEmailCode({
      email: email.value.trim().toLowerCase(),
      purpose: 'reset_password',
      captcha_id: captcha.value.captcha_id,
      captcha_code: captchaCode.value.trim().toUpperCase(),
    })
    // 防枚举：不区分邮箱是否存在，统一中性提示。
    toast.success('如果该邮箱已注册，验证码已发送')
    startCooldown(result.cooldown_seconds ?? 60)
    step.value = 2
  } catch (cause) {
    errorText.value = friendlyError(cause, '验证码发送失败，请稍后重试')
  } finally {
    // 后端已消费图形码；无论成功失败都换一张再继续。
    await loadCaptcha()
    sendingCode.value = false
  }
}

function goPassword(): void {
  errorText.value = ''
  if (!/^\d{6}$/.test(emailCode.value.trim())) {
    errorText.value = '请输入 6 位邮箱验证码'
    return
  }
  step.value = 3
}

function backToEmail(): void {
  errorText.value = ''
  step.value = 1
}

function backToCode(): void {
  errorText.value = ''
  step.value = 2
}

async function submit(): Promise<void> {
  if (submitting.value) return
  errorText.value = ''
  if (password.value.length < 8 || password.value.length > 32) {
    errorText.value = '密码长度应为 8–32 个字符'
    return
  }
  if (!/[A-Za-z]/.test(password.value) || !/\d/.test(password.value)) {
    errorText.value = '密码需要同时包含字母和数字'
    return
  }
  if (confirm.value !== password.value) {
    errorText.value = '两次输入的密码不一致'
    return
  }
  if (!captcha.value || !captchaCode.value.trim()) {
    errorText.value = '图形验证码已失效，请返回上一步刷新'
    await loadCaptcha()
    step.value = 2
    return
  }

  submitting.value = true
  try {
    await authApi.resetPassword({
      email: email.value.trim().toLowerCase(),
      new_password: password.value,
      captcha_id: captcha.value.captcha_id,
      captcha_code: captchaCode.value.trim().toUpperCase(),
      email_code: emailCode.value.trim(),
    })
    // 重置成功后旧 token 全部失效；不自动登录，回登录页。
    step.value = 4
  } catch (cause) {
    const code = (cause as { code?: number })?.code
    errorText.value = friendlyError(cause, '密码重置失败，请重试')
    if (code === 40002 || code === 40003) {
      captchaCode.value = ''
      await loadCaptcha()
      if (code === 40002) step.value = 2
      if (code === 40003) {
        emailCode.value = ''
        step.value = 1
      }
    }
  } finally {
    submitting.value = false
  }
}

function goLogin(): void {
  void router.replace('/login')
}

onMounted(() => {
  void loadCaptcha()
})

onBeforeUnmount(() => {
  if (cooldownTimer !== null) window.clearInterval(cooldownTimer)
})
</script>

<template>
  <AuthPanel
    eyebrow="ACCOUNT SECURITY · 找回密码"
    :title="title"
    :subtitle="subtitle"
  >
    <template #aside>
      <RouterLink to="/login" class="auth-link">
        <Icon name="arrowLeft" :size="13" />
        返回登录
      </RouterLink>
    </template>

    <ol class="fp-steps" aria-label="找回密码步骤">
      <li :class="{ 'is-active': step === 1, 'is-done': step > 1 }">
        <span>1</span>
        <b>验证邮箱</b>
      </li>
      <li :class="{ 'is-active': step === 2, 'is-done': step > 2 }">
        <span>2</span>
        <b>邮箱验证码</b>
      </li>
      <li :class="{ 'is-active': step === 3, 'is-done': step > 3 }">
        <span>3</span>
        <b>新密码</b>
      </li>
    </ol>

    <form v-if="step === 1" class="auth-form" novalidate @submit.prevent="sendCode">
      <AppInput
        v-model="email"
        label="登录邮箱"
        type="email"
        autocomplete="email"
        placeholder="name@example.com"
        :maxlength="120"
        required
      >
        <template #prefix><Icon name="mail" :size="15" /></template>
      </AppInput>

      <CaptchaField
        v-model="captchaCode"
        :captcha="captcha"
        :loading="captchaLoading"
        @refresh="loadCaptcha"
      />

      <p v-if="errorText" class="auth-error" role="alert">
        <Icon name="info" :size="14" />
        {{ errorText }}
      </p>

      <button type="submit" class="btn btn--primary auth-submit" :disabled="!canSend">
        <span v-if="sendingCode" class="auth-spinner" aria-hidden="true" />
        <span>{{ sendingCode ? '正在发送…' : '发送验证码' }}</span>
        <Icon v-if="!sendingCode" name="arrowRight" :size="15" />
      </button>
    </form>

    <form v-else-if="step === 2" class="auth-form" novalidate @submit.prevent="goPassword">
      <div class="auth-form__notice">
        <Icon name="info" :size="14" />
        <span>如果该邮箱已注册，验证码已发送至 {{ email.trim() }}。未收到可更换图形码后重发。</span>
      </div>

      <CaptchaField
        v-model="captchaCode"
        :captcha="captcha"
        :loading="captchaLoading"
        @refresh="loadCaptcha"
      />

      <EmailCodeField
        v-model="emailCode"
        :cooldown="cooldown"
        :sending="sendingCode"
        :disabled="!canResend"
        @send="sendCode"
      />

      <p v-if="errorText" class="auth-error" role="alert">
        <Icon name="info" :size="14" />
        {{ errorText }}
      </p>

      <div class="fp-actions">
        <button type="button" class="btn btn--ghost btn--sm" @click="backToEmail">上一步</button>
        <button type="submit" class="btn btn--primary auth-submit">
          <span>下一步</span>
          <Icon name="arrowRight" :size="15" />
        </button>
      </div>
    </form>

    <form v-else-if="step === 3" class="auth-form" novalidate @submit.prevent="submit">
      <div class="auth-form__notice">
        <Icon name="info" :size="14" />
        <span>正在为 {{ email.trim() }} 设置新密码；提交成功后旧密码与已登录会话全部失效。</span>
      </div>

      <AppInput
        v-model="password"
        label="新密码"
        :type="showPassword ? 'text' : 'password'"
        autocomplete="new-password"
        placeholder="8–32 位，字母 + 数字"
        :maxlength="32"
        required
      >
        <template #prefix><Icon name="lock" :size="15" /></template>
      </AppInput>

      <AppInput
        v-model="confirm"
        label="确认新密码"
        :type="showPassword ? 'text' : 'password'"
        autocomplete="new-password"
        placeholder="再输入一次新密码"
        :maxlength="32"
        required
      >
        <template #prefix><Icon name="lock" :size="15" /></template>
      </AppInput>

      <AppCheckbox v-model="showPassword" label="显示密码" />

      <p v-if="errorText" class="auth-error" role="alert">
        <Icon name="info" :size="14" />
        {{ errorText }}
      </p>

      <div class="fp-actions">
        <button type="button" class="btn btn--ghost btn--sm" @click="backToCode">上一步</button>
        <button type="submit" class="btn btn--primary auth-submit" :disabled="submitting">
          <span v-if="submitting" class="auth-spinner" aria-hidden="true" />
          <span>{{ submitting ? '正在重置…' : '重置密码' }}</span>
          <Icon v-if="!submitting" name="check" :size="15" />
        </button>
      </div>
    </form>

    <div v-else class="fp-done">
      <span class="fp-done__mark"><Icon name="check" :size="24" :stroke="2.4" /></span>
      <p>密码已经重置，旧密码和此前的登录状态都已失效。</p>
      <button type="button" class="btn btn--primary" @click="goLogin">
        去登录
        <Icon name="arrowRight" :size="14" />
      </button>
    </div>

    <template #foot>
      <p>邮箱只用于登录与找回密码；发送提示不会透露邮箱是否已注册。</p>
      <p>如果收不到验证码，请确认邮箱拼写，或联系老师重置。</p>
    </template>
  </AuthPanel>
</template>

<style scoped>
.auth-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 10px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: var(--text-2xs);
  font-weight: 600;
  color: var(--color-ink-2);
}

.auth-link:hover {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.fp-steps {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0 0 20px;
  padding: 0;
  list-style: none;
}

.fp-steps li {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 6px;
  font-size: 10px;
  color: var(--color-ink-3);
}

.fp-steps li::after {
  content: '';
  height: 1px;
  flex: 1;
  background: var(--color-line-soft);
}

.fp-steps li:last-child::after {
  display: none;
}

.fp-steps span {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  flex: none;
  border-radius: 50%;
  background: rgba(19, 26, 21, 0.05);
  font-size: 9.5px;
  font-weight: 700;
  color: var(--color-ink-3);
}

.fp-steps li.is-active {
  color: var(--color-ink);
}

.fp-steps li.is-active span {
  background: var(--color-ink);
  color: var(--color-lime);
}

.fp-steps li.is-done span {
  background: var(--color-lime);
  color: #1a2500;
}

.fp-steps b {
  font-weight: 600;
  white-space: nowrap;
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.auth-form__notice {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--color-lime-wash);
  color: var(--color-ink-2);
  font-size: var(--text-2xs);
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.auth-form__notice svg {
  flex: none;
  margin-top: 2px;
  color: var(--color-lime-deep);
}

.auth-error {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 0;
  border-radius: 10px;
  padding: 9px 12px;
  background: #fdf0ee;
  color: var(--color-danger);
  font-size: var(--text-xs);
  line-height: 1.55;
}

.auth-submit {
  justify-content: center;
}

.auth-submit:disabled {
  cursor: not-allowed;
  opacity: 0.42;
  transform: none;
  box-shadow: none;
}

.auth-spinner {
  width: 13px;
  height: 13px;
  border: 1.5px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: auth-spin 0.7s linear infinite;
}

@keyframes auth-spin {
  to {
    transform: rotate(360deg);
  }
}

.fp-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.fp-actions .auth-submit {
  flex: 1;
}

.fp-done {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 8px 0 2px;
  text-align: center;
}

.fp-done__mark {
  display: grid;
  place-items: center;
  width: 58px;
  height: 58px;
  border-radius: 50%;
  background: var(--color-success-wash);
  color: var(--color-success);
}

.fp-done p {
  max-width: 320px;
  margin: 0;
  font-size: var(--text-sm);
  line-height: 1.7;
  color: var(--color-ink-2);
}

@media (max-width: 480px) {
  .fp-steps b {
    display: none;
  }

  .fp-steps li {
    justify-content: center;
  }

  .fp-steps li::after {
    display: none;
  }
}
</style>
