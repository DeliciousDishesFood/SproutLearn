<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import Icon from '@/components/Icon.vue'
import { authApi, bindingApi, classesApi } from '@/api'
import type { AuthUser, MyClassItem, QqBindCode } from '@/api/types'
import { session } from '@/lib/session'
import { pad } from '@/lib/format'
import { copyText } from '@/utils/clipboard'
import { toast } from '@/composables/useToast'

const loading = ref(true)
const errorText = ref('')
const user = ref<AuthUser | null>(null)
const classes = ref<MyClassItem[]>([])
const classesError = ref('')

const qqBound = ref(false)
const qqCode = ref<QqBindCode | null>(null)
const qqLoading = ref(false)
const qqChecking = ref(false)
const qqError = ref('')
const unbindOpen = ref(false)
const unbinding = ref(false)
const remaining = ref(0)
const copied = ref(false)

let countdownTimer: number | null = null
let copiedTimer: number | null = null

const initial = computed(() => user.value?.name?.slice(0, 1) ?? '芽')
const roleText = computed(() => (user.value?.role === 'teacher' ? '教师' : '学生'))
const activeClass = computed(
  () =>
    classes.value.find((item) => item.is_active) ??
    classes.value.find((item) => item.class_id === user.value?.class_id) ??
    null,
)
const sortedClasses = computed(() =>
  [...classes.value].sort((left, right) => Number(right.is_active) - Number(left.is_active)),
)
const classesCount = computed(() => user.value?.classes_count ?? classes.value.length)
const levelText = computed(() => (user.value?.level ? `Lv.${user.value.level}` : 'Lv.1'))
const xpText = computed(() => `${user.value?.xp_total ?? 0}`)
const emailText = computed(() => user.value?.email || '未绑定邮箱')
const emailVerified = computed(() => user.value?.email_verified === true)

const codeDigits = computed(() => (qqCode.value?.code ?? '').split(''))
const countdownText = computed(
  () => `${pad(Math.floor(remaining.value / 60))}:${pad(remaining.value % 60)}`,
)
const codeExpired = computed(() => Boolean(qqCode.value) && remaining.value <= 0)

function stopCountdown(): void {
  if (countdownTimer !== null) {
    window.clearInterval(countdownTimer)
    countdownTimer = null
  }
}

function startCountdown(seconds: number): void {
  stopCountdown()
  remaining.value = Math.max(0, seconds)
  countdownTimer = window.setInterval(() => {
    remaining.value = Math.max(0, remaining.value - 1)
    if (remaining.value <= 0) stopCountdown()
  }, 1000)
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40305) return '班级已归档或尚未加入班级'
  if (code === 40401) return '当前账号还没有绑定 QQ'
  if (code === 42901) return '操作太频繁，请稍后再试'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  classesError.value = ''
  try {
    const [meResult, classResult] = await Promise.allSettled([authApi.me(), classesApi.mine()])

    if (meResult.status === 'fulfilled') {
      user.value = meResult.value
      qqBound.value = meResult.value.qq_bound === true
      session.setUser(meResult.value)
    } else {
      errorText.value = messageOf(meResult.reason, '个人信息加载失败')
    }

    if (classResult.status === 'fulfilled') {
      classes.value = classResult.value.list ?? []
    } else {
      classesError.value = messageOf(classResult.reason, '班级列表加载失败')
    }
  } finally {
    loading.value = false
  }
}

async function refreshMe(): Promise<void> {
  qqChecking.value = true
  qqError.value = ''
  try {
    const me = await authApi.me()
    user.value = me
    qqBound.value = me.qq_bound === true
    session.setUser(me)
    if (qqBound.value) toast.success('已检测到 QQ 绑定')
    else toast.info('还没有检测到绑定，先在群内发送绑定码')
  } catch (cause) {
    qqError.value = messageOf(cause, '状态刷新失败')
  } finally {
    qqChecking.value = false
  }
}

async function generateCode(): Promise<void> {
  if (qqLoading.value) return
  qqLoading.value = true
  qqError.value = ''
  try {
    const result = await bindingApi.qqCode()
    qqCode.value = result
    copied.value = false
    startCountdown(result.expires_in ?? 600)
  } catch (cause) {
    qqError.value = messageOf(cause, '绑定码生成失败，请稍后重试')
  } finally {
    qqLoading.value = false
  }
}

