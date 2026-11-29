<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { classesApi } from '@/api'
import type { MyClassItem, PaperItem } from '@/api/types'
import { session } from '@/lib/session'
import {
  DEMO_ASSIGNMENTS,
  DEMO_COURSE,
  DEMO_WEAKNESS,
  DEMO_WORKBENCH,
} from '@/lib/demo'

const route = useRoute()
const router = useRouter()

type Filter = 'all' | 'todo' | 'done'

interface Row {
  id: number
  title: string
  kind: string
  questions: number
  due_at: string | null
  score?: number
  state: 'todo' | 'doing' | 'done'
}

const loading = ref(true)
const isDemo = ref(true)
const course = ref<MyClassItem>({ ...DEMO_COURSE })
const rows = ref<Row[]>(
  DEMO_ASSIGNMENTS.map((item) => ({
    id: item.id,
    title: item.title,
    kind: item.kind,
    questions: item.question_count,
    due_at: item.due_at,
    score: item.score,
    state: item.my_attempt_status === 'graded' || item.my_attempt_status === 'submitted'
      ? 'done'
      : item.my_attempt_status === 'doing'
        ? 'doing'
        : 'todo',
  })),
)
const filter = ref<Filter>('all')
const barReady = ref(false)

const filterOptions: { key: Filter; label: string }[] = [
  { key: 'all', label: '全部' },
  { key: 'todo', label: '待完成' },
  { key: 'done', label: '已完成' },
]

const weak = DEMO_WEAKNESS
const avgScore = DEMO_WORKBENCH.recent.length
  ? Math.round(
      (DEMO_WORKBENCH.recent.reduce((sum, item) => sum + item.total_score / item.full_score, 0) /
        DEMO_WORKBENCH.recent.length) *
        100,
    )
  : null

const doneCount = computed(() => rows.value.filter((row) => row.state === 'done').length)
const todoCount = computed(() => rows.value.filter((row) => row.state !== 'done').length)
const completion = computed(() =>
  rows.value.length ? Math.round((doneCount.value / rows.value.length) * 100) : 0,
)

const filtered = computed(() => {
  if (filter.value === 'todo') return rows.value.filter((row) => row.state !== 'done')
  if (filter.value === 'done') return rows.value.filter((row) => row.state === 'done')
  return rows.value
})

const courseName = computed(() => course.value.course_name || course.value.class_name || '计算机网络')

function kindLabel(kind: string): string {
  if (kind === 'homework') return '作业'
  if (kind === 'practice') return '随堂练习'
  if (kind === 'exam') return '测验'
  return '练习'
}

