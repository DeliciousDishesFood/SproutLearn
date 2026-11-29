<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import StudentReportExport from '@/components/business/StudentReportExport.vue'
import { attemptsApi, classesApi, papersApi } from '@/api'
import type { AttemptListItem, MyClassItem, PaperListItem } from '@/api/types'
import { session } from '@/lib/session'
import { uiStore } from '@/stores/ui'
import { toast } from '@/composables/useToast'
import {
  dueText,
  dueUrgent,
  formatDateTime,
  paperKindLabel,
  rateOf,
} from '@/lib/format'

const route = useRoute()
const router = useRouter()

const classId = computed(() => Number(route.params.classId))

const loading = ref(true)
const activating = ref(false)
const errorText = ref('')
const course = ref<MyClassItem | null>(null)
const papers = ref<PaperListItem[]>([])
const attempts = ref<AttemptListItem[]>([])
const filter = ref<'all' | 'todo' | 'done'>('all')
const starting = ref<number | null>(null)

interface PaperRow {
  paper: PaperListItem
  attempt: AttemptListItem | null
}

const rows = computed<PaperRow[]>(() =>
  papers.value
    .map((paper) => ({
      paper,
      attempt: attempts.value.find((item) => item.paper_id === paper.id) ?? null,
    }))
    .sort((a, b) => {
      const left = a.paper.due_at_utc ?? a.paper.due_at ?? '9999'
      const right = b.paper.due_at_utc ?? b.paper.due_at ?? '9999'
      return left.localeCompare(right)
    }),
)

function isDone(row: PaperRow): boolean {
  return row.attempt?.status === 'submitted' || row.paper.my_attempt_status === 'submitted'
}

const todoRows = computed(() => rows.value.filter((row) => !isDone(row)))
const doneRows = computed(() => rows.value.filter((row) => isDone(row)))

const visibleRows = computed(() => {
  if (filter.value === 'todo') return todoRows.value
  if (filter.value === 'done') return doneRows.value
  return rows.value
})

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不是当前激活班，请先切换班级'
  if (code === 40305) return '这门课程已归档，暂停使用'
  if (code === 40916) return '尚未加入这门课程'
  if (code === 40401 || code === 40400) return '没有找到这门课程'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const mine = await classesApi.mine()
    const target = (mine.list ?? []).find((item) => item.class_id === classId.value) ?? null
    if (!target) {
      course.value = null
      errorText.value = '没有找到这门课程，可能已退课或班级已删除'
      return
    }
    course.value = target

    // 直达非激活班的课程页：用户已经明确选择了这门课，按唯一入口 activate 后再拉数据。
    if (session.activeClassId.value !== target.class_id) {
      activating.value = true
      await session.ensureActiveClass(target.class_id)
      await uiStore.loadClasses(true)
      activating.value = false
    }

    const [paperResult, attemptResult] = await Promise.allSettled([
      classesApi.papers(target.class_id, 100),
      attemptsApi.mine({ page: 1, page_size: 50 }),
    ])
    if (paperResult.status === 'fulfilled') papers.value = paperResult.value.list ?? []
    else {
      papers.value = []
      errorText.value = messageOf(paperResult.reason, '作业加载失败')
    }
    attempts.value = attemptResult.status === 'fulfilled' ? (attemptResult.value.list ?? []) : []
  } catch (cause) {
    errorText.value = messageOf(cause, '课程加载失败')
  } finally {
    activating.value = false
    loading.value = false
  }
}

function scoreOf(row: PaperRow): number | null {
  if (!row.attempt || row.attempt.status !== 'submitted') return null
  return rateOf(row.attempt.total_score, row.attempt.full_score)
}

function rowState(row: PaperRow): string {
  if (isDone(row)) return '已提交'
  if (row.paper.my_attempt_status === 'doing' || row.attempt?.status === 'doing') return '作答中'
  if (row.paper.expired) return '已截止'
  return '待完成'
}