async function copyCode(): Promise<void> {
  if (!qqCode.value) return
  if (await copyText(qqCode.value.code)) {
    toast.success('已复制')
    copied.value = true
    if (copiedTimer !== null) window.clearTimeout(copiedTimer)
    copiedTimer = window.setTimeout(() => {
      copied.value = false
    }, 2000)
  } else {
    toast.error('复制失败，请手动选择绑定码')
  }
}

async function unbindQq(): Promise<void> {
  if (unbinding.value) return
  unbinding.value = true
  qqError.value = ''
  try {
    await bindingApi.unbindQq()
    qqBound.value = false
    qqCode.value = null
    unbindOpen.value = false
    if (user.value) user.value = { ...user.value, qq_bound: false }
    toast.success('已解除 QQ 绑定')
  } catch (cause) {
    const code = (cause as { code?: number })?.code
    if (code === 40401) {
      qqBound.value = false
      unbindOpen.value = false
      toast.info('当前账号本来就没有绑定 QQ')
    } else {
      qqError.value = messageOf(cause, '解绑失败，请稍后重试')
    }
  } finally {
    unbinding.value = false
  }
}

onMounted(() => {
  void load()
})

onBeforeUnmount(() => {
  stopCountdown()
  if (copiedTimer !== null) window.clearTimeout(copiedTimer)
})
</script>

