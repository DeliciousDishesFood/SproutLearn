<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { authApi } from '@/api'
import type { AuthUser, CaptchaResult } from '@/api/types'
import { session } from '@/lib/session'

const route = useRoute()
const router = useRouter()

const form = reactive({ email: '', password: '' })
const captchaCode = ref('')
const captcha = ref<CaptchaResult | null>(null)
const captchaLoading = ref(false)
const showPassword = ref(false)
const loading = ref(false)
const errorText = ref('')
const quote = { text: '不积跬步，无以至千里。', from: '荀子 · 劝学' }

/**
 * 只接受站内绝对路径，拒绝 `//evil.com`、`/login` 与外部 URL。
 * 深链由路由守卫以 `?redirect=` 写入，登录后必须原样返回。
 */
function safeRedirect(raw: unknown): string | null {
  if (typeof raw !== 'string' || !raw) return null
  if (!raw.startsWith('/') || raw.startsWith('//')) return null
  if (raw.startsWith('/login')) return null
  return raw
}

const redirectTarget = computed(() => safeRedirect(route.query.redirect))
const redirectHint = computed(() => {
  const target = redirectTarget.value
  if (!target) return ''
  try {
    const url = new URL(target, window.location.origin)
    return `${url.pathname}${url.search}${url.hash}`
  } catch {
    return target
  }
})

/** 登录后的决策树：强改密 → 强绑邮箱 → 原深链 → 未入班 → 角色首页。 */
function landingFor(user: AuthUser, target: string | null): string {
  if (user.must_change_password) return '/account/change-password?forced=1'
  if (user.must_bind_email) return '/account/bind-email'
  if (target) return target
  if (user.role === 'student') {
    const hasClass =
      typeof user.classes_count === 'number' ? user.classes_count > 0 : Boolean(user.class_id)
    if (!hasClass) return '/student/no-class'
    return '/student'
  }
  return '/teacher'
}

const canSubmit = computed(
  () => Boolean(form.email.trim() && form.password && captchaCode.value.trim() && captcha.value),
)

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

function friendlyError(error: unknown): string {
  const code = (error as { code?: number })?.code
  if (code === 40103) return '邮箱或密码不正确'
  if (code === 40002) return '验证码不正确，已换一张，请重新输入'
  if (code === 42901) return '尝试次数太多，请等待 5 分钟后再试'
  if (code === 40303) return '账号已停用，请联系老师'
  if (code === 40001) return (error as Error)?.message || '登录信息不完整，请检查后重试'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return (error as Error)?.message || '登录没有完成，请重试'
}

function shouldRefreshCaptcha(error: unknown): boolean {
  const code = (error as { code?: number })?.code
  return code !== 42901 && code !== -1
}

async function submit(): Promise<void> {
  if (loading.value) return
  errorText.value = ''
  if (!form.email.trim() || !form.password) {
    errorText.value = '请填写邮箱和密码'
    return
  }
  if (!captcha.value || !captchaCode.value.trim()) {
    errorText.value = '请填写图形验证码'
    return
  }

  loading.value = true
  try {
    const user = await session.login({
      email: form.email.trim().toLowerCase(),
      password: form.password,
      captcha_id: captcha.value.captcha_id,
      captcha_code: captchaCode.value.trim().toUpperCase(),
    })
    await router.replace(landingFor(user, redirectTarget.value))
  } catch (error) {
    errorText.value = friendlyError(error)
    captchaCode.value = ''
    if (shouldRefreshCaptcha(error)) await loadCaptcha()
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void loadCaptcha()
})
</script>

