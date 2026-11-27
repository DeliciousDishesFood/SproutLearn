<script setup lang="ts">
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Eye, EyeOff, Sprout } from 'lucide-vue-next'
import PublicLayout from '@/layouts/PublicLayout.vue'
import BaseField from '@/components/ui/BaseField.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import AuthCaptcha from '@/components/business/AuthCaptcha.vue'
import GrowthTrack from '@/components/business/GrowthTrack.vue'
import { useAuthStore } from '@/stores/auth'
import { workbenchApi } from '@/api/workbench'
import { isApiError, toUserMessage } from '@/api/client'
import { ERROR_CODE } from '@/utils/constants'
import type { LoginPayload } from '@/api/contract'
import xiaoyaBot from '@/assets/brand/xiaoya-bot.png'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

/** 单一邮箱登录：不区分身份，角色由后端响应决定（D-ITER-21）。 */
const form = reactive({ email: '', password: '' })
const captchaCode = ref('')
const captchaId = ref('')
const captchaRef = ref<InstanceType<typeof AuthCaptcha> | null>(null)
const loading = ref(false)
const errorText = ref('')
const showPassword = ref(false)
const quote = ref<{ text: string; from: string } | null>(null)
const trackStep = ref(0)

/** 登录成功后的默认落点：按后端返回的角色，学生再按是否有课程分流。 */
function homePath(): string {
  if (auth.isTeacher) return '/teacher'
  return auth.student?.class_id ? '/student/courses' : '/student/no-class'
}

/** 登录成功后的落点：强制改密 > 强制绑邮箱 > 原始目标 > 角色首页。 */
function afterLoginTarget(): string {
  const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
  if (auth.user?.must_change_password) return '/account/change-password?forced=1'
  if (auth.user?.must_bind_email) {
    return redirect
      ? `/account/bind-email?redirect=${encodeURIComponent(redirect)}`
      : '/account/bind-email'
  }
  if (redirect.startsWith('/') && !redirect.startsWith('//')) return redirect
  return homePath()
}

function buildPayload(): LoginPayload | null {
  if (!form.email.trim() || !form.password) {
    errorText.value = '请填写邮箱和密码'
    return null
  }
  if (!captchaCode.value.trim()) {
    errorText.value = '请输入图形验证码'
    return null
  }
  return {
    email: form.email.trim().toLowerCase(),
    password: form.password,
    captcha_id: captchaId.value,
    captcha_code: captchaCode.value.trim().toUpperCase(),
  }
}

async function submit(): Promise<void> {
  if (loading.value) return
  errorText.value = ''
  const payload = buildPayload()
  if (!payload) return

  loading.value = true
  try {
    await auth.login(payload)
    await router.replace(afterLoginTarget())
  } catch (error) {
    if (isApiError(error) && error.code === ERROR_CODE.BAD_CREDENTIALS) {
      errorText.value = '账号或密码错误'
    } else {
      errorText.value = toUserMessage(error)
    }
    // 验证码一次性：任何失败都换一张，避免用户被已消费的验证码卡住。
    void captchaRef.value?.refresh()
  } finally {
    loading.value = false
  }
}

let trackTimer = 0

onMounted(async () => {
  // 轨迹只推进一次：完成作答 → 获得讲评，之后停住，不做循环动画。
  if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    trackTimer = window.setTimeout(() => {
      trackStep.value = 1
    }, 1100)
  }

  if (auth.isLoggedIn) {
    await router.replace(afterLoginTarget())
    return
  }
  try {
    const result = await workbenchApi.quote()
    quote.value = { text: result.text, from: result.from }
  } catch {
    // 接口失败就不显示金句，不用本地文案伪装成功。
    quote.value = null
  }
})

onBeforeUnmount(() => window.clearTimeout(trackTimer))
</script>