<template>
  <div class="page profile">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">PROFILE · 我的</p>
        <h1 class="page-title">
          <template v-if="loading">正在读取你的账号信息…</template>
          <template v-else-if="errorText">账号信息暂时没有加载出来。</template>
          <template v-else>你的学习身份与连接方式。</template>
        </h1>
        <p class="page-sub">
          姓名、学号和班级来自入班记录；QQ 绑定后，机器人会在群里推送待做作业与最近成绩。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink to="/student/growth" class="btn btn--ghost">
          看成长记录
          <Icon name="arrowRight" :size="14" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="profile__skeleton" aria-label="个人信息加载中">
      <div class="profile__sk-hero">
        <span class="profile__sk-avatar" />
        <div class="profile__sk-lines">
          <span class="sk-line" style="width: 26%" />
          <span class="sk-line" style="width: 44%; height: 28px" />
          <span class="sk-line" style="width: 64%" />
        </div>
      </div>
      <div class="profile__sk-grid">
        <div class="profile__sk-panel">
          <span class="sk-line" style="width: 32%" />
          <span v-for="index in 4" :key="index" class="sk-line" style="width: 100%" />
        </div>
        <div class="profile__sk-panel">
          <span class="sk-line" style="width: 38%" />
          <span class="sk-line" style="width: 82%" />
          <span class="sk-line" style="width: 62%" />
        </div>
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">个人信息没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <template v-else-if="user">
      <section class="identity reveal" style="--i: 1" aria-labelledby="identity-title">
        <div class="identity__avatar" aria-hidden="true">{{ initial }}</div>
        <div class="identity__main">
          <p class="identity__kicker">STUDENT PROFILE · 学习身份</p>
          <h2 id="identity-title" class="identity__name">{{ user.name }}</h2>
          <div class="identity__chips">
            <span class="identity__chip">{{ roleText }}</span>
            <span v-if="user.student_no" class="identity__chip mono">学号 {{ user.student_no }}</span>
            <span v-if="activeClass?.class_name" class="identity__chip">
              {{ activeClass.class_name }}
            </span>
          </div>
        </div>
        <div class="identity__stats">
          <div class="identity-stat">
            <b class="mono">{{ levelText }}</b>
            <small>当前等级</small>
          </div>
          <div class="identity-stat">
            <b class="mono">{{ xpText }}</b>
            <small>总 XP</small>
          </div>
          <div class="identity-stat">
            <b class="mono">{{ classesCount }}</b>
            <small>加入班级</small>
          </div>
        </div>
      </section>

      <div class="profile__grid">
        <section class="panel-glass profile__panel reveal" style="--i: 2" aria-labelledby="class-title">
          <div class="profile__panel-head">
            <div>
              <p class="eyebrow">CLASSES · 班级</p>
              <h2 id="class-title" class="profile__panel-title">你正在这些班级里学习。</h2>
            </div>
            <span class="profile__badge">{{ classes.length }} 个</span>
          </div>

          <div v-if="classesError" class="inline-state inline-state--error" role="alert">
            <p>班级列表没有加载出来：{{ classesError }}</p>
            <button type="button" @click="load">重新加载</button>
          </div>

          <div v-else-if="!sortedClasses.length" class="inline-state">
            <span class="inline-state__icon"><Icon name="book" :size="18" /></span>
            <p class="inline-state__title">还没有加入班级</p>
            <p class="inline-state__sub">
              向老师索取入班链接或 6 位邀请码，加入后课程、作业和成绩会出现在你的工作台。
            </p>
          </div>

          <ul v-else class="class-list">
            <li v-for="item in sortedClasses" :key="item.class_id" class="class-row">
              <span class="class-row__icon"><Icon name="book" :size="15" /></span>
              <span class="class-row__main">
                <b>{{ item.course_name || item.class_name || '课程' }}</b>
                <small>
                  {{ item.class_name || '未命名班级' }} · {{ item.teacher_name || '任课教师' }}
                  <template v-if="item.roster_no"> · 学号 {{ item.roster_no }}</template>
                </small>
              </span>
              <span v-if="item.is_active" class="class-row__tag">当前</span>
              <span v-else class="class-row__tag class-row__tag--muted">已加入</span>
            </li>
          </ul>

          <dl class="facts">
            <div class="fact">
              <dt>姓名</dt>
              <dd>{{ user.name }}</dd>
            </div>
            <div class="fact">
              <dt>学号</dt>
              <dd class="mono">{{ user.student_no || '—' }}</dd>
            </div>
            <div class="fact">
              <dt>当前班级</dt>
              <dd>{{ activeClass?.class_name || user.class_name || '—' }}</dd>
            </div>
            <div class="fact">
              <dt>班级码</dt>
              <dd class="mono">{{ user.class_code || activeClass?.class_code || '—' }}</dd>
            </div>
          </dl>
        </section>

        <div class="profile__side">
          <section class="panel-glass profile__panel reveal" style="--i: 3" aria-labelledby="email-title">
            <div class="profile__panel-head">
              <div>
                <p class="eyebrow">SIGN-IN · 登录邮箱</p>
                <h2 id="email-title" class="profile__panel-title">账号的找回凭证。</h2>
              </div>
              <span
                class="profile__badge"
                :class="{ 'is-warn': !emailVerified }"
              >
                {{ emailVerified ? '已验证' : '未验证' }}
              </span>
            </div>
            <p class="email-box mono">{{ emailText }}</p>
            <p class="profile__note">
              <span class="dot" />
              邮箱由服务器脱敏显示，用于登录与找回密码。换绑需要验证当前密码与新邮箱。
            </p>
            <RouterLink
              :to="emailVerified ? '/account/bind-email?mode=rebind' : '/account/bind-email'"
              class="btn btn--ghost btn--sm profile__email-action"
            >
              {{ emailVerified ? '换绑邮箱' : '绑定邮箱' }}
            </RouterLink>
            <p v-if="user.must_bind_email" class="profile__warn">
              <Icon name="alert" :size="14" />
              当前账号还未完成邮箱绑定，请先完成绑定后再使用其他功能。
            </p>
          </section>

          <section class="panel-glass profile__panel reveal" style="--i: 4" aria-labelledby="qq-title">
            <div class="profile__panel-head">
              <div>
                <p class="eyebrow">QQ BOT · 机器人绑定</p>
                <h2 id="qq-title" class="profile__panel-title">
                  {{ qqBound ? 'QQ 已连接。' : '把作业提醒带进 QQ 群。' }}
                </h2>
              </div>
              <span class="profile__badge" :class="qqBound ? 'is-on' : 'is-muted'">
                {{ qqBound ? '已绑定' : '未绑定' }}
              </span>
            </div>

            <div v-if="qqBound" class="qq-bound">
              <span class="qq-bound__icon"><Icon name="check" :size="18" :stroke="2.2" /></span>
              <div class="qq-bound__main">
                <b>QQ 已绑定到当前学生账号</b>
                <p>在班级群里 @小芽 发送「作业」或「成绩」，就能直接收到你的数据。</p>
              </div>
            </div>

            <template v-else>
              <p class="qq-intro">
                生成一枚 8 位一次性绑定码，在班级 QQ 群 @小芽 发送「绑定 绑定码」，机器人会把它绑到你的学号。
              </p>

              <div v-if="qqCode" class="qq-code" :class="{ 'is-expired': codeExpired }">
                <div class="qq-code__digits" aria-label="QQ 绑定码">
                  <span v-for="(digit, index) in codeDigits" :key="index" class="mono">{{ digit }}</span>
                </div>
                <div class="qq-code__meta">
                  <span v-if="codeExpired" class="qq-code__expired">绑定码已过期</span>
                  <span v-else class="mono">剩余 {{ countdownText }}</span>
                  <button type="button" class="qq-copy" @click="copyCode">
                    <Icon :name="copied ? 'check' : 'copy'" :size="12" />
                    {{ copied ? '已复制' : '复制绑定码' }}
                  </button>
                </div>
              </div>

              <ol class="qq-steps">
                <li>打开班级 QQ 群，@小芽 发送「绑定 {{ qqCode?.code || '绑定码' }}」。</li>
                <li>收到「已绑定」回复后，点下方按钮刷新状态。</li>
                <li>绑定码 {{ qqCode ? '10 分钟' : '生成后 10 分钟' }}内有效；重新生成会让旧码立即失效。</li>
              </ol>
            </template>

            <div v-if="qqError" class="inline-state inline-state--error" role="alert">
              <p>{{ qqError }}</p>
            </div>

            <div class="qq-actions">
              <template v-if="qqBound">
                <button
                  v-if="!unbindOpen"
                  type="button"
                  class="qq-danger"
                  @click="unbindOpen = true"
                >
                  解除绑定
                </button>
                <div v-else class="qq-confirm">
                  <p>解绑后，QQ 群里将不再推送你的作业与成绩。确定解绑？</p>
                  <div class="qq-confirm__actions">
                    <button
                      type="button"
                      class="btn btn--ghost btn--sm"
                      :disabled="unbinding"
                      @click="unbindOpen = false"
                    >
                      取消
                    </button>
                    <button
                      type="button"
                      class="qq-danger qq-danger--solid"
                      :disabled="unbinding"
                      @click="unbindQq"
                    >
                      {{ unbinding ? '正在解绑…' : '确认解绑' }}
                    </button>
                  </div>
                </div>
              </template>
              <template v-else>
                <button
                  type="button"
                  class="btn btn--ink btn--sm"
                  :disabled="qqLoading"
                  @click="generateCode"
                >
                  <Icon name="sparkle" :size="14" />
                  {{ qqLoading ? '正在生成…' : qqCode ? '重新生成绑定码' : '生成绑定码' }}
                </button>
                <button
                  type="button"
                  class="btn btn--ghost btn--sm"
                  :disabled="qqChecking"
                  @click="refreshMe"
                >
                  <Icon name="refresh" :size="14" />
                  {{ qqChecking ? '正在检查…' : '我已绑定，刷新状态' }}
                </button>
              </template>
            </div>
          </section>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.profile {
  padding-bottom: 96px;
}