async function openPaper(row: PaperRow): Promise<void> {
  if (starting.value !== null) return
  const existing = row.attempt
  if (existing) {
    await router.push(
      existing.status === 'submitted'
        ? `/student/attempts/${existing.id}/result`
        : `/student/attempts/${existing.id}`,
    )
    return
  }

  starting.value = row.paper.id
  try {
    const started = await papersApi.startAttempt(row.paper.id)
    const id = started.id ?? started.attempt_id
    if (!id) throw new Error('没有拿到作答编号')
    await router.push(
      started.status === 'submitted'
        ? `/student/attempts/${id}/result`
        : `/student/attempts/${id}`,
    )
  } catch (cause) {
    toast.error(messageOf(cause, '无法开始作答'))
  } finally {
    starting.value = null
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page course-page">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/student/courses">我的课程</RouterLink>
      <span class="crumb__sep">/</span>
      <span>{{ course?.class_name || '课程' }}</span>
    </nav>

    <div v-if="loading" class="course-loading" aria-label="课程加载中">
      <span class="sk-line" style="width: 28%" />
      <span class="sk-line" style="width: 56%; height: 34px" />
      <span class="sk-line" style="width: 42%" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">课程没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <template v-else-if="course">
      <header class="course-hero panel-glass reveal" style="--i: 1">
        <div class="course-hero__main">
          <p class="eyebrow">{{ course.class_code || 'COURSE' }} · {{ course.class_name }}</p>
          <h1 class="course-hero__title">{{ course.course_name || course.class_name }}</h1>
          <p class="course-hero__meta">
            <span>
              <Icon name="user" :size="13" />
              {{ course.teacher_name || '任课教师' }}
            </span>
            <span class="course-hero__sep">·</span>
            <span class="mono">学号 {{ course.roster_no || '—' }}</span>
            <span class="course-hero__sep">·</span>
            <span>本学期在读</span>
          </p>
        </div>

        <div class="course-hero__stats">
          <div class="course-stat">
            <span class="course-stat__value mono">{{ todoRows.length }}</span>
            <span class="course-stat__label">待完成</span>
          </div>
          <div class="course-stat">
            <span class="course-stat__value mono">{{ doneRows.length }}</span>
            <span class="course-stat__label">已提交</span>
          </div>
          <div class="course-stat">
            <span class="course-stat__value mono">{{ papers.length }}</span>
            <span class="course-stat__label">全部</span>
          </div>
        </div>

        <RouterLink
          :to="`/student/courses/${classId}/homework`"
          class="btn btn--ink course-hero__cta"
        >
          查看作业页
          <Icon name="arrowRight" :size="14" />
        </RouterLink>
      </header>

      <section class="work-list reveal" style="--i: 2" aria-labelledby="work-title">
        <div class="work-list__head">
          <div>
            <p class="eyebrow">ASSIGNMENTS · 作业与练习</p>
            <h2 id="work-title" class="work-list__title">按截止时间排好，先交最近的一份。</h2>
          </div>

          <div class="seg" role="tablist" aria-label="筛选作业">
            <button
              v-for="item in [
                { key: 'all', label: '全部', count: papers.length },
                { key: 'todo', label: '待完成', count: todoRows.length },
                { key: 'done', label: '已提交', count: doneRows.length },
              ]"
              :key="item.key"
              type="button"
              class="seg__btn"
              :class="{ 'is-on': filter === item.key }"
              role="tab"
              :aria-selected="filter === item.key"
              @click="filter = item.key as 'all' | 'todo' | 'done'"
            >
              {{ item.label }}
              <span class="seg__count mono">{{ item.count }}</span>
            </button>
          </div>
        </div>

        <ol v-if="visibleRows.length" class="work-rows">
          <li v-for="row in visibleRows" :key="row.paper.id" class="work-row">
            <div class="work-row__kind" :class="`is-${row.paper.kind}`">
              <span>{{ paperKindLabel(row.paper.kind) }}</span>
            </div>

            <button type="button" class="work-row__body" @click="openPaper(row)">
              <span class="work-row__title">{{ row.paper.title }}</span>
              <span class="work-row__meta">
                {{ row.paper.question_count }} 题 · {{ row.paper.total_score }} 分
                <template v-if="row.paper.duration_minutes">
                  · {{ row.paper.duration_minutes }} 分钟
                </template>
              </span>
            </button>

            <div class="work-row__due" :class="{ 'is-urgent': dueUrgent(row.paper.due_at_utc) && !isDone(row) }">
              <span class="work-row__due-label">{{ isDone(row) ? '截止' : dueText(row.paper.due_at_utc) }}</span>
              <span class="work-row__due-date">{{ formatDateTime(row.paper.due_at_utc) }}</span>
            </div>

            <div class="work-row__state">
              <span
                class="tone"
                :class="
                  isDone(row)
                    ? 'tone--lime'
                    : rowState(row) === '已截止'
                      ? 'tone--danger'
                      : rowState(row) === '作答中'
                        ? 'tone--warn'
                        : 'tone--plain'
                "
              >
                {{ rowState(row) }}
              </span>
              <span v-if="scoreOf(row) !== null" class="work-row__score mono">{{ scoreOf(row) }}<em>%</em></span>
            </div>

            <button
              type="button"
              class="work-row__go"
              :aria-label="isDone(row) ? '查看结果' : '开始作答'"
              :disabled="starting === row.paper.id"
              @click="openPaper(row)"
            >
              <Icon v-if="starting !== row.paper.id" :name="isDone(row) ? 'chart' : 'arrowRight'" :size="15" />
              <span v-else class="spinner" aria-hidden="true" />
            </button>
          </li>
        </ol>

        <div v-else class="state-card work-list__empty">
          <span class="state-card__icon"><Icon name="check" :size="19" /></span>
          <p class="state-card__title">
            {{ filter === 'todo' ? '待完成清空了。' : filter === 'done' ? '还没有提交记录。' : '这门课还没有作业。' }}
          </p>
          <p class="state-card__sub">
            {{ filter === 'todo' ? '最近没有要交的作业，可以回工作台看看学习节奏。' : '老师发布作业后，会按截止时间出现在这里。' }}
          </p>
        </div>
      </section>

      <StudentReportExport
        :class-id="classId"
        :course-label="course.course_name || course.class_name || '本课程'"
      />

      <p class="course-page__note reveal" style="--i: 4">
        <span class="dot" />
        {{ activating ? '正在切换课程…' : '作业状态来自 /classes/{id}/papers 的 my_attempt_status；得分来自 /attempts/mine，点击行即可继续或查看结果。' }}
      </p>
    </template>
  </div>
</template>

<style scoped>
.course-page {
  padding-bottom: 96px;
}

/* ---------- 头图 ---------- */
.course-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 36px;
  padding: 30px 34px;
  border-radius: 28px;
}

