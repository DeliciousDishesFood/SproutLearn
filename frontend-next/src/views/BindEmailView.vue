<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AuthPanel from '@/components/AuthPanel.vue'
import CaptchaField from '@/components/CaptchaField.vue'
import EmailCodeField from '@/components/EmailCodeField.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppCheckbox from '@/components/ui/AppCheckbox.vue'
import { authApi } from '@/api'
import type { AuthUser, CaptchaResult } from '@/api/types'
import { session } from '@/lib/session'
import { toast } from '@/composables/useToast'

const route = useRoute()
const router = useRouter()

const booting = ref(true)
const me = ref<AuthUser | null>(null)
const loadError = ref('')
const form = reactive({ email: '', password: '' })
const captchaCode = ref('')
const emailCode = ref('')
const captcha = ref<CaptchaResult | null>(null)
const captchaLoading = ref(false)
const showPassword = ref(false)
const sendingCode = ref(false)
const sending = ref(false)
const cooldown = ref(0)
const errorText = ref('')

let timer: number | null = null

const alreadyBound = computed(() => Boolean(me.value?.email_verified))
/** 教师设置/学生资料点「换绑」进入；已绑定时不再走「邮箱已绑定」死胡同。 */
const rebindRoute = computed(
  () => route.query.mode === 'rebind' || route.name === 'rebind-email',
)
const isRebind = computed(() => rebindRoute.value && alreadyBound.value)
const canSubmit = computed(
  () =>
    Boolean(
      form.email.trim() &&
        form.password &&
        captchaCode.value.trim() &&
        emailCode.value.trim() &&
        captcha.value,
    ),
)
const canSendCode = computed(
  () => Boolean(form.email.trim() && captchaCode.value.trim() && captcha.value) && cooldown.value <= 0,
)

function safeRedirect(raw: unknown): string | null {
  if (typeof raw !== 'string' || !raw) return null
  if (!raw.startsWith('/') || raw.startsWith('//')) return null
  if (raw.startsWith('/login')) return null
  return raw
}

function homeAfterBind(): string {
  const target = safeRedirect(route.query.redirect)
  if (target) return target
  if (me.value?.role === 'student' && me.value.classes_count === 0) return '/student/no-class'
  return me.value?.role === 'teacher' ? '/teacher' : '/student'
}

function friendlyError(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40002) return '图形验证码不正确，请重新输入'
  if (code === 40003) return '邮箱验证码不正确或已过期'
  if (code === 40103) return '当前密码不正确'
  if (code === 40914) return (cause as Error)?.message || '这个邮箱已经被其他账号使用'
  if (code === 42901) return '操作太频繁，请稍后再试'
  if (code === 42902) return '验证码发送太频繁，请稍后再试'
  if (code === 42903) return '今天的验证码发送次数已达上限'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return (cause as Error)?.message || fallback
}

async function loadMe(): Promise<void> {
  booting.value = true
  loadError.value = ''
  try {
    me.value = await authApi.me()
    session.setUser(me.value)
  } catch (cause) {
    loadError.value = friendlyError(cause, '账号信息加载失败')
  } finally {
    booting.value = false
  }
}

async function loadCaptcha(): Promise<void> {
  captchaLoading.value = true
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
  if (timer !== null) window.clearInterval(timer)
  timer = window.setInterval(() => {
    cooldown.value -= 1
    if (cooldown.value <= 0 && timer !== null) {
      window.clearInterval(timer)
      timer = null
    }
  }, 1000)
}

async function sendCode(): Promise<void> {
  if (!canSendCode.value || sendingCode.value || !captcha.value) return
  errorText.value = ''
  sendingCode.value = true
  try {
    const result = await authApi.sendEmailCode({
      email: form.email.trim().toLowerCase(),
      purpose: isRebind.value ? 'rebind_email' : 'bind_legacy',
      captcha_id: captcha.value.captcha_id,
      captcha_code: captchaCode.value.trim().toUpperCase(),
    })
    toast.success('验证码已发送，请查收邮箱')
    startCooldown(result.cooldown_seconds ?? 60)
    // 图形验证码已被消费，必须换一张再提交。
    await loadCaptcha()
  } catch (cause) {
    errorText.value = friendlyError(cause, '验证码发送失败，请稍后重试')
    if ((cause as { code?: number })?.code === 40002) await loadCaptcha()
  } finally {
    sendingCode.value = false
  }
}

