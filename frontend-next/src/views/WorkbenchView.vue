<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import Sparkline from '@/components/Sparkline.vue'
import AssistantDock from '@/components/AssistantDock.vue'
import TodayTodos from '@/components/TodayTodos.vue'
import CalendarPanel from '@/components/CalendarPanel.vue'
import TrendChart from '@/components/TrendChart.vue'
import { attemptsApi, classesApi, workbenchApi } from '@/api'
import type {
  ActivityDay,
  AttemptListItem,
  PaperListItem,
  PendingPaper,
  RecentAttempt,
  StudentWorkbench,
} from '@/api/types'
import { session } from '@/lib/session'
import {
  dateKey,
  dayOffset,
  dueClock,
  dueLabel,
  remainingLabel,
  startOfToday,
  type CalendarEvent,
} from '@/lib/dashboard'
import { useCountUp } from '@/lib/useCountUp'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const errorText = ref('')
const data = ref<StudentWorkbench | null>(null)
const activity = ref<ActivityDay[]>([])
const paperList = ref<PaperListItem[]>([])
const myAttempts = ref<AttemptListItem[]>([])
const calendarLoading = ref(true)
const calendarError = ref('')
const trendLoading = ref(true)
const trendError = ref('')

const assistantOpen = ref(false)
const prefill = ref('')
let requestSeq = 0

const classId = computed(() => data.value?.student.class_id ?? session.activeClassId.value ?? null)

/** 姓名：三字名取后两字，其余原样。 */
const displayName = computed(() => {
  const name = session.user.value?.name ?? data.value?.student.name ?? '同学'
  return name.length === 3 ? name.slice(1) : name
})

