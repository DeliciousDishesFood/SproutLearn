<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AuthPanel from '@/components/AuthPanel.vue'
import CaptchaField from '@/components/CaptchaField.vue'
import EmailCodeField from '@/components/EmailCodeField.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppCheckbox from '@/components/ui/AppCheckbox.vue'
import { authApi } from '@/api'
import type { CaptchaResult, EmailPurpose } from '@/api/types'
import { session } from '@/lib/session'
import { toast } from '@/composables/useToast'

const route = useRoute()
const router = useRouter()

const isTeacher = computed(() => route.name === 'register-teacher')
const purpose = computed<EmailPurpose>(() =>
  isTeacher.value ? 'register_teacher' : 'register_student',
)

const form = reactive({ name: '', email: '', phone: '', password: '', confirm: '' })
const captchaCode = ref('')
const emailCode = ref('')
const captcha = ref<CaptchaResult | null>(null)
const captchaLoading = ref(false)
const showPassword = ref(false)
const cooldown = ref(0)
const sendingCode = ref(false)
const submitting = ref(false)
const errorText = ref('')

let timer: number | null = null

const title = computed(() =>
  isTeacher.value ? '创建教师账号，开始建班。' : '创建学生账号，加入班级。',
)
const subtitle = computed(() =>
  isTeacher.value
    ? '注册后可以创建班级、上传知识库、组卷和批改。学生凭邀请码加入你的班级。'
    : '注册后还需要老师给的 6 位邀请码才能进入班级；没有班级时不会看到作业。',
)
const otherPath = computed(() => (isTeacher.value ? '/register/student' : '/register/teacher'))
const otherLabel = computed(() => (isTeacher.value ? '我是学生' : '我是老师'))

const canSendCode = computed(
  () =>
    Boolean(form.email.trim() && captchaCode.value.trim() && captcha.value) &&
    cooldown.value <= 0 &&
    !sendingCode.value,
)

function isValidEmail(value: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)
}

function friendlyError(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40001) return (cause as Error)?.message || '请检查填写的内容'
  if (code === 40002) return '图形验证码不正确，请重新输入'
  if (code === 40003) return '邮箱验证码不正确或已过期'
  if (code === 40914) return '这个邮箱已经注册过了，直接登录或换一个邮箱'
  if (code === 42901) return '操作太频繁，请稍后再试'
  if (code === 42902) return '验证码发送太频繁，请稍后再试'
  if (code === 42903) return '今天的验证码发送次数已达上限'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return (cause as Error)?.message || fallback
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
  const email = form.email.trim().toLowerCase()
  if (!isValidEmail(email)) {
    errorText.value = '请先填写有效的邮箱地址'
    return
  }
  sendingCode.value = true
  try {
    const result = await authApi.sendEmailCode({
      email,
      purpose: purpose.value,
      captcha_id: captcha.value.captcha_id,
      captcha_code: captchaCode.value.trim().toUpperCase(),
    })
    toast.success('验证码已发送，请查收邮箱')
    startCooldown(result.cooldown_seconds ?? 60)
    // 发送验证码会消费图形验证码，必须换一张再提交。
    await loadCaptcha()
  } catch (cause) {
    errorText.value = friendlyError(cause, '验证码发送失败，请稍后重试')
    if ((cause as { code?: number })?.code === 40002) await loadCaptcha()
  } finally {
    sendingCode.value = false
  }
}

function validate(): string | null {
  const name = form.name.trim()
  if (name.length < 1 || name.length > 50) return '请填写姓名（1–50 个字符）'
  if (!isValidEmail(form.email.trim())) return '请填写有效的邮箱地址'
  if (isTeacher.value && form.phone.trim() && !/^1\d{10}$/.test(form.phone.trim())) {
    return '手机号应为 11 位数字，或留空'
  }
  if (form.password.length < 8 || form.password.length > 32) return '密码长度应为 8–32 个字符'
  if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) {
    return '密码需要同时包含字母和数字'
  }
  if (form.confirm !== form.password) return '两次输入的密码不一致'
  if (!captcha.value || !captchaCode.value.trim()) return '请填写图形验证码'
  if (!emailCode.value.trim()) return '请填写邮箱验证码'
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
  if (!captcha.value) return
  submitting.value = true
  try {
    const payload = {
      name: form.name.trim(),
      email: form.email.trim().toLowerCase(),
      password: form.password,
      captcha_id: captcha.value.captcha_id,
      captcha_code: captchaCode.value.trim().toUpperCase(),
      email_code: emailCode.value.trim(),
    }
    const result = isTeacher.value
      ? await authApi.registerTeacher({ ...payload, phone: form.phone.trim() || null })
      : await authApi.registerStudent(payload)
    session.adoptAuth(result)
    toast.success(isTeacher.value ? '教师账号已创建' : '学生账号已创建')
    await router.replace(isTeacher.value ? '/teacher' : '/student/no-class')
  } catch (cause) {
    errorText.value = friendlyError(cause, '注册没有完成，请重试')
    captchaCode.value = ''
    if ((cause as { code?: number })?.code === 40002) await loadCaptcha()
  } finally {
    submitting.value = false
  }
}