.course-hero__main {
  min-width: 0;
}

.course-hero__title {
  margin: 10px 0 0;
  font-size: clamp(30px, 3.4vw, 42px);
  font-weight: 650;
  line-height: 1.1;
  letter-spacing: -0.05em;
}

.course-hero__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
  margin: 14px 0 0;
  font-size: 12.5px;
  color: var(--color-ink-2);
}

.course-hero__meta > span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.course-hero__sep {
  color: var(--color-line);
}

.course-hero__stats {
  display: flex;
  gap: 30px;
  padding: 0 10px;
}

.course-stat {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.course-stat__value {
  font-size: 26px;
  font-weight: 600;
  line-height: 1;
}

.course-stat__label {
  font-size: 11px;
  color: var(--color-ink-3);
}

.course-hero__cta {
  flex: none;
}

/* ---------- 列表 ---------- */
.work-list {
  margin-top: 40px;
}

.work-list__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
  margin-bottom: 16px;
}

.work-list__title {
  margin: 8px 0 0;
  font-size: 20px;
  font-weight: 650;
  letter-spacing: -0.03em;
}

.seg {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
}

.seg__btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 30px;
  padding: 0 12px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition:
    background var(--dur),
    color var(--dur);
}

.seg__btn:hover {
  color: var(--color-ink);
}