<template>
  <PublicLayout>
    <main class="gt-login">
      <!-- 左：石墨品牌画布 -->
      <section class="gt-canvas" aria-label="青芽产品介绍">
        <div class="gt-canvas__rules" aria-hidden="true" />
        <div class="gt-canvas__glow" aria-hidden="true" />

        <header class="gt-canvas__head">
          <RouterLink class="gt-brand" to="/">
            <span class="gt-brand__mark" aria-hidden="true"><Sprout :size="15" /></span>
            <span class="gt-brand__text">青芽<em>SproutLearn</em></span>
          </RouterLink>
          <p class="gt-canvas__pitch">让每一次练习，都留下成长的轨迹</p>
        </header>

        <div class="gt-canvas__center">
          <p class="gt-canvas__eyebrow">Growth Track · 学习轨迹</p>
          <div class="gt-canvas__track">
            <img
              class="gt-canvas__xiaoya"
              :src="xiaoyaBot"
              alt="小芽形象"
              width="56"
              height="56"
            />
            <GrowthTrack :active="trackStep" />
          </div>
        </div>

        <ul class="gt-caps">
          <li><b>自动保存</b><span>切换题目不丢失答案</span></li>
          <li><b>讲评有依据</b><span>区分官方解析与 AI 生成内容</span></li>
          <li><b>成长记录</b><span>作答结果回流学习记录</span></li>
        </ul>

        <p v-if="quote" class="gt-quote">“{{ quote.text }}”<span>{{ quote.from }}</span></p>
      </section>

      <!-- 右：冷灰舞台上的紧凑登录卡 -->
      <section class="gt-side">
        <form class="gt-card" novalidate @submit.prevent="submit">
          <p class="gt-eyebrow">SIGN IN · 账号登录</p>
          <h1 class="gt-title">登录青芽</h1>
          <p class="gt-sub">继续你的学习轨迹。</p>

          <div class="gt-fields">
            <BaseField label="邮箱">
              <input
                v-model="form.email"
                type="email"
                autocomplete="username"
                placeholder="name@example.com"
                @input="errorText = ''"
              />
            </BaseField>
            <BaseField label="密码">
              <span class="gt-pw">
                <input
                  v-model="form.password"
                  :type="showPassword ? 'text' : 'password'"
                  autocomplete="current-password"
                  placeholder="登录密码"
                  @input="errorText = ''"
                />
                <button
                  class="gt-pw__toggle"
                  type="button"
                  :aria-label="showPassword ? '隐藏密码' : '显示密码'"
                  :aria-pressed="showPassword"
                  @click="showPassword = !showPassword"
                >
                  <EyeOff v-if="showPassword" :size="15" aria-hidden="true" />
                  <Eye v-else :size="15" aria-hidden="true" />
                </button>
              </span>
            </BaseField>
            <BaseField label="图形验证码" hint="看不清可点击图片刷新">
              <AuthCaptcha
                ref="captchaRef"
                v-model="captchaCode"
                @update:captcha-id="captchaId = $event"
              />
            </BaseField>
          </div>

          <p v-if="errorText" class="form-error" role="alert">{{ errorText }}</p>

          <BaseButton class="gt-submit" variant="primary" block type="submit" :loading="loading">
            进入青芽
          </BaseButton>

          <div class="gt-links">
            <RouterLink class="login-link" to="/register/student">学生注册</RouterLink>
            <span class="gt-links__sep" aria-hidden="true" />
            <RouterLink class="login-link" to="/register/teacher">教师注册</RouterLink>
            <span class="gt-links__sep" aria-hidden="true" />
            <RouterLink class="login-link" to="/student/join">邀请码入班</RouterLink>
          </div>
          <p class="gt-foot">使用邮箱登录；忘记密码请联系老师。</p>
        </form>
      </section>
    </main>
  </PublicLayout>
</template>

<style scoped>
.gt-login {
  display: grid;
  grid-template-columns: minmax(0, 1.32fr) minmax(420px, 0.92fr);
  min-height: 100dvh;
  padding: 14px;
  background: var(--stage-cool);
}

/* ── 左侧品牌画布 ────────────────────────────────────────── */
.gt-canvas {
  position: relative;
  isolation: isolate;
  display: flex;
  flex-direction: column;
  min-height: calc(100dvh - 28px);
  padding: 32px 36px 24px;
  border-radius: 26px;
  background: var(--graphite);
  color: var(--graphite-ink);
  box-shadow: inset 0 0 0 1px var(--graphite-line);
  overflow: hidden;
}

.gt-canvas__rules {
  position: absolute;
  inset: 0;
  z-index: -1;
  background: repeating-linear-gradient(
    90deg,
    rgba(255, 255, 255, 0.055) 0 1px,
    transparent 1px 84px
  );
  mask-image: linear-gradient(180deg, transparent, #000 18%, #000 82%, transparent);
}

.gt-canvas__glow {
  position: absolute;
  inset: 0;
  z-index: -1;
  background:
    radial-gradient(46% 42% at 58% 46%, rgba(154, 230, 0, 0.14), transparent 72%),
    radial-gradient(52% 46% at 96% 96%, rgba(154, 230, 0, 0.05), transparent 70%);
}

.gt-canvas__head {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.gt-brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  width: fit-content;
}

.gt-brand__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.08);
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.14);
  color: var(--lime);
}

.gt-brand__text {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  color: var(--graphite-ink);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.01em;
}

.gt-brand__text em {
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10.5px;
  font-style: normal;
  font-weight: 500;
  letter-spacing: 0.06em;
  opacity: 0.55;
}

.gt-canvas__pitch {
  margin: 0;
  color: var(--graphite-ink-2);
  font-size: 12.5px;
  letter-spacing: 0.01em;
}

.gt-canvas__center {
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 16px;
  padding: 26px 0 20px;
}