/** 教师/学生互切时，已发送的验证码与 purpose 绑定，必须清掉。 */
watch(purpose, () => {
  emailCode.value = ''
  errorText.value = ''
})

onMounted(() => {
  void loadCaptcha()
})

onBeforeUnmount(() => {
  if (timer !== null) window.clearInterval(timer)
})
</script>

<template>
  <AuthPanel
    :eyebrow="isTeacher ? 'CREATE ACCOUNT · 教师注册' : 'CREATE ACCOUNT · 学生注册'"
    :title="title"
    :subtitle="subtitle"
    width="md"
  >
    <template #aside>
      <RouterLink to="/login" class="auth-link">
        <Icon name="arrowLeft" :size="13" />
        已有账号，去登录
      </RouterLink>
    </template>

    <form class="auth-form" novalidate @submit.prevent="submit">
      <div class="auth-row" :class="{ 'auth-row--single': !isTeacher }">
        <AppInput
          v-model="form.name"
          :label="isTeacher ? '姓名' : '你的名字'"
          autocomplete="name"
          :placeholder="isTeacher ? '例如：王老师' : '例如：李小明'"
          :maxlength="50"
          required
        >
          <template #prefix><Icon name="user" :size="15" /></template>
        </AppInput>

        <AppInput
          v-if="isTeacher"
          v-model="form.phone"
          label="手机号（选填）"
          type="tel"
          inputmode="tel"
          autocomplete="tel"
          placeholder="11 位手机号"
          hint="仅作备用联系方式，可稍后在账号设置补充"
          :maxlength="11"
        >
          <template #prefix><Icon name="target" :size="15" /></template>
        </AppInput>
      </div>

      <AppInput
        v-model="form.email"
        label="邮箱"
        type="email"
        inputmode="email"
        autocomplete="email"
        placeholder="name@example.com"
        hint="用于登录后找回密码与接收验证码，注册后不能随意更换"
        :maxlength="254"
        required
      >
        <template #prefix><Icon name="mail" :size="15" /></template>
      </AppInput>

      <div class="auth-row">
        <AppInput
          v-model="form.password"
          label="设置密码"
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
          label="确认密码"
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

      <button type="submit" class="btn btn--primary auth-submit" :disabled="submitting">
        <span v-if="submitting" class="auth-spinner" aria-hidden="true" />
        <span>{{ submitting ? '正在创建…' : isTeacher ? '创建教师账号' : '创建学生账号' }}</span>
        <Icon v-if="!submitting" name="arrowRight" :size="15" />
      </button>
    </form>

    <template #foot>
      <p>
        <RouterLink :to="otherPath" class="auth-switch">{{ otherLabel }}，用另一个身份注册</RouterLink>
      </p>
      <p v-if="isTeacher">教师账号注册后不会自动创建班级，进入工作台后先建班。</p>
      <p v-else>学生账号注册成功后还需要邀请码；没有邀请码请先联系老师。</p>
      <p>注册需要邮箱验证码；如果收不到邮件，请先检查垃圾邮件箱。</p>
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

.auth-row--single {
  grid-template-columns: 1fr;
}

.auth-switch {
  font-weight: 650;
  color: var(--color-ink);
  text-decoration: underline;
  text-decoration-color: rgba(19, 26, 21, 0.25);
  text-underline-offset: 3px;
}

.auth-switch:hover {
  text-decoration-color: currentColor;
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

@media (max-width: 560px) {
  .auth-row {
    grid-template-columns: 1fr;
  }
}
</style>