<template>
  <main class="login">
    <section class="art" aria-label="青芽介绍">
      <div class="art__glow" aria-hidden="true" />

      <header class="art__head fade-in">
        <span class="art__mark"><Icon name="leaf" :size="17" :stroke="2" /></span>
        <span class="art__wordmark">青芽<em>SproutLearn</em></span>
      </header>

      <div class="art__center">
        <p class="art__eyebrow fade-in" style="--i: 1">LEARNING, VISIBLE · 学习看得见</p>
        <h1 class="art__title reveal" style="--i: 1">
          让每一次练习，<br />
          <span class="art__accent">长成</span>看得见的进步。
        </h1>
        <p class="art__lede reveal" style="--i: 2">
          作业、讲评、薄弱点，都回到同一个地方。每天只做一件事，也知道自己在往哪里走。
        </p>

        <div class="art__chart reveal" style="--i: 3" aria-hidden="true">
          <svg viewBox="0 0 560 168" fill="none">
            <path d="M0 132h560M0 88h560M0 44h560" stroke="rgba(255,255,255,0.07)" />
            <path
              class="art__line"
              d="M8 138C64 136 96 118 136 116c44-2 62-26 102-30 38-4 58 12 94 4 38-8 54-34 96-40 34-5 60-2 96-10"
              stroke="var(--color-lime)"
              stroke-width="2.2"
              stroke-linecap="round"
            />
            <path
              d="M8 138C64 136 96 118 136 116c44-2 62-26 102-30 38-4 58 12 94 4 38-8 54-34 96-40 34-5 60-2 96-10V168H8Z"
              fill="url(#art-fill)"
            />
            <circle cx="332" cy="90" r="4.5" fill="#0e1612" stroke="var(--color-lime)" stroke-width="2" />
            <circle cx="528" cy="40" r="5" fill="var(--color-lime)" />
            <defs>
              <linearGradient id="art-fill" x1="0" y1="0" x2="0" y2="1">
                <stop stop-color="var(--color-lime)" stop-opacity="0.14" />
                <stop offset="1" stop-color="var(--color-lime)" stop-opacity="0" />
              </linearGradient>
            </defs>
          </svg>
          <div class="art__chart-labels">
            <span>周一</span><span>周三</span><span>周五</span><span>今天 · +40 XP</span>
          </div>
        </div>
      </div>

      <footer class="art__foot">
        <ul class="art__caps">
          <li><b>自动保存</b><span>切换题目不丢答案</span></li>
          <li><b>讲评有据</b><span>官方解析与 AI 分开标注</span></li>
          <li><b>成长留痕</b><span>每次练习都算数</span></li>
        </ul>
        <p class="art__quote">“{{ quote.text }}”<span>{{ quote.from }}</span></p>
      </footer>
    </section>

    <section class="form-side">
      <div class="form-card">
        <header class="form-head">
          <p class="eyebrow">SIGN IN · 账号登录</p>
          <h2 class="form-title">欢迎回来</h2>
          <p class="form-sub">用邮箱继续你的学习空间。</p>
          <p v-if="redirectHint" class="redirect-hint">
            <Icon name="arrowRight" :size="13" />
            <span>登录后回到 <b>{{ redirectHint }}</b></span>
          </p>
        </header>

        <form class="form" novalidate @submit.prevent="submit">
          <label class="field">
            <span class="field__label">邮箱 <em>EMAIL</em></span>
            <span class="field__box">
              <Icon name="mail" :size="16" class="text-ink-3" />
              <input
                v-model="form.email"
                type="email"
                autocomplete="username"
                placeholder="name@example.com"
                @input="errorText = ''"
              />
            </span>
          </label>

          <label class="field">
            <span class="field__label">密码 <em>PASSWORD</em></span>
            <span class="field__box">
              <Icon name="lock" :size="16" class="text-ink-3" />
              <input
                v-model="form.password"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="current-password"
                placeholder="登录密码"
                @input="errorText = ''"
              />
              <button
                type="button"
                class="pw-toggle"
                :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                @click="showPassword = !showPassword"
              >
                <Icon :name="showPassword ? 'eyeOff' : 'eye'" :size="16" />
              </button>
            </span>
          </label>

          <div class="field">
            <span class="field__label">
              验证码 <em>CAPTCHA</em>
              <button type="button" class="refresh" :disabled="captchaLoading" @click="loadCaptcha">
                <Icon name="refresh" :size="12" />换一张
              </button>
            </span>
            <div class="captcha-row">
              <span class="field__box captcha-input">
                <input
                  v-model="captchaCode"
                  type="text"
                  inputmode="text"
                  maxlength="6"
                  autocomplete="off"
                  placeholder="输入右侧字符"
                  @input="errorText = ''"
                />
              </span>
              <button
                type="button"
                class="captcha-box"
                :aria-label="captchaLoading ? '验证码加载中' : '点击刷新验证码'"
                @click="loadCaptcha"
              >
                <template v-if="captcha">
                  <span v-html="captcha.svg" />
                </template>
                <span v-else class="captcha-empty">
                  {{ captchaLoading ? '加载中' : '刷新' }}
                </span>
              </button>
            </div>
          </div>

          <p v-if="errorText" class="error" role="alert">
            <Icon name="info" :size="14" />{{ errorText }}
          </p>

          <button class="submit" type="submit" :disabled="loading || !canSubmit">
            <span v-if="loading" class="spinner" aria-hidden="true" />
            <span>{{ loading ? '正在登录…' : '登录' }}</span>
            <Icon v-if="!loading" name="arrowRight" :size="16" />
          </button>
        </form>

        <p class="form-foot">
          账号由老师创建。<RouterLink to="/forgot-password">忘记密码？</RouterLink>也可联系老师重置。
        </p>

        <p class="form-register">
          <span>还没有账号？</span>
          <RouterLink to="/register/student">学生注册</RouterLink>
          <RouterLink to="/register/teacher">教师注册</RouterLink>
        </p>
      </div>
    </section>
  </main>