async function submit(): Promise<void> {
  if (sending.value) return
  errorText.value = ''
  if (!form.email.trim() || !form.password) {
    errorText.value = '请填写邮箱和当前密码'
    return
  }
  if (!captcha.value || !captchaCode.value.trim()) {
    errorText.value = '请填写图形验证码'
    return
  }
  if (!emailCode.value.trim()) {
    errorText.value = '请填写邮箱验证码'
    return
  }
  sending.value = true
  try {
    const email = form.email.trim().toLowerCase()
    if (isRebind.value) {
      const result = await authApi.rebindEmail({
        new_email: email,
        password: form.password,
        captcha_id: captcha.value.captcha_id,
        captcha_code: captchaCode.value.trim().toUpperCase(),
        email_code: emailCode.value.trim(),
      })
      session.adoptAuth(result)
      session.setUser(result.user)
      toast.success('邮箱已换绑')
      await router.replace(homeAfterBind())
    } else {
      await authApi.bindEmail({
        email,
        password: form.password,
        captcha_id: captcha.value.captcha_id,
        captcha_code: captchaCode.value.trim().toUpperCase(),
        email_code: emailCode.value.trim(),
      })
      me.value = await authApi.me()
      session.setUser(me.value)
      toast.success('邮箱已绑定')
      await router.replace(homeAfterBind())
    }
  } catch (cause) {
    const error = cause as { code?: number; status?: number }
    if (isRebind.value && (error.status === 409 || error.code === 40914)) {
      errorText.value = '这个邮箱已被其他账号使用'
    } else {
      errorText.value = friendlyError(cause, isRebind.value ? '换绑没有完成，请重试' : '绑定没有完成，请重试')
    }
    captchaCode.value = ''
    // 图形验证码已被本次提交消费，失败后必须换一张。
    await loadCaptcha()
  } finally {
    sending.value = false
  }
}

function backHome(): void {
  void router.replace(me.value?.role === 'teacher' ? '/teacher' : '/student')
}

function logout(): void {
  session.logout()
  void router.replace('/login')
}

onMounted(async () => {
  await loadMe()
  if (!alreadyBound.value || rebindRoute.value) await loadCaptcha()
})

onBeforeUnmount(() => {
  if (timer !== null) window.clearInterval(timer)
})
</script>