/* ---------- 身份卡 ---------- */
.identity {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 24px 28px;
  padding: 30px 34px;
  border-radius: 30px;
  color: #eef5f0;
  background:
    radial-gradient(110% 130% at 100% 0%, rgba(154, 230, 0, 0.18), transparent 52%),
    linear-gradient(150deg, #111a14 0%, #18241c 55%, #131c16 100%);
  box-shadow: 0 34px 70px -50px rgba(10, 22, 14, 0.7);
}

.identity__avatar {
  display: grid;
  place-items: center;
  width: 82px;
  height: 82px;
  border-radius: 50%;
  background: linear-gradient(145deg, #d9ff8a, #9ae600 52%, #b9f046);
  color: #16200a;
  font-size: 34px;
  font-weight: 650;
  line-height: 1;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 16px 30px -18px rgba(120, 190, 0, 0.9);
}

.identity__kicker {
  margin: 0;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.18em;
  color: rgba(238, 245, 240, 0.5);
}

.identity__name {
  margin: 8px 0 0;
  font-size: clamp(26px, 3vw, 36px);
  font-weight: 650;
  line-height: 1.1;
  letter-spacing: -0.045em;
}

.identity__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.identity__chip {
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(238, 245, 240, 0.08);
  box-shadow: inset 0 0 0 1px rgba(238, 245, 240, 0.1);
  font-size: 10.5px;
  color: rgba(238, 245, 240, 0.78);
}

.identity__stats {
  display: flex;
  gap: 30px;
  padding-left: 30px;
  border-left: 1px solid rgba(238, 245, 240, 0.1);
}

.identity-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.identity-stat b {
  font-size: 24px;
  font-weight: 600;
  line-height: 1;
  color: var(--color-lime);
}

.identity-stat small {
  font-size: 10.5px;
  color: rgba(238, 245, 240, 0.42);
}

/* ---------- 双栏 ---------- */
.profile__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.06fr) minmax(0, 0.94fr);
  gap: 18px;
  margin-top: 20px;
  align-items: start;
}

