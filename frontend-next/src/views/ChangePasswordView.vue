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
const form = reactive({ current: '', next: '', confirm: '' })
/** /auth/me 只返回脱敏邮箱（d***@example.com），发验证码必须让本人补全。 */
const boundEmail = ref('')
const captcha = ref<CaptchaResult | null>(null)
const captchaCode = ref('')
const captchaLoading = ref(false)
const emailCode = ref('')
const showPassword = ref(false)
const sendingCode = ref(false)
const submitting = ref(false)
const cooldown = ref(0)
const errorText = ref('')

let timer: number | null = null

const forced = computed(() => route.query.forced === '1' || me.value?.must_change_password === true)
const needsEmailCode = computed(() => Boolean(me.value?.email_verified))
const canSendCode = computed(
  () =>
    Boolean(boundEmail.value.trim() && captchaCode.value.trim() && captcha.value) &&
    cooldown.value <= 0,
)

/** 用脱敏邮箱粗略校验：首字符与域名一致，避免把验证码发到别的地址。 */
function matchesMasked(email: string): boolean {
  const masked = me.value?.email
  if (!masked || !masked.includes('@')) return true
  const [maskedLocal, maskedDomain] = masked.split('@')
  const [local, domain] = email.split('@')
  return (
    local.slice(0, 1).toLowerCase() === maskedLocal.slice(0, 1).toLowerCase() &&
    domain.toLowerCase() === maskedDomain.toLowerCase()
  )
}

function friendlyError(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40001) return (cause as Error)?.message || '请检查填写的内容'
  if (code === 40002) return '图形验证码不正确，请重新输入'
  if (code === 40003) return '邮箱验证码不正确或已过期'
  if (code === 40103) return '当前密码不正确'
  if (code === 40303) return '需要先修改密码才能继续使用'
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
  if (!canSendCode.value || !captcha.value) return
  errorText.value = ''
  const email = boundEmail.value.trim().toLowerCase()
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    errorText.value = '请填写完整的邮箱地址'
    return
  }
  if (!matchesMasked(email)) {
    errorText.value = `邮箱与当前账号不一致，应为 ${me.value?.email} 对应的完整地址`
    return
  }
  sendingCode.value = true
  try {
    const result = await authApi.sendEmailCode({
      email,
      purpose: 'change_password',
      captcha_id: captcha.value.captcha_id,
      captcha_code: captchaCode.value.trim().toUpperCase(),
    })
    toast.success('验证码已发送，请查收邮箱')
    startCooldown(result.cooldown_seconds ?? 60)
    // 图形验证码已被消费，换一张供再次发送使用。
    await loadCaptcha()
  } catch (cause) {
    errorText.value = friendlyError(cause, '验证码发送失败，请稍后重试')
    if ((cause as { code?: number })?.code === 40002) await loadCaptcha()
  } finally {
    sendingCode.value = false
  }
}

function validate(): string | null {
  if (!form.current) return '请输入当前密码'
  if (form.next.length < 8 || form.next.length > 32) return '新密码长度应为 8–32 个字符'
  if (!/[A-Za-z]/.test(form.next) || !/\d/.test(form.next)) return '新密码需要同时包含字母和数字'
  if (form.next !== form.confirm) return '两次输入的新密码不一致'
  if (form.next === form.current) return '新密码不能与当前密码相同'
  if (needsEmailCode.value && !emailCode.value.trim()) return '请填写邮箱验证码'
  return null
}

async function submit(): Promise<void> {
  if (submitting.value || sendingCode.value) return
  errorText.value = ''
  const invalid = validate()
  if (invalid) {
    errorText.value = invalid
    return
  }
  submitting.value = true
  try {
    await authApi.changePassword({
      current_password: form.current,
      new_password: form.next,
      email_code: needsEmailCode.value ? emailCode.value.trim() : undefined,
    })
    // 后端 auth_version+1，所有旧 token 立即失效，本地必须清干净再回登录页。
    session.logout()
    toast.success('密码已更新，请用新密码重新登录')
    await router.replace('/login')
  } catch (cause) {
    errorText.value = friendlyError(cause, '修改密码没有完成，请重试')
    if ((cause as { code?: number })?.code === 40002 && needsEmailCode.value) await loadCaptcha()
  } finally {
    submitting.value = false
  }
}

