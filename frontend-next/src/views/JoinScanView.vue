<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { authApi, classesApi } from '@/api'
import type { EnrollResult } from '@/api/types'
import { session } from '@/lib/session'

const route = useRoute()
const router = useRouter()

const booting = ref(true)
const submitting = ref(false)
const errorText = ref('')
const canRetry = ref(true)
const result = ref<EnrollResult | null>(null)

const token = computed(() => {
  const raw = route.query.token
  return typeof raw === 'string' ? raw.trim() : ''
})
const isLoggedIn = computed(() => session.isLoggedIn.value)
const user = computed(() => session.user.value)
const isStudent = computed(() => user.value?.role === 'student')
const isTeacher = computed(() => user.value?.role === 'teacher')
const initial = computed(() => user.value?.name?.slice(0, 1) ?? '芽')
const loginHref = computed(() => `/login?redirect=${encodeURIComponent(route.fullPath)}`)
const currentClass = computed(() => user.value?.class_name || '')

const joinedClass = computed(() => result.value?.enrollment ?? null)
const successTitle = computed(() => {
  if (!joinedClass.value) return '已加入班级'
  if (result.value?.already) return `你已经在《${joinedClass.value.class_name || '这个班级'}》里了`
  return `已加入《${joinedClass.value.class_name || '这个班级'}》`
})
const successSub = computed(() => {
  if (result.value?.already) return '这个账号已经加入该班级，无需重复操作。'
  if (result.value?.activated) return '已把这个班级设为当前学习空间，课程和作业会按新班级加载。'
  return '你原来的学习空间保持不变，可以在“我的课程”里切换班级。'
})

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  switch (code) {
    case 40917:
      canRetry.value = false
      return '二维码已失效，请让老师重新生成入班二维码后再扫'
    case 40305:
      canRetry.value = false
      return '这个班级已归档，暂停加入'
    case 40001:
      canRetry.value = false
      return '邀请参数不完整，请重新扫描老师发的二维码'
    case 40302:
      canRetry.value = false
      return '当前账号无权加入这个班级，请确认登录的是学生账号'
    case 42901:
      return '入班操作过于频繁，请稍后再试'
    case -1:
      return '暂时连不上服务器，请确认后端已启动'
    default:
      return cause instanceof Error && cause.message ? cause.message : fallback
  }
}

async function confirmJoin(): Promise<void> {
  if (!token.value || submitting.value) return
  submitting.value = true
  errorText.value = ''
  canRetry.value = true
  try {
    result.value = await classesApi.enrollQr({ token: token.value, confirm: true })
    try {
      const me = await authApi.me()
      session.setUser(me)
    } catch {
      // 入班已成功；会话刷新失败不推翻结果，页面仍展示后端返回值。
    }
  } catch (cause) {
    errorText.value = messageOf(cause, '加入班级失败，请稍后重试')
  } finally {
    submitting.value = false
  }
}

function switchAccount(): void {
  session.logout()
  void router.replace(loginHref.value)
}

function goHome(): void {
  void router.replace(isTeacher.value ? '/teacher' : isStudent.value ? '/student' : '/login')
}

onMounted(async () => {
  try {
    if (session.state.token && !session.state.restored) await session.restore()
  } finally {
    booting.value = false
  }
})
</script>