</template>

<style scoped>
.login {
  display: grid;
  grid-template-columns: 1.08fr 0.92fr;
  width: calc(100% - 40px);
  max-width: 1560px;
  min-height: calc(100dvh - 40px);
  margin: 20px auto;
  border-radius: 42px;
  overflow: hidden;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.72), rgba(255, 255, 255, 0.46));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.78),
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 50px 120px -70px rgba(30, 50, 65, 0.45);
  backdrop-filter: blur(28px) saturate(1.1);
  -webkit-backdrop-filter: blur(28px) saturate(1.1);
}

/* ---------- 左：石墨品牌面 ---------- */
.art {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  overflow: hidden;
  padding: 38px 54px 40px;
  border-radius: 0 48px 48px 0;
  background:
    radial-gradient(70% 70% at 100% 0%, rgba(154, 230, 0, 0.18), transparent 60%),
    radial-gradient(60% 70% at 0% 100%, rgba(70, 160, 140, 0.2), transparent 60%),
    linear-gradient(160deg, #13221b, #0a1210 70%);
  box-shadow: inset -1px 0 0 rgba(255, 255, 255, 0.07);
  color: #eef4ef;
}

.art__glow {
  position: absolute;
  inset: -20% -10% auto 30%;
  height: 70%;
  background: radial-gradient(closest-side, rgba(154, 230, 0, 0.16), transparent 72%);
  pointer-events: none;
}

.art__head {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
}

.art__mark {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--color-lime);
  color: #172000;
}

.art__wordmark {
  font-size: 15px;
  font-weight: 650;
  letter-spacing: -0.02em;
}

.art__wordmark em {
  margin-left: 7px;
  font-style: normal;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: rgba(238, 244, 239, 0.45);
}

.art__center {
  position: relative;
  max-width: 620px;
  padding: 48px 0 24px;
}

.art__eyebrow {
  margin: 0 0 22px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.22em;
  color: rgba(238, 244, 239, 0.42);
}

.art__title {
  margin: 0;
  font-size: clamp(40px, 4.4vw, 62px);
  font-weight: 650;
  line-height: 1.12;
  letter-spacing: -0.055em;
}

.art__accent {
  position: relative;
  color: var(--color-lime);
}