function logout(): void {
  session.logout()
  void router.replace('/login')
}

onMounted(async () => {
  await loadMe()
  if (me.value?.email_verified) await loadCaptcha()
})

onBeforeUnmount(() => {
  if (timer !== null) window.clearInterval(timer)
})
</script>

<template>
  <AuthPanel
    eyebrow="ACCOUNT SECURITY · 修改密码"
    :title="forced ? '先换一个密码，再继续。' : '修改密码。'"
    :subtitle="
      forced
        ? '这个账号的密码是临时密码，或已被老师重置。修改后旧密码立即失效。'
        : '修改成功后所有设备上的登录都会失效，需要重新登录。'
    "
  >
    <template #aside>
      <button type="button" class="auth-link" @click="logout">
        <Icon name="logout" :size="13" />
        {{ forced ? '退出登录' : '换个账号' }}
      </button>
    </template>

    <div v-if="booting" class="auth-skeleton" aria-label="账号信息加载中">
      <span class="sk-line" style="width: 42%" />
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

    <form v-else class="auth-form" novalidate @submit.prevent="submit">
      <div v-if="forced" class="auth-form__notice">
        <Icon name="alert" :size="14" />
        <span>在完成改密前，其他页面会一直把你送回来。临时密码请向老师或管理员确认。</span>
      </div>

      <AppInput
        v-model="form.current"
        :label="forced ? '临时密码 / 当前密码' : '当前密码'"
        :type="showPassword ? 'text' : 'password'"
        autocomplete="current-password"
        placeholder="输入正在使用的密码"
        :maxlength="32"
        required
      >
        <template #prefix><Icon name="lock" :size="15" /></template>
      </AppInput>

      <div class="auth-row">
        <AppInput
          v-model="form.next"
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
          v-model="form.confirm"
          label="确认新密码"
          :type="showPassword ? 'text' : 'password'"
          autocomplete="new-password"
          placeholder="再输入一次"
          :maxlength="32"
          required
        >
          <template #prefix><Icon name="lock" :size="15" /></template>
        </AppInput>
      </div>

      <AppCheckbox v-model="showPassword" label="显示密码" />

      <template v-if="needsEmailCode">
        <AppInput
          v-model="boundEmail"
          label="账号绑定的邮箱"
          type="email"
          inputmode="email"
          autocomplete="email"
          placeholder="填写完整邮箱，用于接收验证码"
          :hint="`当前绑定：${me?.email || '已绑定'}；发信需要完整地址`"
          :maxlength="254"
          required
        >
          <template #prefix><Icon name="mail" :size="15" /></template>
        </AppInput>

        <div class="auth-form__hint">
          <Icon name="info" :size="13" />
          <span>先填邮箱并完成图形验证码，再点「发送验证码」；验证码 10 分钟内有效。</span>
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
          :disabled="!boundEmail.trim() || !captchaCode.trim() || !captcha"
          @send="sendCode"
        />
      </template>

      <div v-else class="auth-form__hint">
        <Icon name="info" :size="13" />
        <span>当前账号还没有绑定邮箱，修改密码不需要邮箱验证码。</span>
      </div>

      <p v-if="errorText" class="auth-error" role="alert">
        <Icon name="info" :size="14" />
        {{ errorText }}
      </p>

      <button type="submit" class="btn btn--primary auth-submit" :disabled="submitting">
        <span v-if="submitting" class="auth-spinner" aria-hidden="true" />
        <span>{{ submitting ? '正在修改…' : '修改密码' }}</span>
        <Icon v-if="!submitting" name="arrowRight" :size="15" />
      </button>
    </form>

    <template #foot>
      <p v-if="forced">改密完成后会用新密码重新登录，原来的临时密码不再可用。</p>
      <p v-else>忘记当前密码时不能用这一页；请退出后在登录页走「找回密码」。</p>
      <p>密码规则：8–32 个字符，同时包含字母和数字。</p>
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

.auth-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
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

.auth-form__hint {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  border-radius: 10px;
  padding: 9px 12px;
  background: rgba(19, 26, 21, 0.035);
  color: var(--color-ink-3);
  font-size: var(--text-2xs);
  line-height: 1.6;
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

@media (max-width: 560px) {
  .auth-row {
    grid-template-columns: 1fr;
  }
}
</style>