<template>
  <div class="scan">
    <span class="scan__orb scan__orb--a" aria-hidden="true" />
    <span class="scan__orb scan__orb--b" aria-hidden="true" />

    <main class="scan__card">
      <header class="scan__brand">
        <RouterLink to="/" class="scan__brand-link" aria-label="青芽首页">
          <span class="scan__brand-orb"><Icon name="leaf" :size="16" :stroke="2" /></span>
          <span class="scan__brand-text">
            <b>青芽</b>
            <small>SproutLearn</small>
          </span>
        </RouterLink>
        <span class="scan__tag">INVITE · 扫码入班</span>
      </header>

      <div v-if="booting" class="scan__body" aria-label="正在确认登录状态">
        <span class="scan__mark is-loading"><Icon name="refresh" :size="24" /></span>
        <h1 class="scan__title">正在确认登录状态…</h1>
        <p class="scan__sub">马上就好。</p>
        <div class="scan__sk">
          <span class="sk-line" style="width: 100%" />
          <span class="sk-line" style="width: 66%" />
        </div>
      </div>

      <div v-else-if="!token" class="scan__body">
        <span class="scan__mark is-warn"><Icon name="alert" :size="24" /></span>
        <h1 class="scan__title">这个入班链接缺少令牌</h1>
        <p class="scan__sub">
          链接里没有可用的邀请令牌。请重新扫描老师提供的二维码，或让老师重新生成入班链接。
        </p>
        <div class="scan__actions">
          <RouterLink v-if="isLoggedIn" to="/student/courses" class="btn btn--ink">
            我的课程
            <Icon name="arrowRight" :size="14" />
          </RouterLink>
          <RouterLink v-else :to="loginHref" class="btn btn--ink">
            去登录
            <Icon name="arrowRight" :size="14" />
          </RouterLink>
          <button type="button" class="btn btn--ghost" @click="goHome">回首页</button>
        </div>
      </div>

      <div v-else-if="!isLoggedIn" class="scan__body">
        <span class="scan__mark"><Icon name="mail" :size="24" /></span>
        <h1 class="scan__title">老师邀请你加入班级</h1>
        <p class="scan__sub">
          邀请令牌已经就绪。先登录你的学生账号，确认后才会写入班级关系；登录本身不会加入任何班级。
        </p>
        <div class="scan__token">
          <span class="scan__token-dot" />
          邀请令牌已就绪
        </div>
        <div class="scan__actions">
          <RouterLink :to="loginHref" class="btn btn--primary">
            登录并继续
            <Icon name="arrowRight" :size="14" />
          </RouterLink>
          <button type="button" class="btn btn--ghost" @click="goHome">先回首页</button>
        </div>
        <p class="scan__fine">还没有账号？请联系老师，或使用老师提供的注册方式。</p>
      </div>

      <div v-else-if="isTeacher" class="scan__body">
        <span class="scan__mark is-warn"><Icon name="user" :size="24" /></span>
        <h1 class="scan__title">当前登录的是教师账号</h1>
        <p class="scan__sub">
          扫码入班只面向学生账号。请退出后换成学生账号打开这个链接，教师账号不会因此加入班级。
        </p>
        <div class="scan__account">
          <span class="scan__avatar">{{ initial }}</span>
          <span class="scan__account-main">
            <b>{{ user?.name }}</b>
            <small>教师账号</small>
          </span>
        </div>
        <div class="scan__actions">
          <button type="button" class="btn btn--primary" @click="switchAccount">
            <Icon name="logout" :size="14" />
            换学生账号
          </button>
          <RouterLink to="/teacher" class="btn btn--ghost">回教师工作台</RouterLink>
        </div>
      </div>

      <div v-else-if="result && joinedClass" class="scan__body">
        <span class="scan__mark is-success"><Icon name="check" :size="26" :stroke="2.2" /></span>
        <h1 class="scan__title">{{ successTitle }}</h1>
        <p class="scan__sub">{{ successSub }}</p>

        <dl class="scan__facts">
          <div class="scan__fact">
            <dt>班级</dt>
            <dd>{{ joinedClass.class_name || '未命名班级' }}</dd>
          </div>
          <div class="scan__fact">
            <dt>班级码</dt>
            <dd class="mono">{{ joinedClass.class_code || '—' }}</dd>
          </div>
          <div class="scan__fact">
            <dt>学号</dt>
            <dd class="mono">{{ joinedClass.roster_no || user?.student_no || '—' }}</dd>
          </div>
          <div class="scan__fact">
            <dt>状态</dt>
            <dd>{{ result.already ? '已在该班级' : result.activated ? '已激活' : '已加入' }}</dd>
          </div>
        </dl>

        <div class="scan__actions">
          <RouterLink :to="`/student/courses/${joinedClass.class_id}`" class="btn btn--primary">
            进入课程
            <Icon name="arrowRight" :size="14" />
          </RouterLink>
          <RouterLink to="/student" class="btn btn--ghost">回工作台</RouterLink>
        </div>
      </div>

      <div v-else class="scan__body">
        <span class="scan__mark"><Icon name="mail" :size="24" /></span>
        <h1 class="scan__title">确认加入这个班级？</h1>
        <p class="scan__sub">
          确认后会把你的账号加入老师指定的班级。若你还没有当前学习空间，这个班级会自动成为当前班级。
        </p>

        <div class="scan__account">
          <span class="scan__avatar">{{ initial }}</span>
          <span class="scan__account-main">
            <b>{{ user?.name }}</b>
            <small>
              学生{{ user?.student_no ? ` · 学号 ${user.student_no}` : '' }}
              <template v-if="currentClass"> · 当前班级 {{ currentClass }}</template>
              <template v-else> · 尚未激活班级</template>
            </small>
          </span>
          <button type="button" class="scan__switch" @click="switchAccount">换个账号</button>
        </div>

        <div v-if="currentClass" class="scan__note">
          <span class="dot" />
          你已有当前班级《{{ currentClass }}》，加入后可在“我的课程”里切换。
        </div>

        <div v-if="errorText" class="scan__error" role="alert">
          <Icon name="alert" :size="15" />
          <div>
            <p>{{ errorText }}</p>
            <button v-if="canRetry" type="button" class="scan__retry" @click="confirmJoin">
              重试
            </button>
          </div>
        </div>

        <div class="scan__actions">
          <button
            type="button"
            class="btn btn--primary scan__confirm"
            :disabled="submitting"
            @click="confirmJoin"
          >
            {{ submitting ? '正在加入…' : '确认加入班级' }}
            <Icon v-if="!submitting" name="arrowRight" :size="14" />
          </button>
          <button type="button" class="btn btn--ghost" :disabled="submitting" @click="goHome">
            稍后再说
          </button>
        </div>
        <p class="scan__fine">
          确认后由后端校验令牌有效性、班级状态和重复入班；页面不会改写令牌或默认确认。
        </p>
      </div>
    </main>
  </div>