.seg__btn.is-on {
  background: var(--color-paper-2);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(13, 23, 18, 0.08);
}

.seg__count {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.work-rows {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
  overflow: hidden;
}

.work-row {
  display: grid;
  grid-template-columns: 64px minmax(0, 1fr) 136px 128px 34px;
  align-items: center;
  gap: 18px;
  padding: 16px 20px;
  transition: background var(--dur);
}

.work-row + .work-row {
  border-top: 1px solid var(--color-line-soft);
}

.work-row:hover {
  background: rgba(154, 230, 0, 0.045);
}

.work-row__kind {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 26px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 650;
  background: rgba(19, 26, 21, 0.045);
  color: var(--color-ink-2);
}

.work-row__kind.is-exam {
  background: #fdf1ef;
  color: var(--color-danger);
}

.work-row__kind.is-homework {
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.work-row__body {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 5px;
  border: 0;
  background: transparent;
  text-align: left;
}

.work-row__title {
  overflow: hidden;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.work-row__meta {
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.work-row__due {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.work-row__due-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.work-row__due.is-urgent .work-row__due-label {
  color: #a35b00;
}

.work-row__due-date {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.work-row__state {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.work-row__score {
  font-size: 17px;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.work-row__score em {
  font-size: 10px;
  font-style: normal;
  font-weight: 500;
}

.work-row__go {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--color-ink-3);
  transition:
    background var(--dur),
    color var(--dur);
}

.work-row:hover .work-row__go {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.work-row__go:disabled {
  opacity: 0.4;
}

.spinner {
  width: 13px;
  height: 13px;
  border: 1.5px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.work-list__empty {
  min-height: 220px;
}

/* ---------- 骨架 / 说明 ---------- */
.course-loading {
  display: flex;
  flex-direction: column;
  gap: 16px;
  border-radius: 28px;
  padding: 34px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.course-page__note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin: 28px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.course-page__note .dot {
  margin-top: 7px;
  color: var(--color-lime-deep);
}

@media (max-width: 1080px) {
  .course-hero {
    grid-template-columns: 1fr;
    gap: 20px;
  }

  .course-hero__stats {
    order: 2;
    grid-column: 1 / -1;
    padding: 18px 0 0;
    border-top: 1px solid var(--color-line-soft);
  }

  .course-hero__cta {
    order: 3;
    justify-self: flex-start;
  }
}

@media (max-width: 760px) {
  .page-head__main {
    min-width: 0;
  }

  .work-list__head {
    flex-direction: column;
    align-items: flex-start;
    gap: 14px;
  }

  .work-rows {
    gap: 10px;
    background: transparent;
    box-shadow: none;
    overflow: visible;
  }

  .work-row {
    grid-template-columns: 52px minmax(0, 1fr) auto;
    grid-template-areas:
      'kind body go'
      'due due state';
    gap: 10px 12px;
    padding: 16px 18px;
    border-radius: 18px;
    background: rgba(255, 255, 255, 0.62);
    box-shadow: inset 0 0 0 1px var(--color-line-soft);
  }

  .work-row + .work-row {
    border-top: 0;
  }

  .work-row__kind {
    grid-area: kind;
  }

  .work-row__body {
    grid-area: body;
  }

  .work-row__go {
    grid-area: go;
  }

  .work-row__due {
    grid-area: due;
    flex-direction: row;
    align-items: baseline;
    gap: 8px;
  }

  .work-row__state {
    grid-area: state;
  }

  .course-hero {
    grid-template-columns: 1fr;
    gap: 20px;
    padding: 24px 22px;
  }

  .course-hero__stats {
    grid-column: auto;
    gap: 26px;
    padding-top: 16px;
  }

  .course-hero__cta {
    justify-self: flex-start;
  }
}
</style>
