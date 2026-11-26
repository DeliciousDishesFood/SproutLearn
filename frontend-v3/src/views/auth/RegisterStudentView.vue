<script setup lang="ts">
// 学生邮箱注册：邮箱 + 验证码 + 密码 + 图形验证码；成功后自动登录并进入空状态引导。
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Sprout } from 'lucide-vue-next'
import PublicLayout from '@/layouts/PublicLayout.vue'
import BaseField from '@/components/ui/BaseField.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import AuthCaptcha from '@/components/business/AuthCaptcha.vue'
import EmailCodeButton from '@/components/business/EmailCodeButton.vue'
import { useAuthStore } from '@/stores/auth'
import { isApiError, toUserMessage } from '@/api/client'
import { ERROR_CODE } from '@/utils/constants'
import { PASSWORD_RULE_TEXT, validatePassword } from '@/utils/password'
import { useToast } from '@/composables/useToast'

const auth = useAuthStore()
const router = useRouter()
const toast = useToast()

const form = reactive({ name: '', email: '', password: '', email_code: '' })
const captchaCode = ref('')
const captchaId = ref('')
const captchaRef = ref<InstanceType<typeof AuthCaptcha> | null>(null)
const loading = ref(false)
const errorText = ref('')

const EMAIL_RE = /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$/

function validate(): boolean {
  if (!form.name.trim()) {
    errorText.value = '请填写姓名'
    return false
  }
  if (!EMAIL_RE.test(form.email.trim())) {
    errorText.value = '请填写正确的邮箱'
    return false
  }
  const passwordError = validatePassword(form.password)
  if (passwordError) {
    errorText.value = passwordError
    return false
  }
  if (!form.email_code.trim()) {
    errorText.value = '请填写邮箱验证码'
    return false
  }
  if (!captchaCode.value.trim()) {
    errorText.value = '请填写图形验证码'
    return false
  }
  return true
}

async function submit(): Promise<void> {
  if (loading.value) return
  errorText.value = ''
  if (!validate()) return
  loading.value = true
  try {
    await auth.registerStudent({
      email: form.email.trim().toLowerCase(),
      password: form.password,
      name: form.name.trim(),
      captcha_id: captchaId.value,
      captcha_code: captchaCode.value.trim().toUpperCase(),
      email_code: form.email_code.trim(),
    })
    toast.success('注册成功，已为你登录')
    await router.replace('/student')
  } catch (error) {
    if (isApiError(error) && error.code === ERROR_CODE.EMAIL_EXISTS) {
      errorText.value = '该邮箱已注册，请直接登录'
    } else {
      errorText.value = toUserMessage(error)
    }
    // 图形验证码一次性消费；邮箱验证码错误时重新获取更稳妥。
    void captchaRef.value?.refresh()
    if (isApiError(error) && error.code === ERROR_CODE.EMAIL_CODE_INVALID) {
      form.email_code = ''
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <PublicLayout>
    <main class="login">
      <section class="login-story">
        <RouterLink class="brand" to="/">
          <span class="brand__mark" aria-hidden="true"><Sprout :size="19" /></span>
          <span class="brand__text">青芽 <em>SproutLearn</em></span>
        </RouterLink>
        <div class="story">
          <p class="eyebrow">STUDENT SIGN UP</p>
          <h1>用邮箱注册，<br />再扫码进入课程。</h1>
          <p class="story__lede">
            注册后会自动登录。加入课程需要老师提供的邀请码或课程二维码，加入后即可看到课程作业与待办。
          </p>
          <ul class="story__list">
            <li><i></i>邮箱可用于登录与找回密码</li>
            <li><i></i>支持同时加入多门课程并随时切换</li>
            <li><i></i>经验、等级与成长记录自动累计</li>
          </ul>
        </div>
      </section>

      <section class="login-form-wrap">
        <form class="login-card" novalidate @submit.prevent="submit">
          <header class="login-card__head">
            <h2>学生注册</h2>
            <p>注册后自动登录；未加入课程时先进入加入课程引导。</p>
          </header>

          <BaseField label="姓名">
            <input v-model="form.name" type="text" autocomplete="name" placeholder="真实姓名" @input="errorText = ''" />
          </BaseField>

          <BaseField label="邮箱">
            <input
              v-model="form.email"
              type="email"
              autocomplete="email"
              placeholder="name@example.com"
              @input="errorText = ''"
            />
          </BaseField>

          <BaseField label="密码" :hint="PASSWORD_RULE_TEXT">
            <input
              v-model="form.password"
              type="password"
              autocomplete="new-password"
              placeholder="设置登录密码"
              @input="errorText = ''"
            />
          </BaseField>

          <BaseField label="图形验证码" hint="发送邮箱验证码前需要先填写">
            <AuthCaptcha
              ref="captchaRef"
              v-model="captchaCode"
              @update:captcha-id="captchaId = $event"
            />
          </BaseField>

          <BaseField label="邮箱验证码">
            <span class="code-row">
              <input
                v-model="form.email_code"
                type="text"
                inputmode="numeric"
                maxlength="6"
                autocomplete="one-time-code"
                placeholder="6 位验证码"
                @input="errorText = ''"
              />
              <EmailCodeButton
                :email="form.email"
                purpose="register_student"
                :captcha-id="captchaId"
                :captcha-code="captchaCode"
                @error="errorText = $event"
                @sent="errorText = ''"
              />
            </span>
          </BaseField>

          <p v-if="errorText" class="form-error" role="alert">{{ errorText }}</p>

          <BaseButton variant="primary" type="submit" :loading="loading">注册并进入</BaseButton>
          <div class="login-links">
            <RouterLink class="login-link" to="/login">已有账号，去登录</RouterLink>
            <RouterLink class="login-link" to="/register/teacher">我是老师</RouterLink>
          </div>
        </form>
      </section>
    </main>
  </PublicLayout>
</template>

<style scoped>
.code-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.code-row input {
  flex: 1 1 auto;
  min-width: 0;
}
</style>