</template>

<style scoped>
.scan {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 100dvh;
  overflow: hidden;
  padding: 42px 20px;
  background:
    radial-gradient(60% 50% at 12% 0%, rgba(154, 230, 0, 0.16), transparent 62%),
    radial-gradient(55% 55% at 92% 92%, rgba(84, 150, 255, 0.09), transparent 60%),
    var(--color-paper);
}

.scan__orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(4px);
  pointer-events: none;
}

.scan__orb--a {
  width: 280px;
  height: 280px;
  top: -110px;
  right: -70px;
  background: radial-gradient(circle at 35% 35%, rgba(154, 230, 0, 0.22), transparent 68%);
}

.scan__orb--b {
  width: 240px;
  height: 240px;
  bottom: -100px;
  left: -80px;
  background: radial-gradient(circle at 60% 60%, rgba(120, 170, 255, 0.14), transparent 70%);
}

.scan__card {
  position: relative;
  width: min(478px, 100%);
  padding: 28px 32px 30px;
  border-radius: 30px;
  background:
    radial-gradient(120% 90% at 100% 0%, rgba(255, 255, 255, 0.7), transparent 58%),
    linear-gradient(165deg, rgba(255, 255, 255, 0.9), rgba(255, 255, 255, 0.68));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 1px 0 rgba(255, 255, 255, 0.95),
    0 42px 90px -54px rgba(18, 38, 26, 0.5);
  backdrop-filter: blur(24px) saturate(1.08);
  -webkit-backdrop-filter: blur(24px) saturate(1.08);
}

.scan__brand {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding-bottom: 22px;
  border-bottom: 1px solid var(--color-line-soft);
}

.scan__brand-link {
  display: inline-flex;
  align-items: center;
  gap: 9px;
}

