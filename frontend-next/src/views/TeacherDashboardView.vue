<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Icon from '@/components/Icon.vue'
import Sparkline from '@/components/Sparkline.vue'
import { workbenchApi } from '@/api'
import type { TeacherPaperBrief, TeacherStudentBrief, TeacherWorkbench } from '@/api/types'
import { session } from '@/lib/session'
import { uiStore } from '@/stores/ui'
import {
  dueText,
  dueUrgent,
  formatDateTime,
  paperKindLabel,
  paperStatusLabel,
} from '@/lib/format'

const loading = ref(true)
const errorText = ref('')
const data = ref<TeacherWorkbench | null>(null)
const switching = ref(false)

const teacherName = computed(() => session.user.value?.name ?? '老师')
const classId = computed(() => data.value?.class_id ?? uiStore.state.teacherClassId ?? null)
const classes = computed(() => uiStore.classes.value)

const dateLabel = computed(() => {
  const date = new Date()
  const week = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'][date.getDay()]
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日 · ${week}`
})

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 11) return '早上好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const recentPapers = computed<TeacherPaperBrief[]>(() => data.value?.recent_papers ?? [])
const topStudents = computed<TeacherStudentBrief[]>(() => data.value?.top5 ?? [])
const activity = computed(() => data.value?.activity ?? [])

const activityPoints = computed(() => activity.value.slice(-14).map((day) => day.answers ?? 0))
const activityDays = computed(() => activity.value.slice(-14))
const activityMax = computed(() => Math.max(1, ...activityPoints.value))
const weekAnswers = computed(() =>
  activityDays.value.slice(-7).reduce((sum, day) => sum + (day.answers ?? 0), 0),
)

const averageRate = computed(() => Math.round((data.value?.average_score_rate ?? 0) * 100))

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不属于当前账号'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const rows = await uiStore.loadClasses(true)
    if (uiStore.state.error && !rows.length) throw new Error(uiStore.state.error)
    if (!rows.length) {
      data.value = null
      return
    }
    const target =
      rows.find((row) => row.id === uiStore.state.teacherClassId) ?? rows[0]
    uiStore.setTeacherClass(target.id)
    data.value = await workbenchApi.teacher(target.id)
  } catch (cause) {
    data.value = null
    errorText.value = messageOf(cause, '教师工作台加载失败')
  } finally {
    loading.value = false
  }
}

async function selectClass(id: number): Promise<void> {
  if (switching.value || id === classId.value) return
  switching.value = true
  errorText.value = ''
  try {
    uiStore.setTeacherClass(id)
    data.value = await workbenchApi.teacher(id)
  } catch (cause) {
    errorText.value = messageOf(cause, '班级数据加载失败')
  } finally {
    switching.value = false
  }
}

function paperHref(paper: TeacherPaperBrief): string {
  return `/teacher/papers/${paper.id}`
}

function newPaperHref(): string {
  return classId.value ? `/teacher/classes/${classId.value}/papers/new` : '/teacher/classes'
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page dash">
    <header class="dash-head reveal">
      <div>
        <p class="eyebrow">{{ dateLabel }} · FACULTY</p>
        <h1 class="dash-title">{{ greeting }}，{{ teacherName }}。</h1>
        <p class="dash-sub">
          <template v-if="loading">正在读取班级动态…</template>
          <template v-else-if="data">
            今天有 <b>{{ data.today_submissions }}</b> 份提交、<b>{{ data.pending_review }}</b> 份待复核。
            先把最近的一份看完，再决定下一步。
          </template>
          <template v-else>先创建一个班级，教学数据才会开始累积。</template>
        </p>
      </div>
      <div class="page-actions">
        <RouterLink v-if="classId" :to="newPaperHref()" class="btn btn--ink btn--sm">
          <Icon name="plus" :size="14" />
          新建试卷
        </RouterLink>
        <RouterLink to="/teacher/classes" class="btn btn--ghost btn--sm">班级列表</RouterLink>
      </div>
    </header>

    <!-- 班级切换：教师端上下文只由这里和路由 :classId 决定 -->
    <div v-if="classes.length" class="class-strip reveal" style="--i: 1">
      <span class="class-strip__label">当前班级</span>
      <div class="class-strip__chips">
        <button
          v-for="item in classes"
          :key="item.id"
          type="button"
          class="class-chip"
          :class="{ 'is-on': item.id === classId }"
          :disabled="switching"
          @click="selectClass(item.id)"
        >
          {{ item.name }}
          <span v-if="item.studentCount !== undefined" class="class-chip__count mono">
            {{ item.studentCount }}
          </span>
        </button>
      </div>
      <RouterLink
        v-if="classId"
        :to="`/teacher/classes/${classId}`"
        class="text-link class-strip__manage"
      >
        班级详情
        <Icon name="arrowRight" :size="12" />
      </RouterLink>
    </div>

    <div v-if="loading" class="dash-loading" aria-label="教师工作台加载中">
      <div class="dash-loading__stats">
        <span v-for="index in 4" :key="index" class="dash-sk-card" />
      </div>
      <div class="dash-loading__grid">
        <span class="dash-loading__panel" />
        <span class="dash-loading__panel" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">工作台没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="!classes.length" class="state-card">
      <span class="state-card__icon"><Icon name="book" :size="19" /></span>
      <p class="state-card__title">还没有班级</p>
      <p class="state-card__sub">创建第一个班级，导入题目后就能组卷、发布作业。</p>
      <RouterLink to="/teacher/classes" class="btn btn--ink btn--sm">
        去创建班级
        <Icon name="arrowRight" :size="13" />
      </RouterLink>
    </div>

    <template v-else-if="data">
      <section class="stat-grid reveal" style="--i: 2" aria-label="班级概览">
        <article class="stat-card stat-card--focus">
          <div class="stat-card__top">
            <span class="stat-card__label">待复核</span>
            <Icon name="clock" :size="15" />
          </div>
          <p class="stat-card__value mono">{{ data.pending_review }}</p>
          <p class="stat-card__hint">
            {{ data.pending_review ? '每一步都可能影响学生分数' : '暂时没有需要人工改分的作答' }}
          </p>
        </article>

        <article class="stat-card">
          <div class="stat-card__top">
            <span class="stat-card__label">今日提交</span>
            <Icon name="check" :size="15" />
          </div>
          <p class="stat-card__value mono">{{ data.today_submissions }}</p>
          <p class="stat-card__hint">截至现在，含练习与作业</p>
        </article>

        <article class="stat-card">
          <div class="stat-card__top">
            <span class="stat-card__label">活跃学生</span>
            <Icon name="user" :size="15" />
          </div>
          <p class="stat-card__value mono">{{ data.active_students }}</p>
          <p class="stat-card__hint">最近 7 天有作答记录</p>
        </article>

        <article class="stat-card">
          <div class="stat-card__top">
            <span class="stat-card__label">平均得分率</span>
            <Icon name="chart" :size="15" />
          </div>
          <p class="stat-card__value mono">{{ averageRate }}<em>%</em></p>
          <p class="stat-card__hint">已提交作答的平均分 {{ data.average_score }} 分</p>
        </article>
      </section>

      <div class="dash-grid">
        <section class="panel-glass dash-papers reveal" style="--i: 3" aria-labelledby="papers-title">
          <div class="section-head">
            <div>
              <p class="eyebrow">RECENT · 最近试卷</p>
              <h2 id="papers-title" class="dash-section__title">批改和发布，都从这份清单开始。</h2>
            </div>
            <RouterLink
              v-if="classId"
              :to="`/teacher/classes/${classId}/papers`"
              class="text-link"
            >
              查看全部
              <Icon name="arrowRight" :size="12" />
            </RouterLink>
          </div>

          <ol v-if="recentPapers.length" class="paper-rows">
            <li v-for="paper in recentPapers" :key="paper.id">
              <RouterLink :to="paperHref(paper)" class="paper-row">
                <span class="paper-row__kind" :class="`is-${paper.kind}`">
                  {{ paperKindLabel(paper.kind) }}
                </span>
                <span class="paper-row__main">
                  <span class="paper-row__title">{{ paper.title }}</span>
                  <span class="paper-row__meta">
                    {{ paper.question_count }} 题 · {{ paper.total_score }} 分
                    <template v-if="paper.due_at"> · 截止 {{ formatDateTime(paper.due_at) }}</template>
                  </span>
                </span>
                <span
                  class="paper-row__due"
                  :class="{ 'is-urgent': dueUrgent(paper.due_at) && paper.status === 'published' }"
                >
                  {{ paper.status === 'published' ? dueText(paper.due_at) : paperStatusLabel(paper.status) }}
                </span>
                <span class="paper-row__go"><Icon name="arrowRight" :size="14" /></span>
              </RouterLink>
            </li>
          </ol>

          <div v-else class="dash-empty">
            <p class="dash-empty__title">这个班还没有试卷。</p>
            <p class="dash-empty__sub">从题库选题或整库随机，几十秒就能组一份。</p>
            <RouterLink :to="newPaperHref()" class="btn btn--ink btn--sm">
              新建试卷
              <Icon name="arrowRight" :size="13" />
            </RouterLink>
          </div>
        </section>

        <aside class="dash-side">
          <section class="panel-glass pulse reveal" style="--i: 4">
            <div class="pulse__head">
              <div>
                <p class="eyebrow">PULSE · 近 14 天</p>
                <h2 class="pulse__title">班级答题节奏</h2>
              </div>
              <Sparkline :values="activityPoints" :width="108" :height="38" />
            </div>
            <p class="pulse__value mono">{{ weekAnswers }}<em>题</em></p>
            <p class="pulse__label">最近 7 天全班作答量</p>
            <div class="pulse__bars" aria-hidden="true">
              <span
                v-for="day in activityDays"
                :key="day.date"
                class="pulse__bar"
                :style="{
                  height: `${8 + Math.min(48, (day.answers / activityMax) * 48)}px`,
                }"
                :title="`${day.date} · ${day.answers} 题`"
              />
            </div>
          </section>

          <section class="panel-glass top reveal" style="--i: 5">
            <div class="top__head">
              <p class="eyebrow">TOP · 学习榜</p>
              <RouterLink v-if="classId" :to="`/teacher/classes/${classId}`" class="text-link">
                全班
                <Icon name="arrowRight" :size="12" />
              </RouterLink>
            </div>
            <ol v-if="topStudents.length" class="top__list">
              <li v-for="(student, index) in topStudents" :key="student.student_id" class="top__row">
                <span class="top__rank mono">{{ String(index + 1).padStart(2, '0') }}</span>
                <span class="top__name">
                  {{ student.name }}
                  <small>{{ student.title }}</small>
                </span>
                <span class="top__xp mono">{{ student.xp_total }}<em>XP</em></span>
              </li>
            </ol>
            <p v-else class="top__empty">还没有学习记录。</p>
          </section>
        </aside>
      </div>

      <section class="quick reveal" style="--i: 6" aria-label="快捷入口">
        <RouterLink v-if="classId" :to="`/teacher/classes/${classId}/papers/new`" class="quick__card">
          <span class="quick__icon"><Icon name="plus" :size="16" /></span>
          <span class="quick__main">
            <b>组一份新卷</b>
            <small>选题库或随机抽题，设置截止时间</small>
          </span>
          <Icon name="arrowUpRight" :size="14" />
        </RouterLink>
        <RouterLink v-if="classId" :to="`/teacher/classes/${classId}/papers`" class="quick__card">
          <span class="quick__icon"><Icon name="book" :size="16" /></span>
          <span class="quick__main">
            <b>查看全部试卷</b>
            <small>发布、撤回与查看作答</small>
          </span>
          <Icon name="arrowUpRight" :size="14" />
        </RouterLink>
        <RouterLink v-if="classId" :to="`/teacher/classes/${classId}`" class="quick__card">
          <span class="quick__icon"><Icon name="user" :size="16" /></span>
          <span class="quick__main">
            <b>班级详情</b>
            <small>学生名单、平均分与班级设置</small>
          </span>
          <Icon name="arrowUpRight" :size="14" />
        </RouterLink>
      </section>

      <p class="dash-note reveal" style="--i: 7">
        <span class="dot" />
        数据来自 /classes/{{ data.class_id }}/workbench；切换班级不会改写全局学生上下文。
      </p>
    </template>
  </div>
</template>

<style scoped>
.dash {
  padding-bottom: 96px;
}

.dash-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 28px;
  padding-bottom: 26px;
}

.dash-title {
  margin: 10px 0 0;
  font-size: clamp(30px, 3.2vw, 42px);
  font-weight: 650;
  line-height: 1.08;
  letter-spacing: -0.05em;
}

.dash-sub {
  margin: 12px 0 0;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--color-ink-2);
}

.dash-sub b {
  font-weight: 650;
  color: var(--color-ink);
}

/* ---------- 班级条 ---------- */
.class-strip {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 26px;
  padding: 10px 12px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.55);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.class-strip__label {
  flex: none;
  padding-left: 4px;
  font-size: 10px;
  font-weight: 650;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.class-strip__chips {
  display: flex;
  gap: 6px;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
}

.class-strip__chips::-webkit-scrollbar {
  display: none;
}

.class-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 32px;
  padding: 0 13px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: 12px;
  font-weight: 550;
  color: var(--color-ink-2);
  white-space: nowrap;
  transition: background var(--dur), color var(--dur);
}

.class-chip:hover {
  background: rgba(19, 26, 21, 0.045);
}

.class-chip.is-on {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.class-chip__count {
  font-size: 10px;
  opacity: 0.6;
}

.class-strip__manage {
  margin-left: auto;
  flex: none;
  padding-right: 4px;
}

/* ---------- 数据卡 ---------- */
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.stat-card {
  border-radius: 22px;
  padding: 18px 20px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.stat-card--focus {
  background:
    radial-gradient(120% 130% at 100% 0%, rgba(154, 230, 0, 0.16), transparent 60%),
    linear-gradient(155deg, #131d16, #1b2a1e);
  color: #eef5f0;
  box-shadow: 0 26px 50px -42px rgba(10, 22, 14, 0.7);
}

.stat-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--color-ink-3);
}

.stat-card--focus .stat-card__top {
  color: rgba(238, 245, 240, 0.45);
}

.stat-card__label {
  font-size: 10px;
  font-weight: 650;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.stat-card__value {
  margin: 16px 0 0;
  font-size: 34px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.04em;
}

.stat-card__value em {
  font-size: 14px;
  font-style: normal;
  color: var(--color-ink-3);
}

.stat-card--focus .stat-card__value {
  color: var(--color-lime);
}

.stat-card--focus .stat-card__value em {
  color: rgba(238, 245, 240, 0.5);
}

.stat-card__hint {
  margin: 8px 0 0;
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--color-ink-3);
}

.stat-card--focus .stat-card__hint {
  color: rgba(238, 245, 240, 0.42);
}

/* ---------- 主网格 ---------- */
.dash-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(0, 0.85fr);
  align-items: start;
  gap: 16px;
  margin-top: 16px;
}

.dash-papers {
  border-radius: 26px;
  padding: 24px 26px 20px;
}

.section-head .text-link {
  white-space: nowrap;
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 12px;
}

.dash-section__title {
  margin: 8px 0 0;
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.03em;
  line-height: 1.35;
}

.paper-rows {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.paper-row {
  display: grid;
  grid-template-columns: 52px minmax(0, 1fr) auto 28px;
  align-items: center;
  gap: 14px;
  padding: 14px 4px;
  border-top: 1px solid var(--color-line-soft);
  transition: background var(--dur);
}

.paper-row:hover {
  background: rgba(154, 230, 0, 0.04);
}

.paper-row__kind {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 24px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: 10px;
  font-weight: 650;
  color: var(--color-ink-2);
}

.paper-row__kind.is-homework {
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.paper-row__kind.is-exam {
  background: #fdf1ef;
  color: var(--color-danger);
}

.paper-row__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.paper-row__title {
  overflow: hidden;
  font-size: 13.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.paper-row__meta {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.paper-row__due {
  font-size: 11px;
  font-weight: 550;
  color: var(--color-ink-3);
  white-space: nowrap;
}

.paper-row__due.is-urgent {
  color: #a35b00;
}

.paper-row__go {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  color: var(--color-ink-3);
}

.paper-row:hover .paper-row__go {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.dash-empty {
  padding: 26px 4px 12px;
  border-top: 1px solid var(--color-line-soft);
}

.dash-empty__title {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
}

.dash-empty__sub {
  margin: 6px 0 14px;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

/* ---------- 侧栏 ---------- */
.dash-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.pulse,
.top {
  border-radius: 24px;
  padding: 20px 22px;
}

.pulse__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.pulse__title {
  margin: 6px 0 0;
  font-size: 14px;
  font-weight: 650;
}

.pulse__value {
  margin: 18px 0 0;
  font-size: 30px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.04em;
}

.pulse__value em {
  margin-left: 3px;
  font-size: 11px;
  font-style: normal;
  font-weight: 500;
  color: var(--color-ink-3);
}

.pulse__label {
  margin: 5px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.pulse__bars {
  display: flex;
  align-items: flex-end;
  gap: 3px;
  height: 58px;
  margin-top: 14px;
  padding-top: 6px;
  border-bottom: 1px solid var(--color-line-soft);
}

.pulse__bar {
  flex: 1;
  min-width: 2px;
  border-radius: 3px 3px 0 0;
  background: var(--color-lime);
  opacity: 0.7;
  transition: height 500ms var(--ease-out), opacity var(--dur);
}

.pulse__bar:hover {
  opacity: 1;
}

.top__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.top__list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.top__row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 0;
  border-top: 1px solid var(--color-line-soft);
}

.top__row:first-child {
  border-top: 0;
}

.top__rank {
  width: 20px;
  font-size: 10px;
  color: var(--color-ink-3);
}

.top__name {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 1px;
  font-size: 12px;
  font-weight: 600;
}

.top__name small {
  font-size: 9.5px;
  font-weight: 500;
  color: var(--color-ink-3);
}

.top__xp {
  font-size: 11px;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.top__xp em {
  margin-left: 2px;
  font-size: 8.5px;
  font-style: normal;
  font-weight: 600;
  opacity: 0.7;
}

.top__empty {
  margin: 12px 0 0;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

/* ---------- 快捷 ---------- */
.quick {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 16px;
}

.quick__card {
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 18px;
  padding: 15px 17px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  color: var(--color-ink-3);
  transition:
    background var(--dur),
    transform var(--dur) var(--ease-out);
}

.quick__card:hover {
  background: rgba(255, 255, 255, 0.8);
  transform: translateY(-1px);
}

.quick__icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  border-radius: 11px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.quick__main {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 2px;
}

.quick__main b {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.quick__main small {
  overflow: hidden;
  font-size: 10px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dash-note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin: 26px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.dash-note .dot {
  margin-top: 7px;
  color: var(--color-lime-deep);
}

/* ---------- 骨架 ---------- */
.dash-loading {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.dash-loading__stats {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
}

.dash-sk-card {
  height: 128px;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.dash-loading__grid {
  display: grid;
  grid-template-columns: 1.35fr 0.85fr;
  gap: 16px;
}

.dash-loading__panel {
  height: 330px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 1180px) {
  .stat-grid,
  .dash-loading__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .dash-grid,
  .dash-loading__grid {
    grid-template-columns: 1fr;
  }

  .dash-side {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 760px) {
  .dash-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }

  .class-strip {
    flex-wrap: wrap;
  }

  .class-strip__manage {
    display: none;
  }

  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }

  .stat-card {
    padding: 15px 16px;
  }

  .stat-card__value {
    font-size: 28px;
  }

  .dash-side {
    grid-template-columns: 1fr;
  }

  .dash-papers {
    padding: 20px 18px 16px;
  }

  .paper-row {
    grid-template-columns: 44px minmax(0, 1fr) 24px;
  }

  .paper-row__due {
    display: none;
  }

  .quick {
    grid-template-columns: 1fr;
  }
}
</style>