function dueLabel(iso: string | null): string {
  if (!iso) return '不限时'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return '不限时'
  const start = new Date()
  start.setHours(0, 0, 0, 0)
  const target = new Date(iso)
  target.setHours(0, 0, 0, 0)
  const offset = Math.round((target.getTime() - start.getTime()) / 86400000)
  const clock = `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
  if (offset === 0) return `今天 ${clock}`
  if (offset === 1) return `明天 ${clock}`
  if (offset > 1) return `${date.getMonth() + 1}/${date.getDate()} ${clock}`
  return `${date.getMonth() + 1}/${date.getDate()}`
}

function remaining(iso: string | null): string {
  if (!iso) return '自定节奏'
  const diff = new Date(iso).getTime() - Date.now()
  if (Number.isNaN(diff) || diff <= 0) return '已截止'
  const hours = Math.floor(diff / 3600000)
  if (hours >= 48) return `${Math.floor(hours / 24)} 天后`
  if (hours >= 24) return `1 天 ${hours - 24} 小时`
  const minutes = Math.floor((diff % 3600000) / 60000)
  return `${hours} 小时 ${minutes} 分`
}

function isUrgent(row: Row): boolean {
  if (!row.due_at || row.state === 'done') return false
  const diff = new Date(row.due_at).getTime() - Date.now()
  return diff > 0 && diff < 12 * 3600000
}

function mapPaper(paper: PaperItem): Row {
  const status = paper.my_attempt_status ?? ''
  return {
    id: paper.id,
    title: paper.title,
    kind: paper.kind,
    questions: paper.question_count,
    due_at: paper.due_at,
    state: status === 'graded' || status === 'submitted' ? 'done' : status === 'doing' ? 'doing' : 'todo',
  }
}

function fallbackRows(): Row[] {
  return DEMO_ASSIGNMENTS.map((item) => ({
    id: item.id,
    title: item.title,
    kind: item.kind,
    questions: item.question_count,
    due_at: item.due_at,
    score: item.score,
    state: item.my_attempt_status === 'graded' || item.my_attempt_status === 'submitted'
      ? 'done'
      : item.my_attempt_status === 'doing'
        ? 'doing'
        : 'todo',
  }))
}

function askAbout(tag: string): void {
  void router.push({
    path: '/workbench',
    query: { ask: `帮我讲讲「${tag}」，这是我最近最薄弱的地方。` },
  })
}

onMounted(async () => {
  barReady.value = true
  if (session.state.demo || !session.state.token) {
    loading.value = false
    return
  }

  try {
    const result = await classesApi.mine()
    const list = result.list ?? []
    if (!list.length) {
      loading.value = false
      return
    }
    const requested = Number(route.params.id)
    const matched =
      list.find((item) => item.class_id === requested) ??
      list.find((item) => item.is_active) ??
      list[0]
    course.value = matched
    isDemo.value = false
    if (!route.params.id || requested !== matched.class_id) {
      void router.replace(`/course/${matched.class_id}`)
    }

    const papers = await classesApi.papers(matched.class_id, 50)
    const list2 = (papers.list ?? []).filter((paper) => paper.status === 'published')
    if (list2.length) {
      rows.value = list2
        .map(mapPaper)
        .sort((left, right) => {
          if (left.state === 'done' && right.state !== 'done') return 1
          if (left.state !== 'done' && right.state === 'done') return -1
          return (
            new Date(left.due_at ?? 0).getTime() - new Date(right.due_at ?? 0).getTime()
          )
        })
    } else {
      rows.value = fallbackRows()
      isDemo.value = true
    }
  } catch {
    rows.value = fallbackRows()
    isDemo.value = true
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="page page-narrow">
    <template v-if="loading">
      <div class="hero-skeleton" />
      <div class="list-skeleton" />
    </template>

    <template v-else>
      <!-- 视觉块 1：课程身份与进度 -->
      <header class="course-hero reveal" style="--i: 0">
        <div class="course-hero__top">
          <RouterLink to="/workbench" class="course-back">
            <Icon name="arrowLeft" :size="14" />
            今日
          </RouterLink>
          <span class="course-hero__crumb">{{ course.class_name || '2026 秋季' }}</span>
          <span v-if="isDemo" class="course-hero__demo">DEMO 数据</span>
        </div>

        <div class="course-hero__main">
          <div>
            <p class="course-hero__kicker">COURSE · {{ course.class_code || 'C26A79' }}</p>
            <h1 class="course-hero__title">{{ courseName }}</h1>
            <p class="course-hero__meta">
              {{ course.teacher_name || '王老师' }}
              <span>·</span>
              学号 {{ course.roster_no || '20260107' }}
              <span>·</span>
              42 人
            </p>
          </div>

          <div class="course-hero__progress">
            <p class="course-hero__percent mono">{{ completion }}<em>%</em></p>
            <p class="course-hero__percent-label">
              {{ doneCount }} / {{ rows.length }} 份作业已完成
            </p>
          </div>
        </div>

        <div class="course-hero__stats">
          <div class="course-stat">
            <p class="course-stat__value mono">{{ todoCount }}</p>
            <p class="course-stat__label">待完成</p>
          </div>
          <div class="course-stat">
            <p class="course-stat__value mono">{{ avgScore ?? '—' }}</p>
            <p class="course-stat__label">
              平均得分<em v-if="!isDemo" class="course-stat__demo">DEMO</em>
            </p>
          </div>
          <div class="course-stat">
            <p class="course-stat__value mono">{{ weak.length }}</p>
            <p class="course-stat__label">
              薄弱知识点<em v-if="!isDemo" class="course-stat__demo">DEMO</em>
            </p>
          </div>
          <div class="course-stat course-stat--hint">
            <p class="course-stat__hint">
              <Icon name="clock" :size="14" />
              下一份：{{ rows.find((row) => row.state !== 'done')?.title ?? '暂无待办' }}
            </p>
          </div>
        </div>

        <div class="course-hero__meter">
          <span :style="{ width: `${completion}%` }" />
        </div>
        <span class="course-hero__watermark" aria-hidden="true">NET</span>
      </header>

      <!-- 视觉块 2：作业列表 -->
      <section class="assignments reveal" style="--i: 1" aria-labelledby="assignments-title">
        <div class="assignments__head">
          <div>
            <p class="eyebrow">ASSIGNMENTS · 作业与练习</p>
            <h2 id="assignments-title" class="section-title">按截止时间排好，不猜先做哪个。</h2>
          </div>
          <div class="filters" role="tablist" aria-label="筛选作业">
            <button
              v-for="item in filterOptions"
              :key="item.key"
              type="button"
              role="tab"
              :aria-selected="filter === item.key"
              :class="{ 'is-active': filter === item.key }"
              @click="filter = item.key"
            >
              {{ item.label
              }}<em>{{
                item.key === 'all' ? rows.length : item.key === 'todo' ? todoCount : doneCount
              }}</em>
            </button>
          </div>
        </div>

        <div class="rows">
          <article
            v-for="row in filtered"
            :key="row.id"
            class="row"
            :class="{ 'row--done': row.state === 'done' }"
          >
            <span class="row__status status" :class="`status--${row.state}`">
              {{ row.state === 'done' ? '已完成' : row.state === 'doing' ? '进行中' : '待完成' }}
            </span>

            <div class="row__main">
              <h3 class="row__title">{{ row.title }}</h3>
              <p class="row__meta">
                {{ kindLabel(row.kind) }}
                <span>·</span>
                {{ row.questions }} 题
                <span>·</span>
                {{ dueLabel(row.due_at) }}
              </p>
            </div>

            <div v-if="row.state === 'done'" class="row__done">
              <span v-if="row.score !== undefined" class="row__score mono">{{ row.score }}<em>/100</em></span>
              <span v-else class="row__submitted">已提交</span>
              <button class="row__action" type="button" @click="askAbout(row.title)">看讲评</button>
            </div>

            <div v-else class="row__todo">
              <p class="row__remain mono" :class="{ 'is-urgent': isUrgent(row) }">
                {{ remaining(row.due_at) }}
              </p>
              <button class="row__action row__action--go" type="button" @click="askAbout(row.title)">
                开始
                <Icon name="arrowRight" :size="13" />
              </button>
            </div>
          </article>

          <p v-if="!filtered.length" class="rows__empty">
            {{ filter === 'todo' ? '没有待完成的作业，今天可以轻一点。' : '这个分组里还没有内容。' }}
          </p>
        </div>

        <p class="assignments__note">
          <span class="dot" />
          {{ isDemo ? '演示数据：真实登录后读取当前课程的试卷列表，缺失的分数用已提交状态代替。' : '作业与完成度来自真实课程；平均分、薄弱点仍为 DEMO 占位。' }}
        </p>
      </section>

      <!-- 视觉块 3：薄弱点 -->
      <section class="weak reveal" style="--i: 2" aria-labelledby="weak-title">
        <div class="weak__head">
          <div>
            <p class="eyebrow">
              INSIGHT · 近 30 天
              <span class="eyebrow__demo">DEMO 分析</span>
            </p>
            <h2 id="weak-title" class="section-title">下一步，补最短的那块板。</h2>
            <p class="weak__lede">
              得分率按知识点聚合，只统计你真正作答过的题。越低，越值得先花 10 分钟。
            </p>
          </div>
          <button class="text-link weak__plan" type="button" @click="askAbout('三次握手与拥塞控制')">
            让小芽排个复习计划
            <Icon name="arrowRight" :size="13" />
          </button>
        </div>

        <div class="weak__body">
          <div class="weak__bars">
            <div v-for="(item, index) in weak" :key="item.tag" class="weak-row">
              <div class="weak-row__top">
                <p class="weak-row__tag">
                  <span class="weak-row__index mono">0{{ index + 1 }}</span>
                  {{ item.tag }}
                  <span v-if="index === 0" class="chip chip--lime">最需要练</span>
                </p>
                <p class="weak-row__rate mono" :class="{ 'is-low': item.rate < 60 }">{{ item.rate }}%</p>
              </div>
              <div class="weak-row__track">
                <span
                  class="weak-row__fill"
                  :class="{ 'is-low': item.rate < 60 }"
                  :style="{ width: barReady ? `${item.rate}%` : '0%', transitionDelay: `${index * 90}ms` }"
                />
              </div>
              <div class="weak-row__foot">
                <span class="weak-row__hint">
                  {{ item.rate < 50 ? '概念混淆，先回到状态迁移图' : item.rate < 70 ? '细节不稳，做 5 道判断巩固' : '基本掌握，保持手感' }}
                </span>
                <button class="weak-row__ask" type="button" @click="askAbout(item.tag)">
                  问小芽
                  <Icon name="arrowUpRight" :size="12" />
                </button>
              </div>
            </div>
          </div>

          <aside class="weak__aside">
            <p class="weak__aside-label">小芽的建议</p>
            <p class="weak__aside-title">先补 20 分钟，<br />不要一次补完。</p>
            <p class="weak__aside-text">
              三次握手和拥塞控制共享同一套「状态 + 窗口」的思维。先看握手，再用拥塞窗口做迁移，效率会更高。
            </p>
            <button class="btn btn--primary btn--sm" type="button" @click="askAbout('三次握手与拥塞控制')">
              <Icon name="sparkle" :size="14" />
              开始 20 分钟
            </button>
            <p class="weak__aside-foot">基于最近 45 次作答 · 置信度中</p>
          </aside>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
/* ---------- 块 1：深色课程头 ---------- */
.course-hero {
  position: relative;
  overflow: hidden;
  padding: 24px 30px 0;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 34px;
  background:
    radial-gradient(90% 120% at 100% 0%, rgba(154, 230, 0, 0.18), transparent 58%),
    radial-gradient(80% 110% at 0% 100%, rgba(70, 150, 140, 0.22), transparent 58%),
    linear-gradient(140deg, #122019, #0b1411 70%);
  box-shadow:
    0 34px 80px -50px rgba(10, 25, 18, 0.65),
    inset 0 1px 0 rgba(255, 255, 255, 0.08);
  color: #eef4ef;
}

.course-hero__top {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 10.5px;
  letter-spacing: 0.12em;
  color: rgba(238, 244, 239, 0.52);
}

.course-back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-right: auto;
  padding: 5px 10px 5px 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.06);
  color: rgba(238, 244, 239, 0.76);
  font-size: 11px;
  letter-spacing: 0;
  transition:
    background var(--dur),
    color var(--dur);
}

.course-back:hover {
  background: rgba(255, 255, 255, 0.11);
  color: #fff;
}

.course-hero__crumb {
  text-transform: uppercase;
}

.course-hero__demo {
  padding: 2px 7px;
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 999px;
  font-size: 8.5px;
  letter-spacing: 0.14em;
  color: rgba(238, 244, 239, 0.66);
}

.course-hero__main {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 32px;
  padding: 32px 0 26px;
}

.course-hero__kicker {
  margin: 0;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.2em;
  color: var(--color-lime);
}

.course-hero__title {
  margin: 10px 0 0;
  font-size: clamp(34px, 4.4vw, 52px);
  font-weight: 650;
  line-height: 1.04;
  letter-spacing: -0.055em;
}

.course-hero__meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 13px 0 0;
  font-size: 12px;
  color: rgba(238, 244, 239, 0.64);
}

.course-hero__meta span {
  color: rgba(238, 244, 239, 0.24);
}

.course-hero__progress {
  flex: none;
  text-align: right;
  padding-bottom: 4px;
}

.course-hero__percent {
  margin: 0;
  font-size: clamp(40px, 4.6vw, 56px);
  font-weight: 600;
  line-height: 0.9;
  letter-spacing: -0.055em;
  color: var(--color-lime);
}

.course-hero__percent em {
  margin-left: 2px;
  font-style: normal;
  font-size: 18px;
  font-weight: 500;
  color: rgba(154, 230, 0, 0.6);
}

.course-hero__percent-label {
  margin: 9px 0 0;
  font-size: 10.5px;
  letter-spacing: 0.06em;
  color: rgba(238, 244, 239, 0.56);
}

.course-hero__stats {
  display: flex;
  align-items: center;
  gap: 0;
  padding: 16px 0 18px;
  border-top: 1px solid rgba(255, 255, 255, 0.09);
}

.course-stat {
  min-width: 92px;
  padding-right: 24px;
  border-right: 1px solid rgba(255, 255, 255, 0.08);
}

.course-stat + .course-stat {
  padding-left: 24px;
}

.course-stat__value {
  margin: 0;
  font-size: 22px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.04em;
}

.course-stat__label {
  margin: 5px 0 0;
  font-size: 9.5px;
  letter-spacing: 0.1em;
  color: rgba(238, 244, 239, 0.52);
}

.course-stat__demo {
  margin-left: 5px;
  font-style: normal;
  font-size: 7px;
  letter-spacing: 0.1em;
  color: rgba(154, 230, 0, 0.7);
  vertical-align: 1px;
}

.eyebrow__demo {
  margin-left: 8px;
  padding: 2px 6px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  font-size: 8px;
  letter-spacing: 0.12em;
  color: var(--color-ink-3);
  vertical-align: 1px;
}

.course-stat--hint {
  flex: 1;
  min-width: 0;
  padding-left: 24px;
  border-right: 0;
  text-align: right;
}

.course-stat__hint {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  max-width: 100%;
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11px;
  color: rgba(238, 244, 239, 0.56);
}

.course-stat__hint svg {
  flex: none;
  color: var(--color-lime);
}

.course-hero__meter {
  height: 5px;
  margin: 0 30px 26px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  overflow: hidden;
}

.course-hero__meter span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--color-lime);
  transform-origin: left;
  animation: meter-grow 1200ms var(--ease-out) 240ms both;
}

@keyframes meter-grow {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

.course-hero__watermark {
  position: absolute;
  right: 24px;
  bottom: -18px;
  font-family: var(--font-serif);
  font-size: 120px;
  letter-spacing: -0.04em;
  color: var(--color-lime);
  opacity: 0.05;
  pointer-events: none;
  user-select: none;
}

/* ---------- 块 2：作业 ---------- */
.assignments {
  margin-top: 52px;
}

.assignments__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 28px;
  margin-bottom: 20px;
}

.section-title {
  margin: 9px 0 0;
  font-size: clamp(22px, 2.4vw, 29px);
  font-weight: 620;
  line-height: 1.22;
  letter-spacing: -0.04em;
}

.filters {
  display: flex;
  align-items: center;
  gap: 2px;
  flex: none;
  padding: 3px;
  border: 1px solid rgba(255, 255, 255, 0.75);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.52);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.9),
    0 10px 22px -20px rgba(30, 50, 60, 0.45);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
}

.filters button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 12px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: var(--color-ink-2);
  font-size: 11.5px;
  font-weight: 550;
  transition:
    background var(--dur),
    color var(--dur);
}

.filters button em {
  font-style: normal;
  font-size: 9px;
  color: var(--color-ink-3);
}

.filters button:hover {
  color: var(--color-ink);
}

.filters button.is-active {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.filters button.is-active em {
  color: rgba(238, 244, 239, 0.5);
}

.rows {
  border-top: 1px solid var(--color-line);
}

.row {
  display: flex;
  align-items: center;
  gap: 22px;
  padding: 17px 10px 17px 4px;
  border-bottom: 1px solid var(--color-line);
  transition:
    background var(--dur),
    padding var(--dur);
}

.row:hover {
  padding-left: 10px;
  padding-right: 4px;
  background: var(--color-paper-2);
}

.row__status {
  width: 74px;
  flex: none;
}

.row__main {
  flex: 1;
  min-width: 0;
}

.row__title {
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: -0.015em;
}

.row--done .row__title {
  color: var(--color-ink-2);
  font-weight: 550;
}

.row__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 4px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.row__meta span {
  color: #b8c5bc;
}

.row__todo {
  display: flex;
  align-items: center;
  gap: 18px;
  flex: none;
}

.row__remain {
  font-size: 11px;
  letter-spacing: 0.01em;
  color: var(--color-ink-3);
}

.row__remain.is-urgent {
  color: #b4553f;
  font-weight: 600;
}

.row__action {
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-2);
  white-space: nowrap;
  transition: color var(--dur);
}

.row__action:hover {
  color: var(--color-ink);
}

.row__action--go {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  height: 30px;
  padding: 0 12px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
}

.row__action--go:hover {
  background: var(--color-lime);
  color: #16200a;
}

.row__done {
  display: flex;
  align-items: center;
  gap: 16px;
  flex: none;
}

.row__score {
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.03em;
}

.row__score em {
  font-style: normal;
  font-size: 9.5px;
  font-weight: 500;
  color: var(--color-ink-3);
}

.row__submitted {
  font-size: 11px;
  color: var(--color-ink-3);
}

.rows__empty {
  padding: 40px 0;
  text-align: center;
  font-size: 12.5px;
  color: var(--color-ink-3);
}

.assignments__note {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 16px 0 0;
  font-size: 10px;
  color: var(--color-ink-3);
}

.assignments__note .dot {
  background: var(--color-ink-3);
}

/* ---------- 块 3：薄弱点 ---------- */
.weak {
  margin-top: 56px;
  padding-top: 44px;
  border-top: 1px solid var(--color-line);
}

.weak__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 28px;
  margin-bottom: 30px;
}

.weak__lede {
  max-width: 440px;
  margin: 11px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--color-ink-2);
}

.weak__plan {
  flex: none;
  padding-bottom: 4px;
}

.weak__body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 254px;
  gap: 46px;
  align-items: start;
}

.weak__bars {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.weak-row__top {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 9px;
}

.weak-row__tag {
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 0;
  font-size: 13px;
  font-weight: 550;
}

.weak-row__index {
  font-size: 9.5px;
  font-weight: 600;
  color: var(--color-ink-3);
}

.weak-row__rate {
  font-size: 15px;
  font-weight: 600;
  letter-spacing: -0.03em;
}

.weak-row__rate.is-low {
  color: #b4553f;
}

.weak-row__track {
  height: 8px;
  border-radius: 999px;
  background: var(--color-line-soft);
  overflow: hidden;
}

.weak-row__fill {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--color-ink);
  transition: width 900ms var(--ease-out);
}

.weak-row__fill.is-low {
  background: var(--color-lime);
}

.weak-row__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 8px;
}

.weak-row__hint {
  font-size: 10px;
  color: var(--color-ink-3);
}

.weak-row__ask {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  flex: none;
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--color-ink-2);
  transition: color var(--dur);
}

.weak-row__ask:hover {
  color: var(--color-lime-deep);
}

.weak__aside {
  padding: 22px 22px 20px;
  border-radius: 28px;
  background:
    radial-gradient(120% 120% at 100% 0%, rgba(154, 230, 0, 0.2), transparent 60%),
    linear-gradient(140deg, rgba(255, 255, 255, 0.8), rgba(243, 249, 231, 0.62));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.72),
    0 24px 50px -40px rgba(80, 120, 60, 0.4);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}

.weak__aside-label {
  margin: 0;
  font-size: 9px;
  font-weight: 650;
  letter-spacing: 0.16em;
  color: var(--color-lime-deep);
}

.weak__aside-title {
  margin: 11px 0 0;
  font-size: 20px;
  font-weight: 620;
  line-height: 1.32;
  letter-spacing: -0.035em;
}

.weak__aside-text {
  margin: 11px 0 16px;
  font-size: 11.5px;
  line-height: 1.75;
  color: #4a5a50;
}

.weak__aside-foot {
  margin: 12px 0 0;
  font-size: 9px;
  letter-spacing: 0.02em;
  color: #5f6d63;
}

/* ---------- 骨架 ---------- */
.hero-skeleton {
  height: 330px;
  border-radius: 32px;
  background: linear-gradient(100deg, #e2eae4 30%, #f2f6f2 50%, #e2eae4 70%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

.list-skeleton {
  height: 300px;
  margin-top: 52px;
  border-radius: 22px;
  background: linear-gradient(100deg, #e6ede8 30%, #f2f6f2 50%, #e6ede8 70%);
  background-size: 220% 100%;
  animation: shimmer 1.4s linear infinite;
}

@keyframes shimmer {
  to {
    background-position: -120% 0;
  }
}

/* ---------- 响应式 ---------- */
@media (max-width: 900px) {
  .course-hero {
    padding: 18px 20px 0;
    border-radius: 24px;
  }

  .course-hero__main {
    flex-direction: column;
    align-items: flex-start;
    gap: 22px;
    padding: 24px 0 22px;
  }

  .course-hero__progress {
    text-align: left;
  }

  .course-hero__percent {
    font-size: 40px;
  }

  .course-hero__percent-label {
    margin-top: 6px;
  }

  .course-hero__stats {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 14px;
  }

  .course-stat {
    min-width: 0;
    padding: 0;
    border-right: 0;
  }

  .course-stat + .course-stat {
    padding-left: 0;
  }

  .course-stat--hint {
    display: none;
  }

  .course-stat__value {
    font-size: 19px;
  }

  .course-hero__meter {
    margin: 0 20px 22px;
  }

  .course-hero__watermark {
    font-size: 84px;
    right: 14px;
    bottom: -10px;
  }

  .assignments {
    margin-top: 38px;
  }

  .assignments__head {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }

  .filters {
    align-self: stretch;
  }

  .filters button {
    flex: 1;
    justify-content: center;
  }

  .row {
    flex-wrap: wrap;
    gap: 8px 14px;
    padding: 15px 2px;
  }

  .row:hover {
    padding-left: 2px;
    padding-right: 2px;
  }

  .row__main {
    order: 1;
    flex-basis: 100%;
  }

  .row__status {
    width: auto;
    order: 2;
    font-size: 10.5px;
  }

  .row__todo,
  .row__done {
    order: 3;
    margin-left: auto;
  }

  .row__title {
    white-space: normal;
    font-size: 13.5px;
  }

  .row__remain {
    font-size: 10.5px;
  }

  .row__action--go {
    height: 27px;
  }

  .weak {
    margin-top: 40px;
    padding-top: 32px;
  }

  .weak__head {
    flex-direction: column;
    align-items: flex-start;
    gap: 14px;
    margin-bottom: 24px;
  }

  .weak__plan {
    padding-bottom: 0;
  }

  .weak__body {
    grid-template-columns: 1fr;
    gap: 30px;
  }

  .weak__aside {
    padding: 18px;
  }
}
</style>