.art__accent::after {
  content: '';
  position: absolute;
  left: 2%;
  right: -2%;
  bottom: -6px;
  height: 7px;
  border-radius: 50%;
  background: linear-gradient(90deg, rgba(154, 230, 0, 0.55), rgba(154, 230, 0, 0.05));
  filter: blur(2px);
}

.art__lede {
  max-width: 410px;
  margin: 26px 0 0;
  font-size: 14px;
  line-height: 1.85;
  color: rgba(238, 244, 239, 0.56);
}

.art__chart {
  margin-top: 44px;
}

.art__chart svg {
  display: block;
  width: 100%;
  max-width: 540px;
  height: auto;
}

.art__line {
  stroke-dasharray: 900;
  animation: draw-line 1800ms var(--ease-out) 300ms both;
}

.art__chart-labels {
  display: flex;
  justify-content: space-between;
  max-width: 540px;
  margin-top: 4px;
  font-size: 9.5px;
  letter-spacing: 0.12em;
  color: rgba(238, 244, 239, 0.34);
}

.art__chart-labels span:last-child {
  color: var(--color-lime);
}

.art__foot {
  position: relative;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 28px;
}

.art__caps {
  display: flex;
  gap: 34px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.art__caps li {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.art__caps b {
  font-size: 11.5px;
  font-weight: 600;
  color: rgba(238, 244, 239, 0.86);
}

.art__caps span {
  font-size: 10.5px;
  color: rgba(238, 244, 239, 0.4);
}

.art__quote {
  max-width: 250px;
  margin: 0;
  font-family: var(--font-serif);
  font-size: 13px;
  line-height: 1.6;
  color: rgba(238, 244, 239, 0.62);
  text-align: right;
}

.art__quote span {
  display: block;
  margin-top: 5px;
  font-family: var(--font-sans);
  font-size: 9.5px;
  letter-spacing: 0.1em;
  color: rgba(238, 244, 239, 0.46);
}

/* ---------- 右：表单 ---------- */
.form-side {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 48px 40px;
  background: linear-gradient(140deg, rgba(255, 255, 255, 0.6), rgba(255, 255, 255, 0.32));
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
}

.form-card {
  width: 100%;
  max-width: 356px;
}

.form-head {
  margin-bottom: 34px;
}

.form-title {
  margin: 10px 0 0;
  font-size: 34px;
  font-weight: 650;
  letter-spacing: -0.045em;
  line-height: 1.1;
}

.form-sub {
  margin: 10px 0 0;
  font-size: 13px;
  color: var(--color-ink-2);
}

.redirect-hint {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 13px 0 0;
  padding: 8px 10px;
  border-radius: 10px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: 10.5px;
  line-height: 1.55;
}

.redirect-hint svg {
  flex: none;
  margin-top: 1px;
}

.redirect-hint b {
  font-weight: 600;
  color: var(--color-ink);
  word-break: break-all;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.field__label em {
  margin-left: 6px;
  font-style: normal;
  font-size: 9px;
  letter-spacing: 0.16em;
  color: #a9b7ad;
}

.refresh {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.04em;
  color: var(--color-ink-3);
  text-transform: none;
  transition: color var(--dur);
}

.refresh:hover {
  color: var(--color-ink);
}

.pw-toggle {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border: 0;
  background: transparent;
  color: var(--color-ink-3);
  transition: color var(--dur);
}

.pw-toggle:hover {
  color: var(--color-ink);
}

.captcha-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.captcha-input {
  flex: 1;
  min-width: 0;
}

.captcha-box {
  height: 44px;
  border: 1px solid var(--color-line);
  border-radius: 14px;
  background: var(--color-paper-2);
  overflow: hidden;
  display: grid;
  place-items: center;
  padding: 0 2px;
  transition: border-color var(--dur);
}

.captcha-box:hover {
  border-color: var(--color-ink-3);
}

.captcha-box :deep(svg) {
  display: block;
  height: 100%;
  width: auto;
}

.captcha-empty {
  padding: 0 12px;
  font-size: 10px;
  color: var(--color-ink-3);
}

.error {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: -6px 0 0;
  padding: 9px 12px;
  border-radius: 9px;
  background: #fdf1ef;
  color: var(--color-danger);
  font-size: 12px;
  animation: fade 220ms ease both;
}

.submit {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 50px;
  margin-top: 6px;
  border: 0;
  border-radius: 999px;
  background: var(--color-lime);
  color: #16200a;
  font-size: 14px;
  font-weight: 650;
  letter-spacing: 0.01em;
  box-shadow: inset 0 0 0 1px rgba(20, 22, 15, 0.08);
  transition:
    background var(--dur),
    transform var(--dur) var(--ease-out),
    box-shadow var(--dur),
    opacity var(--dur);
}

.submit:hover:not(:disabled) {
  background: var(--color-lime-hi);
  transform: translateY(-1px);
  box-shadow:
    inset 0 0 0 1px rgba(20, 22, 15, 0.08),
    0 10px 24px -14px rgba(100, 150, 0, 0.8);
}

.submit:active:not(:disabled) {
  transform: translateY(0) scale(0.995);
}

.submit:disabled {
  cursor: default;
  opacity: 0.45;
}

.spinner {
  width: 14px;
  height: 14px;
  border: 2px solid rgba(22, 32, 10, 0.25);
  border-top-color: #16200a;
  border-radius: 50%;
  animation: spin 700ms linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.or {
  display: flex;
  align-items: center;
  gap: 14px;
  margin: 24px 0 18px;
  font-size: 10px;
  letter-spacing: 0.18em;
  color: var(--color-ink-3);
}

.or::before,
.or::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--color-line);
}

.demo-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  width: 100%;
  height: 44px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: transparent;
  color: var(--color-ink-2);
  font-size: 13px;
  font-weight: 550;
  transition:
    border-color var(--dur),
    color var(--dur),
    background var(--dur);
}

.demo-btn:hover {
  border-color: var(--color-ink);
  color: var(--color-ink);
  background: var(--color-paper-2);
}

.form-foot {
  margin: 26px 0 0;
  text-align: center;
  font-size: 11px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.form-foot a {
  margin: 0 4px;
  font-weight: 600;
  color: var(--color-lime-deep);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.form-foot span {
  display: block;
  margin-top: 4px;
  font-size: 10px;
  color: #9dab9f;
}

.form-register {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 10px;
  margin: 18px 0 0;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.form-register span {
  color: var(--color-ink-3);
}

.form-register a {
  font-weight: 600;
  color: var(--color-lime-deep);
  text-decoration: underline;
  text-underline-offset: 2px;
}

/* ---------- 移动端 ---------- */
@media (max-width: 900px) {
  .login {
    grid-template-columns: 1fr;
    width: 100%;
    max-width: none;
    min-height: 100dvh;
    margin: 0;
    border-radius: 0;
    background: transparent;
    box-shadow: none;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }

  .art {
    min-height: 236px;
    padding: 20px 22px 20px;
    border-radius: 0 0 32px 32px;
  }

  .art__head {
    margin-bottom: 22px;
  }

  .art__center {
    padding: 0;
  }

  .art__eyebrow {
    margin-bottom: 12px;
    font-size: 9px;
  }

  .art__title {
    font-size: clamp(29px, 8.2vw, 36px);
    line-height: 1.16;
  }

  .art__lede {
    margin-top: 10px;
    max-width: 320px;
    font-size: 12px;
    line-height: 1.65;
  }

  .art__chart,
  .art__caps,
  .art__quote {
    display: none;
  }

  .form-side {
    align-items: flex-start;
    padding: 22px 22px 28px;
    background: transparent;
    backdrop-filter: none;
    -webkit-backdrop-filter: none;
  }

  .form-card {
    max-width: 100%;
  }

  .form-head {
    margin-bottom: 20px;
  }

  .form-title {
    font-size: 27px;
  }

  .form {
    gap: 16px;
  }

  .submit {
    height: 48px;
  }

  .form-foot {
    margin-top: 16px;
    text-align: center;
  }
}
</style>