.profile__side {
  display: flex;
  flex-direction: column;
  gap: 18px;
  min-width: 0;
}

.profile__panel {
  padding: 26px 28px 28px;
  min-width: 0;
}

.profile__panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.profile__panel-title {
  margin: 6px 0 0;
  font-size: 17px;
  font-weight: 650;
  line-height: 1.35;
  letter-spacing: -0.025em;
  color: var(--color-ink);
}

.profile__badge {
  flex: none;
  padding: 4px 9px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
  font-size: 10px;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.profile__badge.is-muted {
  background: rgba(19, 26, 21, 0.04);
  box-shadow: inset 0 0 0 1px var(--color-line);
  color: var(--color-ink-3);
}

.profile__badge.is-warn {
  background: var(--color-warn-wash);
  box-shadow: inset 0 0 0 1px var(--color-warn-line);
  color: var(--color-warn);
}

.profile__badge.is-on {
  background: var(--color-success-wash);
  box-shadow: inset 0 0 0 1px var(--color-success-line);
  color: var(--color-success);
}

/* ---------- 班级 ---------- */
.class-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0 0 22px;
  padding: 0;
  list-style: none;
}

.class-row {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 11px 0;
  border-bottom: 1px solid rgba(19, 26, 21, 0.045);
}

.class-row:last-child {
  border-bottom: 0;
}

.class-row__icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.035);
  color: var(--color-ink-2);
}

.class-row__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.class-row__main b {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--color-ink);
}

.class-row__main small {
  overflow: hidden;
  font-size: 10.5px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.class-row__tag {
  flex: none;
  padding: 3px 8px;
  border-radius: 999px;
  background: var(--color-lime);
  font-size: 9.5px;
  font-weight: 600;
  color: #1b2708;
}

.class-row__tag--muted {
  background: rgba(19, 26, 21, 0.055);
  color: var(--color-ink-3);
}

.facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  margin: 0;
  border-radius: 16px;
  overflow: hidden;
  background: var(--color-line-soft);
}

.fact {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 13px 15px;
  background: rgba(255, 255, 255, 0.72);
}

.fact dt {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.fact dd {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--color-ink);
}

/* ---------- 邮箱 ---------- */
.email-box {
  margin: 0;
  padding: 13px 15px;
  border-radius: 14px;
  background: rgba(19, 26, 21, 0.028);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 13px;
  color: var(--color-ink);
  overflow-wrap: anywhere;
}

.profile__note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 14px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.profile__note .dot {
  flex: none;
  margin-top: 7px;
  background: var(--color-lime);
}

.profile__email-action {
  margin-top: 12px;
}

.profile__warn {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 12px 0 0;
  padding: 10px 12px;
  border-radius: 12px;
  background: var(--color-warn-wash);
  box-shadow: inset 0 0 0 1px var(--color-warn-line);
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-warn);
}

.profile__warn svg {
  flex: none;
  margin-top: 2px;
}

/* ---------- QQ ---------- */
.qq-bound {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px;
  border-radius: 16px;
  background: var(--color-success-wash);
  box-shadow: inset 0 0 0 1px var(--color-success-line);
}

.qq-bound__icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--color-success);
  color: #fff;
}

.qq-bound__main b {
  display: block;
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.qq-bound__main p {
  margin: 4px 0 0;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--color-ink-2);
}

.qq-intro {
  margin: 0;
  font-size: 12px;
  line-height: 1.75;
  color: var(--color-ink-2);
}

.qq-code {
  margin-top: 16px;
  padding: 16px;
  border-radius: 18px;
  background:
    radial-gradient(90% 110% at 100% 0%, rgba(154, 230, 0, 0.14), transparent 60%),
    rgba(19, 26, 21, 0.03);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
}

.qq-code.is-expired {
  background: rgba(19, 26, 21, 0.03);
  box-shadow: inset 0 0 0 1px var(--color-line);
}