.gt-canvas__eyebrow {
  margin: 0;
  color: var(--graphite-ink-3);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.gt-canvas__track {
  position: relative;
  padding-top: 10px;
}

.gt-canvas__xiaoya {
  position: absolute;
  top: -18px;
  right: 0;
  width: 56px;
  height: 56px;
  border-radius: 999px;
  box-shadow:
    0 0 0 1px rgba(154, 230, 0, 0.3),
    0 10px 22px rgba(0, 0, 0, 0.45);
  z-index: 2;
}

.gt-caps {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin: 0;
  padding: 16px 0 0;
  border-top: 1px solid var(--graphite-line);
  list-style: none;
}

.gt-caps b {
  display: block;
  color: var(--graphite-ink);
  font-size: 12.5px;
  font-weight: 600;
}

.gt-caps span {
  display: block;
  margin-top: 3px;
  color: var(--graphite-ink-3);
  font-size: 11px;
  line-height: 1.5;
}

.gt-quote {
  margin: 16px 0 0;
  color: var(--graphite-ink-3);
  font-size: 10.5px;
  letter-spacing: 0.02em;
}

.gt-quote span {
  margin-left: 8px;
  opacity: 0.72;
}

/* ── 右侧登录区 ──────────────────────────────────────────── */
.gt-side {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 30px clamp(20px, 3vw, 52px);
}

.gt-card {
  width: 100%;
  max-width: 392px;
  padding: 28px 28px 22px;
  border: 1px solid var(--line-cool);
  border-radius: 20px;
  background: var(--surface);
  box-shadow: 0 2px 4px rgba(11, 20, 15, 0.04), 0 24px 56px rgba(11, 20, 15, 0.1);
}

.gt-eyebrow {
  margin: 0;
  color: var(--text-3);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.gt-title {
  margin: 8px 0 0;
  font-size: 25px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.2;
}

.gt-sub {
  margin: 4px 0 0;
  color: var(--stage-ink-2);
  font-size: 12.5px;
}

/* 字段区：单一邮箱表单，无需身份/方式切换。 */
.gt-fields {
  display: flex;
  flex-direction: column;
  gap: 13px;
  margin-top: 18px;
}

.gt-card :deep(.field > span:first-child) {
  color: var(--stage-ink-2);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.gt-card :deep(.field input) {
  height: 46px;
  border-color: var(--line-cool);
  background: var(--surface);
}

.gt-card :deep(.field input:focus) {
  border-color: var(--text);
  box-shadow: var(--focus-halo);
  outline: none;
}

.gt-pw {
  position: relative;
  display: block;
}
.gt-pw input {
  width: 100%;
  padding-right: 42px;
}

.gt-pw__toggle {
  position: absolute;
  top: 50%;
  right: 5px;
  transform: translateY(-50%);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--text-3);
  cursor: pointer;
}

.gt-pw__toggle:hover {
  background: var(--surface-alt);
  color: var(--text);
}

.gt-submit {
  width: 100%;
  height: 48px;
  margin-top: 18px;
  border-radius: 999px;
  font-size: 14.5px;
}

.gt-links {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-top: 14px;
}

.gt-links__sep {
  width: 1px;
  height: 11px;
  background: var(--line-cool);
}

.gt-foot {
  margin: 14px 0 0;
  padding-top: 12px;
  border-top: 1px dashed var(--line-cool);
  color: var(--stage-ink-2);
  font-size: 11px;
  text-align: center;
}

@media (max-width: 1180px) {
  .gt-login {
    grid-template-columns: minmax(0, 1fr) minmax(400px, 0.85fr);
  }

  .gt-canvas__xiaoya {
    width: 48px;
    height: 48px;
    top: -14px;
  }
}

/* ── 窄屏：紧凑品牌头部 + 完整登录表单同屏 ───────────────── */
@media (max-width: 900px) {
  .gt-login {
    grid-template-columns: minmax(0, 1fr);
    padding: 0;
    background: var(--surface);
  }

  .gt-canvas {
    min-height: 0;
    max-height: 180px;
    padding: 14px 18px 16px;
    border-radius: 0;
  }

  /* 移动端首屏：隐藏装饰轨迹，保证表单首字段可见。 */
  .gt-canvas__center {
    display: none;
  }

  .gt-caps,
  .gt-quote,
  .gt-canvas__xiaoya {
    display: none;
  }

  .gt-canvas__pitch {
    font-size: 12px;
  }

  .gt-side {
    justify-content: flex-start;
    padding: 14px 20px calc(24px + env(safe-area-inset-bottom));
  }

  .gt-card {
    max-width: 420px;
    padding: 0;
    border: 0;
    box-shadow: none;
    background: transparent;
  }

  .gt-title {
    font-size: 23px;
  }
}
</style>
