<script setup lang="ts">
// 邮箱绑定 / 换绑：G2 拦截（40306）后的唯一通道。
// 绑定：email + 密码 + 图形验证码 + 邮箱验证码；换绑：new_email + 同上，成功后旧 token 失效。
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ShieldCheck, Sprout } from 'lucide-vue-next'
import PublicLayout from '@/layouts/PublicLayout.vue'
import BaseField from '@/components/ui/BaseField.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import AuthCaptcha from '@/components/business/AuthCaptcha.vue'
import EmailCodeButton from '@/components/business/EmailCodeButton.vue'
import { useAuthStore } from '@/stores/auth'
import { isApiError, toUserMessage } from '@/api/client'
import { ERROR_CODE } from '@/utils/constants'
import { useToast } from '@/composables/useToast'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()

const form = reactive({ email: '', password: '', email_code: '' })
const captchaCode = ref('')
const captchaId = ref('')
const captchaRef = ref<InstanceType<typeof AuthCaptcha> | null>(null)
const loading = ref(false)
const errorText = ref('')

/** 已绑定账号直接进入换绑模式；后端 40914 reason=already_bound 时也会切过来。 */
const rebinding = ref(Boolean(auth.user?.email_verified))

const maskedEmail = computed(() => auth.user?.email ?? '')
const purpose = computed(() => (rebinding.value ? 'rebind_email' : 'bind_legacy'))
const homePath = computed(() => (auth.isTeacher ? '/teacher' : '/student'))

function targetAfterBind(): string {
  const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
  if (redirect.startsWith('/') && !redirect.startsWith('//') && !redirect.startsWith('/account/bind-email')) {
    return redirect
  }
  return homePath.value
}

function switchToRebind(message: string): void {
  rebinding.value = true
  form.email = ''
  form.email_code = ''
  captchaCode.value = ''
  errorText.value = message
  void captchaRef.value?.refresh()
}

async function submit(): Promise<void> {
  if (loading.value) return
  errorText.value = ''
  if (!form.email.trim()) {
    errorText.value = '请填写邮箱'
    return
  }
  if (!form.password) {
    errorText.value = '请输入当前密码'
    return
  }
  if (!captchaCode.value.trim()) {
    errorText.value = '请填写图形验证码'
    return
  }
  if (!form.email_code.trim()) {
    errorText.value = '请填写邮箱验证码'
    return
  }
  loading.value = true
  try {
    if (rebinding.value) {
      await auth.rebindEmail({
        new_email: form.email.trim().toLowerCase(),
        password: form.password,
        captcha_id: captchaId.value,
        captcha_code: captchaCode.value.trim().toUpperCase(),
        email_code: form.email_code.trim(),
      })
      toast.success('邮箱已换绑，已使用新凭证继续登录')
      await router.replace(targetAfterBind())
      return
    }
    await auth.bindEmail({
      email: form.email.trim().toLowerCase(),
      password: form.password,
      captcha_id: captchaId.value,
      captcha_code: captchaCode.value.trim().toUpperCase(),
      email_code: form.email_code.trim(),
    })
    toast.success('邮箱绑定成功')
    await router.replace(targetAfterBind())
  } catch (error) {
    if (
      isApiError(error) &&
      error.code === ERROR_CODE.EMAIL_EXISTS &&
      (error.data as { reason?: string } | null)?.reason === 'already_bound' &&
      !rebinding.value
    ) {
      switchToRebind('该账号已绑定邮箱，请改用换绑')
      return
    }
    errorText.value = toUserMessage(error)
    void captchaRef.value?.refresh()
    if (isApiError(error) && error.code === ERROR_CODE.EMAIL_CODE_INVALID) {
      form.email_code = ''
    }
  } finally {
    loading.value = false
  }
}

async function logout(): Promise<void> {
  await auth.logout()
  await router.replace('/login')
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
          <p class="eyebrow">SECURITY · 账号邮箱</p>
          <h1>{{ rebinding ? '更换绑定邮箱。' : '先绑定邮箱，再继续。' }}</h1>
          <p class="story__lede">
            邮箱用于登录、找回密码与接收重要通知。学校统一开通的存量账号需要补绑一次邮箱才能继续使用。
          </p>
          <ul class="story__list">
            <li><i></i>邮箱地址不会完整展示，仅显示掩码</li>
            <li><i></i>换绑成功后旧登录凭证立即失效</li>
            <li><i></i>绑定完成后自动回到原来的页面</li>
          </ul>
        </div>
      </section>

      <section class="login-form-wrap">
        <form class="login-card" novalidate @submit.prevent="submit">
          <header class="login-card__head">
            <h2>{{ rebinding ? '换绑邮箱' : '绑定邮箱' }}</h2>
            <p v-if="rebinding && maskedEmail">
              当前邮箱：<b class="mono">{{ maskedEmail }}</b>
            </p>
            <p v-else-if="maskedEmail">当前账号：<b class="mono">{{ maskedEmail }}</b></p>
            <p v-else>为保护账号安全，绑定前需要验证当前密码。</p>
          </header>

          <BaseField :label="rebinding ? '新邮箱' : '邮箱'">
            <input
              v-model="form.email"
              type="email"
              autocomplete="email"
              placeholder="name@example.com"
              @input="errorText = ''"
            />
          </BaseField>

          <BaseField label="当前密码" hint="临时密码也填写在这里">
            <input
              v-model="form.password"
              type="password"
              autocomplete="current-password"
              placeholder="登录密码"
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
                :purpose="purpose"
                :captcha-id="captchaId"
                :captcha-code="captchaCode"
                @error="errorText = $event"
                @sent="errorText = ''"
              />
            </span>
          </BaseField>

          <p v-if="errorText" class="form-error" role="alert">{{ errorText }}</p>

          <BaseButton variant="primary" type="submit" :loading="loading">
            <ShieldCheck :size="15" aria-hidden="true" />
            {{ rebinding ? '确认换绑' : '完成绑定并继续' }}
          </BaseButton>
          <div class="login-links">
            <button class="login-link" type="button" @click="logout">退出登录</button>
            <RouterLink v-if="!rebinding" class="login-link" to="/login">返回登录</RouterLink>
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