.qq-code__digits {
  display: flex;
  gap: 7px;
}

.qq-code__digits span {
  display: grid;
  place-items: center;
  width: 34px;
  height: 42px;
  border-radius: 10px;
  background: #fff;
  box-shadow:
    inset 0 0 0 1px var(--color-line),
    0 4px 10px -8px rgba(19, 26, 21, 0.2);
  font-size: 20px;
  font-weight: 600;
  color: var(--color-ink);
}

.qq-code.is-expired .qq-code__digits span {
  color: var(--color-ink-3);
  opacity: 0.62;
}

.qq-code__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 12px;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.qq-code__expired {
  font-weight: 600;
  color: var(--color-danger);
}

.qq-copy {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.qq-copy:hover {
  text-decoration: underline;
}

.qq-steps {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 14px 0 0;
  padding-left: 18px;
  font-size: 11px;
  line-height: 1.65;
  color: var(--color-ink-3);
}

.qq-steps li::marker {
  color: var(--color-lime-deep);
  font-weight: 600;
}

.qq-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 9px;
  margin-top: 18px;
}

.qq-danger {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 34px;
  padding: 0 14px;
  border-radius: 999px;
  background: transparent;
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.24);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--color-danger);
  transition:
    background var(--dur),
    box-shadow var(--dur);
}

.qq-danger:hover:not(:disabled) {
  background: rgba(180, 35, 24, 0.05);
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.38);
}

.qq-danger:disabled {
  cursor: progress;
  opacity: 0.6;
}

.qq-danger--solid {
  background: var(--color-danger);
  box-shadow: none;
  color: #fff;
}

.qq-danger--solid:hover:not(:disabled) {
  background: #981d13;
  box-shadow: none;
}

.qq-confirm {
  width: 100%;
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(180, 35, 24, 0.045);
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.16);
}

.qq-confirm p {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--color-ink-2);
}

.qq-confirm__actions {
  display: flex;
  gap: 8px;
  margin-top: 10px;
}

/* ---------- 空 / 错误 ---------- */
.inline-state {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  padding: 22px;
  border-radius: 18px;
  background: rgba(19, 26, 21, 0.025);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.inline-state__icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  margin-bottom: 2px;
  border-radius: 50%;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.inline-state__title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.inline-state__sub {
  margin: 0;
  max-width: 44ch;
  font-size: 12px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.inline-state--error {
  color: var(--color-danger);
  background: rgba(180, 35, 24, 0.04);
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.14);
}

.inline-state--error p {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
}

.inline-state--error button {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-danger);
  text-decoration: underline;
}

/* ---------- 骨架 ---------- */
.profile__skeleton {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.profile__sk-hero {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 32px 34px;
  border-radius: 30px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.profile__sk-avatar {
  flex: none;
  width: 82px;
  height: 82px;
  border-radius: 50%;
  background: var(--color-mist);
}

.profile__sk-lines {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 14px;
}

.profile__sk-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.profile__sk-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 28px;
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.46);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 1100px) {
  .profile__grid {
    grid-template-columns: 1fr;
  }

  .identity {
    grid-template-columns: auto minmax(0, 1fr);
  }

  .identity__stats {
    grid-column: 1 / -1;
    padding: 18px 0 0;
    border-top: 1px solid rgba(238, 245, 240, 0.09);
    border-left: 0;
  }
}

@media (max-width: 720px) {
  .identity {
    gap: 18px;
    padding: 24px 20px;
    border-radius: 24px;
  }

  .identity__avatar {
    width: 62px;
    height: 62px;
    font-size: 26px;
  }

  .identity__name {
    font-size: 24px;
  }

  .identity__stats {
    gap: 18px;
  }

  .identity-stat b {
    font-size: 20px;
  }

  .profile__grid {
    gap: 14px;
    margin-top: 16px;
  }

  .profile__panel {
    padding: 22px 18px 24px;
    border-radius: 24px;
  }

  .profile__panel-head {
    flex-direction: column;
    gap: 8px;
  }

  .facts {
    grid-template-columns: 1fr;
  }

  .qq-code__digits {
    gap: 4px;
  }

  .qq-code__digits span {
    width: 100%;
    max-width: 30px;
    height: 38px;
    font-size: 17px;
  }

  .profile__sk-grid {
    grid-template-columns: 1fr;
  }

  .profile__sk-hero {
    padding: 24px 20px;
  }
}
</style>