const dateLabel = computed(() => {
  const date = new Date()
  const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][date.getDay()]
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日 · ${week}`
})

const greetingWord = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 11) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const pending = computed<PendingPaper[]>(
  () => data.value?.pending ?? data.value?.pending_papers ?? [],
)
const primary = computed<PendingPaper | null>(() => pending.value[0] ?? null)
const secondary = computed<PendingPaper[]>(() => pending.value.slice(1, 3))
const recent = computed<RecentAttempt[]>(
  () => data.value?.recent ?? data.value?.recent_scores ?? [],
)
const level = computed(
  () =>
    data.value?.level ?? {
      level: 1,
      title: '新芽',
      min_xp: 0,
      next_level: null,
      next_min_xp: null,
      xp_to_next: null,
      progress_pct: 0,
    },
)
const streak = computed(() => data.value?.streak_days ?? 0)

const { value: todayXp, run: runTodayXp } = useCountUp(() => data.value?.today_xp ?? 0)

function paperHref(paper: PendingPaper): string {
  return classId.value
    ? `/student/courses/${classId.value}/homework?paper=${paper.id}`
    : '/student/courses'
}

const primaryUrgent = computed(() => {
  const due = primary.value?.due_at
  if (!due) return false
  const diff = new Date(due).getTime() - Date.now()
  return diff > 0 && diff < 12 * 3600000
})

/* ---------- 学习趋势（近 7 天） ---------- */
interface TrendPoint {
  date: string
  label: string
  answers: number
  score: number | null
}

const activityMap = computed(
  () => new Map(activity.value.map((day) => [day.date, Math.max(0, day.answers ?? 0)])),
)

/** 当前班试卷 id：/attempts/mine 可能跨班，得分率只统计当前班试卷。 */
const currentPaperIds = computed(() => new Set(paperList.value.map((paper) => paper.id)))

/** 按提交日期聚合得分率；只统计当前班、有满分的真实作答。 */
const scoreMap = computed(() => {
  const map = new Map<string, { score: number; full: number; count: number }>()
  const ids = currentPaperIds.value
  for (const attempt of myAttempts.value) {
    if (!attempt.submitted_at || attempt.full_score <= 0) continue
    if (ids.size && !ids.has(attempt.paper_id)) continue
    const key = dateKey(new Date(attempt.submitted_at))
    const row = map.get(key) ?? { score: 0, full: 0, count: 0 }
    row.score += attempt.total_score
    row.full += attempt.full_score
    row.count += 1
    map.set(key, row)
  }
  return map
})

const trendPoints = computed<TrendPoint[]>(() => {
  const today = startOfToday()
  const weekday = ['日', '一', '二', '三', '四', '五', '六']
  return Array.from({ length: 7 }, (_, index) => {
    const date = new Date(today)
    date.setDate(date.getDate() - (6 - index))
    const key = dateKey(date)
    const scoreRow = scoreMap.value.get(key)
    return {
      date: key,
      label: index === 6 ? '今天' : `周${weekday[date.getDay()]}`,
      answers: activityMap.value.get(key) ?? 0,
      score: scoreRow && scoreRow.full > 0 ? (scoreRow.score / scoreRow.full) * 100 : null,
    }
  })
})

const weekTotal = computed(() => trendPoints.value.reduce((sum, point) => sum + point.answers, 0))

const avgScore = computed(() => {
  const valid = recent.value.filter((item) => item.full_score > 0)
  if (!valid.length) return null
  return Math.round(
    (valid.reduce((sum, item) => sum + item.total_score / item.full_score, 0) / valid.length) * 100,
  )
})

const scoreSeries = computed(() =>
  [...myAttempts.value]
    .filter((item) => item.submitted_at && item.full_score > 0)
    .sort((a, b) => String(a.submitted_at).localeCompare(String(b.submitted_at)))
    .slice(-8)
    .map((item) => Math.round((item.total_score / item.full_score) * 100)),
)

/* ---------- 日历事件 ---------- */
const calendarEvents = computed<CalendarEvent[]>(() => {
  const events: CalendarEvent[] = []
  for (const paper of paperList.value) {
    // 月历截止日只认 /classes/{cid}/papers 的 due_at_utc，不从 pending 的无时区字段推断。
    if (!paper.due_at_utc) continue
    const date = new Date(paper.due_at_utc)
    if (Number.isNaN(date.getTime())) continue
    events.push({
      id: `paper-${paper.id}`,
      date: dateKey(date),
      label: paper.title,
      meta: dueClock(paper.due_at_utc),
      kind: 'due',
    })
  }
  for (const day of activity.value) {
    if ((day.answers ?? 0) <= 0) continue
    events.push({
      id: `practice-${day.date}`,
      date: day.date,
      label: `${day.answers} 题`,
      meta: day.xp ? `+${day.xp} XP` : '',
      kind: 'practice',
    })
  }
  return events
})

function formatScoreDate(iso: string | null): string {
  if (!iso) return '—'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '—'
  const offset = dayOffset(iso)
  if (offset === 0) return '今天'
  if (offset === -1) return '昨天'
  if (offset > -7) return `${-offset} 天前`
  return `${date.getMonth() + 1}/${date.getDate()}`
}

function deltaOf(index: number): number | null {
  const current = recent.value[index]
  const previous = recent.value[index + 1]
  if (!current || !previous || previous.full_score === 0) return null
  return Math.round(
    (current.total_score / current.full_score - previous.total_score / previous.full_score) * 100,
  )
}

function scoreOf(item: RecentAttempt): number {
  return item.full_score > 0 ? Math.round((item.total_score / item.full_score) * 100) : 0
}

/* ---------- 数据加载 ---------- */
function validWorkbench(value: StudentWorkbench): boolean {
  return Boolean(value && value.student)
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不是当前激活班，请先切换班级'
  if (code === 40305 || code === 40916) return '还没有可用的班级，请先加入班级'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  const seq = ++requestSeq
  loading.value = true
  errorText.value = ''
  calendarLoading.value = true
  trendLoading.value = true
  calendarError.value = ''
  trendError.value = ''

  let result: StudentWorkbench
  try {
    result = await workbenchApi.student()
    if (seq !== requestSeq) return
    if (!validWorkbench(result)) throw new Error('工作台数据格式不正确')
  } catch (cause) {
    if (seq !== requestSeq) return
    data.value = null
    activity.value = []
    paperList.value = []
    myAttempts.value = []
    errorText.value = messageOf(cause, '工作台加载失败')
    loading.value = false
    calendarLoading.value = false
    trendLoading.value = false
    calendarError.value = errorText.value
    trendError.value = errorText.value
    return
  }

  data.value = result
  activity.value = Array.isArray(result.activity) ? result.activity : []
  loading.value = false
  runTodayXp()

  const cid = result.student.class_id ?? session.activeClassId.value ?? null
  const [papers, attempts] = await Promise.allSettled([
    cid ? classesApi.papers(cid, 100) : Promise.resolve({ total: 0, page: 1, page_size: 100, list: [] }),
    attemptsApi.mine({ page: 1, page_size: 50 }),
  ])
  if (seq !== requestSeq) return

  if (papers.status === 'fulfilled') {
    paperList.value = papers.value.list ?? []
  } else {
    paperList.value = []
    calendarError.value = messageOf(papers.reason, '截止日加载失败')
  }
  calendarLoading.value = false

  if (attempts.status === 'fulfilled') {
    myAttempts.value = attempts.value.list ?? []
  } else {
    myAttempts.value = []
    trendError.value = messageOf(attempts.reason, '得分率加载失败')
  }
  trendLoading.value = false
}

onMounted(() => {
  void load()
  openFromQuery()
})

watch(
  () => session.activeClassId.value,
  () => {
    void load()
  },
)

/* ---------- 助手 ---------- */
function openAssistant(question = ''): void {
  prefill.value = question
  assistantOpen.value = true
}

function openFromQuery(): void {
  const ask = typeof route.query.ask === 'string' ? route.query.ask : ''
  if (route.query.assistant === '1' || ask) {
    prefill.value = ask
    assistantOpen.value = true
  }
}

function closeAssistant(): void {
  assistantOpen.value = false
  if (route.query.assistant || route.query.ask) {
    void router.replace({ path: '/student' })
  }
}

watch(assistantOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
})

watch(
  () => route.query,
  () => openFromQuery(),
  { deep: true },
)

/* ---------- 锚点滚动（跨页进入时组件懒加载，路由的 scrollBehavior 会落空） ---------- */
function scrollToHash(): void {
  if (!route.hash) return
  const target = document.querySelector(route.hash)
  if (!target) return
  target.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

onMounted(() => {
  requestAnimationFrame(scrollToHash)
})

watch(
  () => route.hash,
  () => {
    requestAnimationFrame(scrollToHash)
  },
)

watch(loading, (isLoading) => {
  if (isLoading) return
  requestAnimationFrame(() => requestAnimationFrame(scrollToHash))
})

onBeforeUnmount(() => {
  document.body.style.overflow = ''
})
</script>

<template>
  <div class="page wb">
    <div class="wb-grid">
      <div class="wb-main">
        <header class="wb-head reveal" style="--i: 0">
          <div>
            <p class="eyebrow">{{ dateLabel }}</p>
            <h1 class="wb-title" :class="{ 'is-long': displayName.length > 4 }">
              {{ greetingWord }}，<span class="wb-name">{{ displayName }}</span>
            </h1>
            <p class="wb-sub">
              连续 <b>{{ streak }}</b> 天有练习。今天再写 20 分钟，就把这一周接上了。
            </p>
          </div>

          <div class="wb-status">
            <div class="wb-streak">
              <span class="wb-streak__icon"><Icon name="flame" :size="15" :stroke="1.9" /></span>
              <div>
                <p class="wb-status__value">{{ streak }}<em>天</em></p>
                <p class="wb-status__label">连续练习</p>
              </div>
            </div>
            <div class="wb-level">
              <div class="wb-level__top">
                <span class="wb-level__badge">LV.{{ String(level.level).padStart(2, '0') }}</span>
                <span class="wb-level__title">{{ level.title }}</span>
                <span class="wb-level__xp mono">{{ level.xp_to_next ?? 0 }} XP 到下一级</span>
              </div>
              <div class="wb-level__track">
                <span class="wb-level__fill" :style="{ width: `${Math.min(100, level.progress_pct)}%` }" />
              </div>
            </div>
          </div>
        </header>

        <!-- 视觉块 1：今天只做一件事 -->
        <section class="hero reveal" style="--i: 1" aria-labelledby="today-task">
          <div class="hero__top">
            <p class="hero__label">
              <span class="hero__pulse" />
              {{ primaryUrgent ? 'NEXT UP · 今天截止' : 'NEXT UP · 下一步' }}
            </p>
            <p v-if="!loading && !errorText" class="hero__live">
              <span />今日 +{{ todayXp }} XP
            </p>
          </div>

          <div v-if="loading" class="hero__loading" aria-label="今日任务加载中">
            <span class="hero__sk hero__sk--title" />
            <span class="hero__sk hero__sk--meta" />
            <span class="hero__sk hero__sk--meta is-short" />
          </div>

          <div v-else-if="errorText" class="region-error" role="alert">
            <p class="region-error__title">工作台没有加载出来</p>
            <p class="region-error__sub">{{ errorText }}</p>
            <button type="button" class="region-error__btn" @click="load">
              <Icon name="refresh" :size="14" />
              重新加载
            </button>
          </div>

          <template v-else-if="primary">
            <div class="hero__body">
              <div class="hero__main">
                <h2 id="today-task" class="hero__title">{{ primary.title }}</h2>
                <p class="hero__meta">
                  <span>{{ primary.question_count }} 题</span>
                  <span class="hero__sep">/</span>
                  <span>{{ primary.duration_minutes ? `约 ${primary.duration_minutes} 分钟` : '不限时' }}</span>
                  <span class="hero__sep">/</span>
                  <span>{{ primary.total_score }} 分</span>
                </p>
                <p class="hero__due">
                  <Icon name="clock" :size="14" />
                  {{ dueLabel(primary.due_at) }}
                </p>
              </div>

              <div class="hero__side">
                <p class="hero__remain-label">距离截止还有</p>
                <p class="hero__remain mono">{{ remainingLabel(primary.due_at) }}</p>
                <RouterLink :to="paperHref(primary)" class="btn btn--ink hero__cta">
                  开始作答
                  <Icon name="arrowRight" :size="15" />
                </RouterLink>
              </div>
            </div>

            <div v-if="secondary.length" class="hero__next">
              <span class="hero__next-label">之后</span>
              <div class="hero__next-list">
                <RouterLink
                  v-for="item in secondary"
                  :key="item.id"
                  :to="paperHref(item)"
                  class="hero__next-row"
                >
                  <span class="hero__next-title">{{ item.title }}</span>
                  <span class="hero__next-due">{{ dueLabel(item.due_at) }}</span>
                  <Icon name="arrowUpRight" :size="14" />
                </RouterLink>
              </div>
            </div>
          </template>

          <div v-else class="hero__empty">
            <p class="hero__empty-title">今天的作业清完了。</p>
            <p class="hero__empty-sub">去课程里看看有没有想提前做的练习，或者让小芽帮你复盘。</p>
            <button class="btn btn--ink btn--sm" type="button" @click="openAssistant('帮我复盘一下这周')">
              和小芽复盘
              <Icon name="sparkle" :size="14" />
            </button>
          </div>

          <span class="hero__index" aria-hidden="true">01</span>
        </section>

        <!-- 视觉块 2：今日待办 + 月历，同一行里同时回答“做什么”和“哪天做” -->
        <div id="today" class="today-grid">
          <TodayTodos
            :papers="pending"
            :class-id="classId"
            :uid="session.user.value?.id ?? null"
            :loading="loading"
            :error="errorText"
            class="reveal"
            style="--i: 2"
            @ask="openAssistant"
            @retry="load"
          />
          <CalendarPanel
            :events="calendarEvents"
            :loading="loading || calendarLoading"
            :error="errorText || calendarError"
            class="reveal"
            style="--i: 2"
            @retry="load"
          />
        </div>

        <!-- 视觉块 3：近 7 天趋势 + 最近成绩（同一块玻璃里看当下与近况） -->
        <section
          id="momentum"
          class="momentum panel-glass reveal"
          style="--i: 3"
          aria-labelledby="momentum-title"
        >
          <div class="section-head">
            <div>
              <p class="eyebrow">MOMENTUM · 近 7 天</p>
              <h2 id="momentum-title" class="section-title">
                <template v-if="loading">正在读取你的学习记录…</template>
                <template v-else-if="errorText">学习趋势暂时不可用。</template>
                <template v-else-if="weekTotal === 0">
                  这周还没有练习记录，先开一份。
                </template>
                <template v-else>
                  你练了 <span class="section-em">{{ weekTotal }}</span> 题，节奏在回来。
                </template>
              </h2>
            </div>
            <div v-if="!loading && !errorText" class="momentum__score">
              <div>
                <p class="momentum__score-value mono">
                  {{ avgScore ?? '—' }}<em v-if="avgScore">%</em>
                </p>
                <p class="momentum__score-label">最近得分率</p>
              </div>
              <Sparkline v-if="scoreSeries.length >= 2" :values="scoreSeries" :width="94" :height="34" />
            </div>
          </div>

          <div v-if="loading" class="trend-skeleton" aria-label="学习趋势加载中">
            <span v-for="index in 7" :key="index" :style="{ height: `${24 + ((index * 17) % 66)}px` }" />
          </div>

          <div v-else-if="errorText" class="region-error region-error--inline" role="alert">
            <p class="region-error__title">趋势数据没有加载出来</p>
            <p class="region-error__sub">{{ errorText }}</p>
            <button type="button" class="region-error__btn" @click="load">
              <Icon name="refresh" :size="14" />
              重新加载
            </button>
          </div>

          <template v-else>
            <p v-if="trendLoading" class="region-inline-note">正在读取最近得分率…</p>
            <p v-else-if="trendError" class="region-inline-note is-error">
              得分率加载失败：{{ trendError }}
              <button type="button" @click="load">重试</button>
            </p>

            <div class="momentum__grid">
              <TrendChart :points="trendPoints" :height="196" />

              <div class="recent">
                <p class="recent__label">最近成绩</p>
                <ol class="recent__list">
                  <li v-for="(item, index) in recent.slice(0, 3)" :key="item.attempt_id" class="recent__row">
                    <div class="recent__main">
                      <p class="recent__title">{{ item.paper_title }}</p>
                      <p class="recent__date">{{ formatScoreDate(item.submitted_at) }}</p>
                    </div>
                    <div class="recent__score">
                      <span class="recent__value mono">{{ scoreOf(item) }}</span>
                      <span
                        v-if="deltaOf(index)"
                        class="recent__delta mono"
                        :class="(deltaOf(index) ?? 0) >= 0 ? 'is-up' : 'is-down'"
                      >
                        {{ (deltaOf(index) ?? 0) >= 0 ? '+' : '' }}{{ deltaOf(index) }}
                      </span>
                    </div>
                  </li>
                  <li v-if="!recent.length" class="recent__empty">还没有成绩，先完成第一份练习。</li>
                </ol>
                <RouterLink :to="classId ? `/student/courses/${classId}/homework` : '/student/courses'" class="text-link recent__all">
                  看全部作业
                  <Icon name="arrowRight" :size="13" />
                </RouterLink>
              </div>
            </div>
          </template>
        </section>

        <p v-if="!loading" class="wb-note reveal" style="--i: 4">
          <span class="dot" />
          以上数据来自你的真实学习记录；截止日来自当前班级试卷的 due_at_utc，作答节奏来自 /me/workbench 的 activity。
        </p>
      </div>

      <aside class="wb-dock">
        <AssistantDock
          :prefill="prefill"
          :task="primary?.title ?? ''"
          :context="primary ? `今日任务 · ${primary.title}` : '今日任务'"
          :class-id="classId"
          @close="closeAssistant"
        />
      </aside>
    </div>

    <!-- 移动端：助手入口与抽屉 -->
    <button class="assistant-fab" type="button" @click="openAssistant()">
      <span class="assistant-fab__dot" />
      问小芽
      <Icon name="message" :size="16" />
    </button>

    <Teleport to="body">
      <Transition name="sheet">
        <div v-if="assistantOpen" class="sheet-layer">
          <div class="sheet-backdrop" @click="closeAssistant" />
          <div class="sheet" role="dialog" aria-modal="true" aria-label="小芽 AI 助手">
            <span class="sheet__handle" aria-hidden="true" />
            <AssistantDock
          :prefill="prefill"
          :task="primary?.title ?? ''"
          :context="primary ? `今日任务 · ${primary.title}` : '今日任务'"
          :class-id="classId"
          @close="closeAssistant"
        />
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<style scoped>
.wb {
  padding-bottom: 64px;
  overflow-x: clip;
}

@media (max-width: 1420px) {
  .wb {
    padding-bottom: 112px;
  }
}

.wb-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 364px;
  gap: 54px;
  align-items: start;
}

.wb-main {
  min-width: 0;
}

/* ---------- 今日待办 + 日历 ---------- */
.today-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  gap: 18px;
  align-items: stretch;
  margin-top: 18px;
  scroll-margin-top: 88px;
}

.today-grid > * {
  min-width: 0;
}

.recent {
  min-width: 0;
}

/* ---------- 页头 ---------- */
.wb-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 36px;
  padding-bottom: 34px;
}

.wb-title {
  margin: 12px 0 0;
  font-size: clamp(34px, 3.4vw, 46px);
  font-weight: 650;
  line-height: 1.08;
  letter-spacing: -0.05em;
}

.wb-title.is-long {
  font-size: clamp(29px, 2.7vw, 37px);
}

.wb-name {
  position: relative;
  z-index: 0;
  white-space: nowrap;
}

.wb-name::after {
  content: '';
  position: absolute;
  left: 2px;
  right: 2px;
  bottom: 1px;
  height: 12px;
  background: var(--color-lime);
  opacity: 0.42;
  z-index: -1;
  border-radius: 999px;
}

.wb-sub {
  margin: 12px 0 0;
  font-size: 13.5px;
  color: var(--color-ink-2);
}

.wb-sub b {
  font-weight: 650;
  color: var(--color-ink);
}

.wb-status {
  display: flex;
  align-items: center;
  gap: 26px;
  flex: none;
  padding-bottom: 4px;
}

.wb-streak {
  display: flex;
  align-items: center;
  gap: 9px;
}

.wb-streak__icon {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
}

.wb-status__value {
  margin: 0;
  font-size: 17px;
  font-weight: 650;
  line-height: 1.1;
  letter-spacing: -0.03em;
}

.wb-status__value em {
  margin-left: 2px;
  font-style: normal;
  font-size: 10px;
  font-weight: 500;
  color: var(--color-ink-3);
}

.wb-status__label {
  margin: 2px 0 0;
  font-size: 10px;
  color: var(--color-ink-3);
}

.wb-level {
  width: 156px;
}

.wb-level__top {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 7px;
}

.wb-level__badge {
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--color-ink);
}

.wb-level__title {
  font-size: 11px;
  font-weight: 550;
  color: var(--color-ink-2);
}

.wb-level__xp {
  margin-left: auto;
  font-size: 9px;
  color: var(--color-ink-3);
}

.wb-level__track {
  height: 3px;
  border-radius: 3px;
  background: var(--color-line);
  overflow: hidden;
}

.wb-level__fill {
  display: block;
  height: 100%;
  border-radius: 3px;
  background: var(--color-ink);
  transform-origin: left;
  animation: level-grow 1100ms var(--ease-out) 300ms both;
}

@keyframes level-grow {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

/* ---------- 块 1：今日任务 ---------- */
.hero {
  position: relative;
  overflow: hidden;
  padding: 26px 30px 0;
  border: 1px solid rgba(255, 255, 255, 0.72);
  border-radius: 34px;
  background:
    radial-gradient(rgba(19, 26, 21, 0.045) 1px, transparent 1.5px) 0 0 / 15px 15px,
    radial-gradient(120% 160% at 100% 0%, rgba(154, 230, 0, 0.22), transparent 55%),
    linear-gradient(
      135deg,
      rgba(255, 255, 255, 0.82),
      rgba(244, 250, 236, 0.6) 52%,
      rgba(227, 244, 238, 0.68)
    );
  box-shadow:
    0 32px 70px -50px rgba(60, 100, 50, 0.55),
    inset 0 1px 0 rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(14px) saturate(1.05);
  -webkit-backdrop-filter: blur(14px) saturate(1.05);
}

.hero__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.hero__label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 10px;
  font-weight: 650;
  letter-spacing: 0.18em;
  color: var(--color-lime-deep);
}

.hero__pulse {
  position: relative;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-lime-deep);
  animation: pulse-dot 2.2s ease-in-out infinite;
}

.hero__body {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 36px;
  padding: 20px 0 26px;
}

.hero__main {
  min-width: 0;
}

.hero__title {
  margin: 0;
  font-size: clamp(26px, 2.8vw, 34px);
  font-weight: 650;
  line-height: 1.14;
  letter-spacing: -0.045em;
}

.hero__meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 12px 0 0;
  font-size: 12.5px;
  color: var(--color-ink-2);
}

.hero__sep {
  color: #b2c0ae;
}

.hero__due {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 12px 0 0;
  font-size: 12px;
  font-weight: 550;
  color: var(--color-lime-deep);
}

.hero__side {
  flex: none;
  text-align: right;
}

.hero__remain-label {
  margin: 0;
  font-size: 10px;
  letter-spacing: 0.12em;
  color: #526646;
}

.hero__remain {
  margin: 5px 0 14px;
  font-size: 30px;
  font-weight: 600;
  letter-spacing: -0.045em;
  line-height: 1;
  color: var(--color-ink);
}

.hero__cta {
  height: 40px;
}

.hero__next {
  display: flex;
  gap: 16px;
  padding: 15px 0 17px;
  border-top: 1px solid rgba(92, 133, 0, 0.16);
}

.hero__next-label {
  flex: none;
  padding-top: 1px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: #526646;
}

.hero__next-list {
  flex: 1;
  min-width: 0;
}

.hero__next-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 3px 0;
  font-size: 12.5px;
  color: var(--color-ink-2);
  transition: color var(--dur);
}

.hero__next-row + .hero__next-row {
  margin-top: 3px;
}

.hero__next-row:hover {
  color: var(--color-ink);
}

.hero__next-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hero__next-due {
  margin-left: auto;
  flex: none;
  font-size: 11.5px;
  color: #526646;
}

.hero__next-row svg {
  flex: none;
  color: #7d9078;
  transition: transform var(--dur) var(--ease-out);
}

.hero__next-row:hover svg {
  transform: translate(2px, -2px);
}

.hero__empty {
  padding: 24px 0 30px;
}

.hero__empty-title {
  margin: 0;
  font-size: 26px;
  font-weight: 650;
  letter-spacing: -0.04em;
}

.hero__empty-sub {
  margin: 8px 0 16px;
  font-size: 13px;
  color: var(--color-ink-2);
}

.hero__index {
  position: absolute;
  right: 18px;
  bottom: -26px;
  font-family: var(--font-serif);
  font-size: 128px;
  line-height: 1;
  color: var(--color-lime-deep);
  opacity: 0.07;
  pointer-events: none;
  user-select: none;
}

/* ---------- 区域三态 ---------- */
.hero__live {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin: 0;
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: #526646;
  text-transform: uppercase;
}

.hero__live span {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--color-lime-deep);
}

.hero__loading {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 30px 0 44px;
}

.hero__sk {
  display: block;
  height: 12px;
  border-radius: 7px;
  background: linear-gradient(100deg, rgba(19, 26, 21, 0.05) 30%, rgba(255, 255, 255, 0.75) 50%, rgba(19, 26, 21, 0.05) 70%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.hero__sk--title {
  width: min(420px, 70%);
  height: 34px;
  border-radius: 12px;
}

.hero__sk--meta {
  width: min(280px, 52%);
}

.hero__sk--meta.is-short {
  width: min(190px, 36%);
}

.region-error {
  margin: 20px 0 26px;
  padding: 16px 17px;
  border-radius: 16px;
  background: rgba(180, 85, 63, 0.07);
  box-shadow: inset 0 0 0 1px rgba(180, 85, 63, 0.12);
}

.region-error--inline {
  margin: 8px 0 0;
}

.region-error__title {
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: #8f3f2e;
}

.region-error__sub {
  margin: 5px 0 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-ink-2);
}

.region-error__btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 11px;
  padding: 7px 12px;
  border: 1px solid rgba(180, 85, 63, 0.25);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.62);
  font-size: 10.5px;
  font-weight: 650;
  color: #8f3f2e;
}

.region-inline-note {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0 0 10px;
  font-size: 10px;
  color: var(--color-ink-3);
}

.region-inline-note.is-error {
  color: #8f3f2e;
}

.region-inline-note button {
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 10px;
  font-weight: 650;
  color: inherit;
  text-decoration: underline;
}

.trend-skeleton {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  height: 196px;
  padding: 24px 8px 8px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.3);
}

.trend-skeleton span {
  flex: 1;
  border-radius: 6px 6px 2px 2px;
  background: rgba(19, 26, 21, 0.075);
  animation: trend-pulse 1.4s ease-in-out infinite;
}

@keyframes trend-pulse {
  50% {
    background: rgba(19, 26, 21, 0.12);
  }
}

/* ---------- 块 3：节奏 ---------- */
.momentum {
  margin-top: 22px;
  padding: 24px 26px 22px;
  overflow: hidden;
  scroll-margin-top: 88px;
}

.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 28px;
  margin-bottom: 20px;
}

.section-title {
  margin: 10px 0 0;
  font-size: clamp(22px, 2.2vw, 28px);
  font-weight: 620;
  line-height: 1.24;
  letter-spacing: -0.038em;
}

.section-em {
  color: var(--color-ink);
  background: linear-gradient(transparent 66%, var(--color-lime) 66%);
  background-size: 100% 100%;
  padding: 0 2px;
}

.momentum__score {
  display: flex;
  align-items: center;
  gap: 14px;
  flex: none;
  padding-bottom: 3px;
}

.momentum__score-value {
  margin: 0;
  font-size: 25px;
  font-weight: 600;
  letter-spacing: -0.04em;
  line-height: 1;
  text-align: right;
}

.momentum__score-value em {
  margin-left: 1px;
  font-style: normal;
  font-size: 13px;
  color: var(--color-ink-3);
}

.momentum__score-label {
  margin: 4px 0 0;
  font-size: 9.5px;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-align: right;
}

.momentum__grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 0.85fr);
  gap: 28px;
  padding-top: 20px;
  border-top: 1px solid var(--color-line-soft);
}

.recent {
  padding-left: 26px;
  border-left: 1px solid var(--color-line-soft);
}

.recent__label {
  margin: 0 0 14px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.16em;
  color: var(--color-ink-3);
}

.recent__list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.recent__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 0;
  border-bottom: 1px solid var(--color-line-soft);
}

.recent__row:first-child {
  padding-top: 0;
}

.recent__main {
  min-width: 0;
}

.recent__title {
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12.5px;
  font-weight: 550;
  color: var(--color-ink);
}

.recent__date {
  margin: 2px 0 0;
  font-size: 10px;
  color: var(--color-ink-3);
}

.recent__score {
  display: flex;
  align-items: baseline;
  gap: 6px;
  flex: none;
}

.recent__value {
  font-size: 19px;
  font-weight: 600;
  letter-spacing: -0.035em;
}

.recent__delta {
  font-size: 9.5px;
  font-weight: 600;
}

.recent__delta.is-up {
  color: var(--color-lime-deep);
}

.recent__delta.is-down {
  color: #b4553f;
}

.recent__empty {
  padding: 16px 0;
  font-size: 12px;
  color: var(--color-ink-3);
}

.recent__all {
  margin-top: 14px;
}

.wb-note {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 24px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.wb-note .dot {
  background: var(--color-ink-3);
}

/* ---------- 助手 ---------- */
.wb-dock {
  position: sticky;
  top: 32px;
}

.assistant-fab {
  display: none;
}

.sheet-layer {
  position: fixed;
  inset: 0;
  z-index: 80;
}

.sheet-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(22, 32, 42, 0.34);
  backdrop-filter: blur(10px) saturate(0.95);
  -webkit-backdrop-filter: blur(10px) saturate(0.95);
}

.sheet__handle {
  display: none;
}

.sheet {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  max-height: 86dvh;
  padding: 20px 20px max(16px, env(safe-area-inset-bottom));
  border-radius: 32px 32px 0 0;
  background: linear-gradient(165deg, rgba(255, 255, 255, 0.92), rgba(248, 251, 254, 0.82));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.7),
    0 -18px 50px rgba(13, 23, 18, 0.2);
  backdrop-filter: blur(24px) saturate(1.1);
  -webkit-backdrop-filter: blur(24px) saturate(1.1);
  animation: sheet-in 320ms var(--ease-soft) both;
}

@keyframes sheet-in {
  from {
    transform: translateY(32px);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

.sheet :deep(.dock) {
  height: min(72dvh, 620px);
}

@media (max-width: 900px) {
  .sheet__handle {
    display: block;
    width: 34px;
    height: 4px;
    margin: 0 auto 12px;
    border-radius: 4px;
    background: var(--color-line);
  }

  .sheet :deep(.dock) {
    height: min(80dvh, 690px);
  }
}

@media (min-width: 901px) {
  .sheet {
    left: auto;
    top: 20px;
    right: 20px;
    bottom: 20px;
    width: 420px;
    max-height: none;
    height: auto;
    padding: 24px;
    border-radius: 32px;
    background: linear-gradient(165deg, rgba(255, 255, 255, 0.92), rgba(248, 251, 254, 0.8));
    box-shadow:
      inset 0 0 0 1px rgba(255, 255, 255, 0.75),
      0 40px 90px -40px rgba(20, 35, 45, 0.45);
    backdrop-filter: blur(26px) saturate(1.1);
    -webkit-backdrop-filter: blur(26px) saturate(1.1);
    animation: drawer-in 380ms var(--ease-soft) both;
  }

  .sheet :deep(.dock) {
    height: 100%;
    min-height: 0;
    padding: 0;
    border-left: 0;
    border-radius: 0;
    background: transparent;
    box-shadow: none;
    backdrop-filter: none;
  }

  .sheet :deep(.dock__close) {
    display: grid;
  }

  .sheet-leave-active .sheet {
    transition: transform 220ms ease;
  }

  .sheet-leave-to .sheet {
    transform: translateX(40px);
    opacity: 0;
  }
}

@keyframes drawer-in {
  from {
    transform: translateX(44px);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

.sheet-enter-active .sheet-backdrop,
.sheet-leave-active .sheet-backdrop {
  transition: opacity 240ms ease;
}

.sheet-enter-from .sheet-backdrop,
.sheet-leave-to .sheet-backdrop {
  opacity: 0;
}

.sheet-leave-active .sheet {
  transition: transform 200ms ease;
}

.sheet-leave-to .sheet {
  transform: translateY(40px);
  opacity: 0;
}

/* ---------- 骨架 ---------- */
.skeleton-block {
  height: 210px;
  border-radius: 32px;
  background: linear-gradient(100deg, #e6ede8 30%, #f2f6f2 50%, #e6ede8 70%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.skeleton-block--today {
  height: 360px;
  margin-top: 18px;
  border-radius: 28px;
}

.skeleton-block--chart {
  height: 380px;
  margin-top: 22px;
  border-radius: 30px;
}

@keyframes shimmer {
  to {
    background-position: -120% 0;
  }
}

/* ---------- 响应式 ---------- */
@media (max-width: 1240px) {
  .momentum__grid {
    grid-template-columns: minmax(0, 1.3fr) minmax(0, 0.8fr);
    gap: 22px;
  }

  .recent {
    padding-left: 22px;
  }
}

@media (max-width: 1420px) {
  .wb-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .wb-dock {
    display: none;
  }

  .assistant-fab {
    position: fixed;
    right: 18px;
    bottom: calc(86px + env(safe-area-inset-bottom));
    z-index: 45;
    display: flex;
    align-items: center;
    gap: 7px;
    height: 44px;
    padding: 0 17px;
    border: 0;
    border-radius: 999px;
    background: var(--color-ink);
    color: var(--color-paper-2);
    font-size: 12.5px;
    font-weight: 600;
    box-shadow: 0 12px 30px -12px rgba(16, 19, 15, 0.55);
    transition: transform var(--dur) var(--ease-out);
  }

  .assistant-fab:hover {
    transform: translateY(-2px);
  }

  .assistant-fab__dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--color-lime);
    animation: pulse-dot 2.2s ease-in-out infinite;
  }
}

@media (max-width: 760px) {
  .wb-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 20px;
    padding-bottom: 28px;
  }

  .wb-status {
    width: 100%;
    justify-content: space-between;
    gap: 18px;
  }

  .wb-level {
    width: 148px;
  }

  .hero {
    padding: 20px 20px 0;
    border-radius: 24px;
  }

  .hero__body {
    flex-direction: column;
    align-items: flex-start;
    gap: 20px;
    padding: 16px 0 20px;
  }

  .hero__side {
    width: 100%;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: flex-start;
    gap: 2px 12px;
    text-align: left;
  }

  .hero__remain-label {
    display: block;
    width: 100%;
    margin-bottom: 2px;
    font-size: 9px;
  }

  .hero__remain {
    margin: 0;
    font-size: 22px;
  }

  .hero__cta {
    height: 38px;
    margin-left: auto;
  }

  .hero__title {
    font-size: 25px;
  }

  .hero__next {
    flex-direction: column;
    gap: 8px;
  }

  .hero__next-row {
    font-size: 12px;
  }

  .hero__next-due {
    font-size: 10.5px;
  }

  .today-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 14px;
    margin-top: 16px;
  }

  .momentum {
    margin-top: 20px;
    padding: 20px 18px 18px;
    border-radius: 26px;
  }

  .section-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
    margin-bottom: 18px;
  }

  .momentum__score {
    align-self: stretch;
    justify-content: space-between;
    padding-bottom: 0;
  }

  .momentum__score-value {
    text-align: left;
  }

  .momentum__score-label {
    text-align: left;
  }

  .momentum__grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 20px;
    padding-top: 18px;
  }

  .recent {
    padding-left: 0;
    padding-top: 16px;
    border-left: 0;
    border-top: 1px solid var(--color-line-soft);
  }

  .wb-note {
    align-items: flex-start;
    margin-top: 22px;
  }
}
</style>