.scan__brand-orb {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  background: linear-gradient(145deg, #c9f86c, #9ae600 52%, #b9f046);
  color: #14210a;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 8px 16px -10px rgba(110, 170, 0, 0.8);
}

.scan__brand-text {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.scan__brand-text b {
  font-size: 15px;
  font-weight: 650;
  letter-spacing: -0.03em;
  line-height: 1.2;
}

.scan__brand-text small {
  font-size: 8px;
  font-weight: 600;
  letter-spacing: 0.16em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.scan__tag {
  flex: none;
  padding: 4px 9px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
  font-size: 9px;
  font-weight: 650;
  letter-spacing: 0.1em;
  color: var(--color-lime-deep);
}

.scan__body {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  padding-top: 28px;
}

.scan__mark {
  display: grid;
  place-items: center;
  width: 54px;
  height: 54px;
  margin-bottom: 18px;
  border-radius: 50%;
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
  color: var(--color-lime-deep);
}

.scan__mark.is-loading svg {
  animation: spin 1.2s linear infinite;
}

.scan__mark.is-warn {
  background: var(--color-warn-wash);
  box-shadow: inset 0 0 0 1px var(--color-warn-line);
  color: var(--color-warn);
}

.scan__mark.is-success {
  background: var(--color-success);
  box-shadow: 0 10px 24px -12px rgba(31, 122, 58, 0.6);
  color: #fff;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.scan__title {
  margin: 0;
  font-size: clamp(23px, 3vw, 28px);
  font-weight: 650;
  line-height: 1.2;
  letter-spacing: -0.04em;
  color: var(--color-ink);
}

.scan__sub {
  margin: 12px 0 0;
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--color-ink-2);
}

.scan__token {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin-top: 18px;
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.035);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 10.5px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.scan__token .mono {
  color: var(--color-ink-3);
  font-weight: 500;
}

.scan__token-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--color-lime-deep);
}

.scan__account {
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  margin-top: 20px;
  padding: 12px 14px;
  border-radius: 16px;
  background: rgba(19, 26, 21, 0.03);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.scan__avatar {
  display: grid;
  place-items: center;
  flex: none;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: linear-gradient(145deg, #d9ff8a, #9ae600 52%, #b9f046);
  color: #16200a;
  font-size: 16px;
  font-weight: 650;
}

.scan__account-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.scan__account-main b {
  font-size: 13px;
  font-weight: 650;
  color: var(--color-ink);
}

.scan__account-main small {
  overflow: hidden;
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
}

.scan__switch {
  flex: none;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--color-ink-3);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.scan__switch:hover {
  color: var(--color-ink);
}

.scan__note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin-top: 14px;
  font-size: 11px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.scan__note .dot {
  flex: none;
  margin-top: 6px;
  background: var(--color-lime);
}

.scan__error {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  width: 100%;
  margin-top: 16px;
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(180, 35, 24, 0.05);
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.16);
  color: var(--color-danger);
}

.scan__error svg {
  flex: none;
  margin-top: 2px;
}

.scan__error p {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.7;
}

.scan__retry {
  margin-top: 5px;
  font-size: 11.5px;
  font-weight: 650;
  color: var(--color-danger);
  text-decoration: underline;
}

.scan__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 9px;
  width: 100%;
  margin-top: 22px;
}

.scan__confirm {
  flex: 1;
  min-width: 170px;
}

.scan__fine {
  margin: 16px 0 0;
  font-size: 10px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.scan__facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  width: 100%;
  margin: 20px 0 0;
  border-radius: 16px;
  overflow: hidden;
  background: var(--color-line-soft);
}

.scan__fact {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 12px 14px;
  background: rgba(255, 255, 255, 0.78);
}

.scan__fact dt {
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.scan__fact dd {
  margin: 0;
  overflow: hidden;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.scan__sk {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: 100%;
  margin-top: 20px;
}

@media (max-width: 560px) {
  .scan {
    padding: 24px 14px;
  }

  .scan__card {
    padding: 22px 20px 24px;
    border-radius: 24px;
  }

  .scan__body {
    padding-top: 22px;
  }

  .scan__title {
    font-size: 22px;
  }

  .scan__actions {
    flex-direction: column;
  }

  .scan__actions .btn,
  .scan__actions .scan__confirm {
    width: 100%;
  }
}
</style>