<template>
  <AuthPanel
    eyebrow="ACCOUNT SECURITY · 绑定邮箱"
    :title="
      isRebind
        ? '换绑邮箱。'
        : alreadyBound
          ? '邮箱已绑定。'
          : '绑定邮箱，找回账号靠它。'
    "
    :subtitle="
      isRebind
        ? '需要验证当前密码与新邮箱，提交后旧邮箱立即失效。'
        : alreadyBound
          ? '这个账号已经完成邮箱验证，可以继续使用全部功能。'
          : '绑定后可用邮箱找回密码，也能接收作业与批改提醒。'
    "
  >
    <template #aside>
      <button type="button" class="auth-link" @click="logout">
        <Icon name="logout" :size="13" />
        换个账号
      </button>
    </template>

    <div v-if="booting" class="auth-skeleton" aria-label="账号信息加载中">
      <span class="sk-line" style="width: 46%" />
      <span class="sk-line" style="width: 100%; height: 44px" />
      <span class="sk-line" style="width: 100%; height: 44px" />
    </div>

    <div v-else-if="loadError" class="auth-state" role="alert">
      <Icon name="alert" :size="18" />
      <p>{{ loadError }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="loadMe">
        <Icon name="refresh" :size="13" />
        重试
      </button>
    </div>

    <div v-else-if="alreadyBound && !isRebind" class="auth-done">
      <span class="auth-done__mark"><Icon name="check" :size="24" :stroke="2.4" /></span>
      <dl class="auth-done__facts">
        <div>
          <dt>账号</dt>
          <dd>{{ me?.name }}</dd>
        </div>
        <div>
          <dt>邮箱</dt>
          <dd>{{ me?.email || '已绑定' }}</dd>
        </div>
      </dl>
      <p class="auth-done__note">如需换绑邮箱，请在账号设置中完成；换绑同样需要邮箱验证码。</p>
      <button type="button" class="btn btn--primary" @click="backHome">
        回到工作台
        <Icon name="arrowRight" :size="14" />
      </button>
    </div>

    <form v-else class="auth-form" novalidate @submit.prevent="submit">
      <div class="auth-form__notice">
        <Icon name="info" :size="14" />
        <span v-if="isRebind">换绑后旧邮箱立即失效，请确认新邮箱可以正常收信；提交时会再验证当前密码。</span>
        <span v-else>当前账号还没有完成邮箱验证。绑定后才能继续使用学习功能。</span>
      </div>

      <AppInput
        v-model="form.email"
        :label="isRebind ? '新邮箱' : '要绑定的邮箱'"
        type="email"
        autocomplete="email"
        placeholder="name@example.com"
        :maxlength="120"
        required
      >
        <template #prefix><Icon name="mail" :size="15" /></template>
      </AppInput>

      <AppInput
        v-model="form.password"
        label="当前账号密码"
        :type="showPassword ? 'text' : 'password'"
        autocomplete="current-password"
        placeholder="输入登录密码确认身份"
        required
      >
        <template #prefix><Icon name="lock" :size="15" /></template>
      </AppInput>

      <AppCheckbox v-model="showPassword" label="显示密码" />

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
        :disabled="!form.email.trim() || !captchaCode.trim() || !captcha"
        @send="sendCode"
      />

      <p v-if="errorText" class="auth-error" role="alert">
        <Icon name="info" :size="14" />
        {{ errorText }}
      </p>

      <button type="submit" class="btn btn--primary auth-submit" :disabled="sending || !canSubmit">
        <span v-if="sending" class="auth-spinner" aria-hidden="true" />
        <span>{{ sending ? (isRebind ? '正在换绑…' : '正在绑定…') : isRebind ? '确认换绑' : '绑定邮箱' }}</span>
        <Icon v-if="!sending" name="arrowRight" :size="15" />
      </button>
    </form>

    <template #foot>
      <p>邮箱只用于登录找回与重要提醒；绑定后仍可用原密码登录。</p>
      <p>如果这不是你的账号，点右上角「换个账号」退出。</p>
    </template>
  </AuthPanel>
</template>

<style scoped>
.auth-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 10px;
  border: 0;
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
  background: var(--color-warn-wash);
  color: var(--color-warn);
  font-size: var(--text-2xs);
  line-height: 1.6;
}

.pw-toggle {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--color-ink-3);
}

.pw-toggle:hover {
  background: rgba(19, 26, 21, 0.06);
  color: var(--color-ink);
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
  margin-top: 4px;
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

.auth-skeleton {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.auth-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 20px 0;
  text-align: center;
  color: var(--color-ink-2);
}

.auth-state p {
  margin: 0;
  font-size: var(--text-sm);
}

.auth-done {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  text-align: center;
}

.auth-done__mark {
  display: grid;
  place-items: center;
  width: 58px;
  height: 58px;
  border-radius: 50%;
  background: var(--color-success-wash);
  color: var(--color-success);
}

.auth-done__facts {
  display: flex;
  width: 100%;
  gap: 12px;
  margin: 0;
}

.auth-done__facts div {
  flex: 1;
  border-radius: 12px;
  padding: 12px;
  background: rgba(19, 26, 21, 0.035);
}

.auth-done__facts dt {
  font-size: var(--text-2xs);
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.auth-done__facts dd {
  margin: 4px 0 0;
  font-size: var(--text-base);
  font-weight: 600;
  color: var(--color-ink);
  word-break: break-all;
}

.auth-done__note {
  margin: 0;
  font-size: var(--text-2xs);
  line-height: 1.7;
  color: var(--color-ink-3);
}
</style>
