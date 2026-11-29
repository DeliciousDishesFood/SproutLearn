<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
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
const errorText = ref('')
const course = ref<MyClassItem | null>(null)
const papers = ref<PaperListItem[]>([])
const attempts = ref<AttemptListItem[]>([])
const starting = ref<number | null>(null)
const filter = ref<'all' | 'todo' | 'done'>('all')

interface PaperRow {
  paper: PaperListItem
  attempt: AttemptListItem | null
}

const selectedId = computed(() => {
  const raw = route.query.paper
  const value = Array.isArray(raw) ? raw[0] : raw
  return value ? Number(value) : null
})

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

function isDoing(row: PaperRow): boolean {
  return row.attempt?.status === 'doing' || row.paper.my_attempt_status === 'doing'
}

const todoRows = computed(() => rows.value.filter((row) => !isDone(row)))
const doneRows = computed(() => rows.value.filter((row) => isDone(row)))
const selectedRow = computed(() => rows.value.find((row) => row.paper.id === selectedId.value) ?? null)

const visibleTodo = computed(() => (filter.value === 'done' ? [] : todoRows.value))
const visibleDone = computed(() => (filter.value === 'todo' ? [] : doneRows.value))

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不是当前激活班，请先切换班级'
  if (code === 40305) return '这门课程已归档，暂停使用'
  if (code === 40916) return '尚未加入这门课程'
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
      errorText.value = '没有找到这门课程，可能已退课或班级已删除'
      return
    }
    course.value = target
    if (session.activeClassId.value !== target.class_id) {
      await session.ensureActiveClass(target.class_id)
      await uiStore.loadClasses(true)
    }

    const [paperResult, attemptResult] = await Promise.allSettled([
      classesApi.papers(target.class_id, 100),
      attemptsApi.mine({ page: 1, page_size: 50 }),
    ])
    if (paperResult.status === 'fulfilled') papers.value = paperResult.value.list ?? []
    else errorText.value = messageOf(paperResult.reason, '作业加载失败')
    attempts.value = attemptResult.status === 'fulfilled' ? (attemptResult.value.list ?? []) : []
    await nextTick()
    scrollToSelected()
  } catch (cause) {
    errorText.value = messageOf(cause, '作业加载失败')
  } finally {
    loading.value = false
  }
}

function scrollToSelected(): void {
  if (!selectedId.value) return
  const node = document.getElementById(`paper-${selectedId.value}`)
  if (!node) return
  node.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

function scoreOf(row: PaperRow): number | null {
  if (!row.attempt || row.attempt.status !== 'submitted') return null
  return rateOf(row.attempt.total_score, row.attempt.full_score)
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

watch(selectedId, () => {
  if (!loading.value) scrollToSelected()
})

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page page-narrow homework">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/student/courses">我的课程</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink :to="`/student/courses/${classId}`">{{ course?.course_name || '课程' }}</RouterLink>
      <span class="crumb__sep">/</span>
      <span>作业</span>
    </nav>

    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">HOMEWORK · 作业</p>
        <h1 class="page-title">把要交的排好队。</h1>
        <p class="page-sub">
          {{ course?.class_name || '当前班级' }} · 共 {{ papers.length }} 份作业，{{ todoRows.length }} 份还没交。
          点击任意一份即可开始或继续作答。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink :to="`/student/courses/${classId}`" class="btn btn--ghost btn--sm">
          课程概览
          <Icon name="arrowUpRight" :size="13" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="homework__loading" aria-label="作业加载中">
      <span class="sk-line" style="width: 30%; height: 18px" />
      <div class="homework__sk-list">
        <span v-for="index in 3" :key="index" class="homework__sk-row" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">作业没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <template v-else>
      <!-- 从工作台或通知带着 ?paper= 进来：把这一份单独提出来 -->
      <section
        v-if="selectedRow"
        class="focus reveal"
        :class="{ 'is-done': isDone(selectedRow) }"
        aria-label="当前选中的作业"
      >
        <div class="focus__main">
          <p class="focus__label">
            <span class="dot" />
            {{ isDone(selectedRow) ? '已提交的这份' : isDoing(selectedRow) ? '继续这份' : '你点开的这份' }}
          </p>
          <h2 class="focus__title">{{ selectedRow.paper.title }}</h2>
          <p class="focus__meta">
            {{ paperKindLabel(selectedRow.paper.kind) }} · {{ selectedRow.paper.question_count }} 题 ·
            {{ selectedRow.paper.total_score }} 分
            <template v-if="selectedRow.paper.duration_minutes">
              · {{ selectedRow.paper.duration_minutes }} 分钟
            </template>
          </p>
          <p class="focus__due" :class="{ 'is-urgent': dueUrgent(selectedRow.paper.due_at_utc) && !isDone(selectedRow) }">
            <Icon name="clock" :size="13" />
            {{ isDone(selectedRow) ? '截止于' : dueText(selectedRow.paper.due_at_utc) }}
            <span class="mono">{{ formatDateTime(selectedRow.paper.due_at_utc) }}</span>
          </p>
        </div>

        <div class="focus__side">
          <div v-if="scoreOf(selectedRow) !== null" class="focus__score">
            <span class="focus__score-value mono">{{ scoreOf(selectedRow) }}<em>%</em></span>
            <span class="focus__score-label">得分率</span>
          </div>
          <button
            type="button"
            class="btn"
            :class="isDone(selectedRow) ? 'btn--ghost' : 'btn--ink'"
            :disabled="starting === selectedRow.paper.id"
            @click="openPaper(selectedRow)"
          >
            {{ isDone(selectedRow) ? '查看结果' : isDoing(selectedRow) ? '继续作答' : '开始作答' }}
            <Icon :name="isDone(selectedRow) ? 'chart' : 'arrowRight'" :size="14" />
          </button>
        </div>
      </section>

      <div class="toolbar reveal" style="--i: 1">
        <div class="seg" role="tablist" aria-label="筛选作业">
          <button
            type="button"
            class="seg__btn"
            :class="{ 'is-on': filter === 'all' }"
            role="tab"
            :aria-selected="filter === 'all'"
            @click="filter = 'all'"
          >
            全部 <span class="seg__count mono">{{ rows.length }}</span>
          </button>
          <button
            type="button"
            class="seg__btn"
            :class="{ 'is-on': filter === 'todo' }"
            role="tab"
            :aria-selected="filter === 'todo'"
            @click="filter = 'todo'"
          >
            待完成 <span class="seg__count mono">{{ todoRows.length }}</span>
          </button>
          <button
            type="button"
            class="seg__btn"
            :class="{ 'is-on': filter === 'done' }"
            role="tab"
            :aria-selected="filter === 'done'"
            @click="filter = 'done'"
          >
            已提交 <span class="seg__count mono">{{ doneRows.length }}</span>
          </button>
        </div>
      </div>

      <div v-if="!rows.length" class="state-card">
        <span class="state-card__icon"><Icon name="book" :size="19" /></span>
        <p class="state-card__title">这门课还没有作业</p>
        <p class="state-card__sub">老师发布后，作业会按截止时间出现在这里。</p>
      </div>

      <template v-else>
        <section v-if="visibleTodo.length" class="group reveal" style="--i: 2">
          <div class="group__head">
            <h2 class="group__title">要交的</h2>
            <span class="group__count mono">{{ visibleTodo.length }}</span>
          </div>
          <ol class="paper-list">
            <li
              v-for="row in visibleTodo"
              :id="`paper-${row.paper.id}`"
              :key="row.paper.id"
              class="paper"
              :class="{
                'is-target': row.paper.id === selectedId,
                'is-doing': isDoing(row),
                'is-expired': row.paper.expired,
              }"
            >
              <span class="paper__flag">
                <span class="paper__kind">{{ paperKindLabel(row.paper.kind) }}</span>
              </span>
              <button type="button" class="paper__body" @click="openPaper(row)">
                <span class="paper__title">{{ row.paper.title }}</span>
                <span class="paper__meta">
                  {{ row.paper.question_count }} 题 · {{ row.paper.total_score }} 分
                  <template v-if="row.paper.duration_minutes"> · {{ row.paper.duration_minutes }} 分钟</template>
                </span>
              </button>
              <div class="paper__due" :class="{ 'is-urgent': dueUrgent(row.paper.due_at_utc) }">
                <span class="paper__due-main">{{ dueText(row.paper.due_at_utc) }}</span>
                <span class="paper__due-date">{{ formatDateTime(row.paper.due_at_utc) }}</span>
              </div>
              <button
                type="button"
                class="btn btn--sm paper__cta"
                :class="isDoing(row) ? 'btn--ink' : 'btn--ghost'"
                :disabled="starting === row.paper.id"
                @click="openPaper(row)"
              >
                {{
                  starting === row.paper.id
                    ? '打开中…'
                    : isDoing(row)
                      ? '继续'
                      : row.paper.expired
                        ? '已截止'
                        : '开始'
                }}
                <Icon v-if="starting !== row.paper.id" name="arrowRight" :size="13" />
              </button>
            </li>
          </ol>
        </section>

        <section v-if="visibleDone.length" class="group reveal" style="--i: 3">
          <div class="group__head">
            <h2 class="group__title">已交与已截止</h2>
            <span class="group__count mono">{{ visibleDone.length }}</span>
          </div>
          <ol class="paper-list paper-list--muted">
            <li
              v-for="row in visibleDone"
              :id="`paper-${row.paper.id}`"
              :key="row.paper.id"
              class="paper"
              :class="{ 'is-target': row.paper.id === selectedId, 'is-done': isDone(row) }"
            >
              <span class="paper__flag">
                <span class="paper__kind">{{ paperKindLabel(row.paper.kind) }}</span>
              </span>
              <button type="button" class="paper__body" @click="openPaper(row)">
                <span class="paper__title">{{ row.paper.title }}</span>
                <span class="paper__meta">
                  {{ row.paper.question_count }} 题 · {{ row.paper.total_score }} 分
                  <template v-if="row.attempt?.submitted_at">
                    · 提交于 {{ formatDateTime(row.attempt.submitted_at) }}
                  </template>
                </span>
              </button>
              <div class="paper__due">
                <span class="tone" :class="isDone(row) ? 'tone--lime' : 'tone--plain'">
                  {{ isDone(row) ? '已提交' : '已截止' }}
                </span>
              </div>
              <div class="paper__score">
                <template v-if="scoreOf(row) !== null">
                  <span class="paper__score-value mono">{{ scoreOf(row) }}<em>%</em></span>
                </template>
                <button
                  v-else
                  type="button"
                  class="text-link"
                  @click="openPaper(row)"
                >
                  查看
                  <Icon name="arrowRight" :size="12" />
                </button>
              </div>
            </li>
          </ol>
        </section>

        <div v-if="!visibleTodo.length && !visibleDone.length" class="state-card">
          <span class="state-card__icon"><Icon name="check" :size="19" /></span>
          <p class="state-card__title">这个筛选下没有作业</p>
          <p class="state-card__sub">切回“全部”看看其他作业。</p>
        </div>
      </template>

      <p class="homework__note reveal" style="--i: 4">
        <span class="dot" />
        这份清单直接来自 /classes/{id}/papers；带 ?paper= 进入时，目标作业会被高亮并滚动到视野中间。
      </p>
    </template>
  </div>
</template>

<style scoped>
.homework {
  padding-bottom: 96px;
}

/* ---------- 选中作业 ---------- */
.focus {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 30px;
  margin-bottom: 30px;
  border-radius: 24px;
  padding: 24px 28px;
  background:
    radial-gradient(90% 130% at 0% 0%, rgba(154, 230, 0, 0.1), transparent 55%),
    rgba(255, 255, 255, 0.72);
  box-shadow:
    inset 0 0 0 1px var(--color-lime-line),
    var(--shadow-card);
  scroll-margin-top: 90px;
}

.focus.is-done {
  box-shadow:
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
}

.focus__label {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: 10px;
  font-weight: 650;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--color-lime-deep);
}

.focus__title {
  margin: 8px 0 0;
  font-size: 22px;
  font-weight: 650;
  letter-spacing: -0.03em;
}

.focus__meta {
  margin: 7px 0 0;
  font-size: 12px;
  color: var(--color-ink-3);
}

.focus__due {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 10px 0 0;
  font-size: 12px;
  color: var(--color-ink-2);
}

.focus__due.is-urgent {
  color: #a35b00;
}

.focus__side {
  display: flex;
  align-items: center;
  gap: 22px;
  flex: none;
}

.focus__score {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
}

.focus__score-value {
  font-size: 26px;
  font-weight: 600;
  line-height: 1;
  color: var(--color-lime-deep);
}

.focus__score-value em {
  font-size: 11px;
  font-style: normal;
}

.focus__score-label {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

/* ---------- 工具条 ---------- */
.toolbar {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 22px;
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
  padding: 0 13px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition: background var(--dur), color var(--dur);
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

/* ---------- 分组 ---------- */
.group + .group {
  margin-top: 34px;
}

.group__head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 12px;
}

.group__title {
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  letter-spacing: 0.01em;
}

.group__count {
  font-size: 11px;
  color: var(--color-ink-3);
}

.paper-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.paper {
  position: relative;
  display: grid;
  grid-template-columns: 58px minmax(0, 1fr) 130px 92px;
  align-items: center;
  gap: 18px;
  border-radius: 18px;
  padding: 16px 20px;
  background: rgba(255, 255, 255, 0.66);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
  scroll-margin-top: 90px;
  transition:
    box-shadow var(--dur),
    transform var(--dur) var(--ease-out),
    background var(--dur);
}

.paper:hover {
  transform: translateY(-1px);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line),
    var(--shadow-card);
}

.paper.is-target {
  margin-top: 10px;
  background: rgba(255, 255, 255, 0.9);
  box-shadow:
    inset 0 0 0 2px var(--color-lime),
    var(--shadow-card);
}

.paper.is-target::before {
  content: '你点开的这一份';
  position: absolute;
  top: -9px;
  left: 18px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--color-lime);
  color: #16200a;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.04em;
}

.paper.is-expired {
  opacity: 0.72;
}

.paper-list--muted .paper__title {
  color: var(--color-ink-2);
}

.paper__flag {
  display: flex;
  align-items: center;
}

.paper__kind {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 25px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: 10.5px;
  font-weight: 650;
  color: var(--color-ink-2);
}

.paper__body {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 5px;
  border: 0;
  background: transparent;
  text-align: left;
}

.paper__title {
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.paper__meta {
  font-size: 11px;
  color: var(--color-ink-3);
}

.paper__due {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

.paper__due-main {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.paper__due.is-urgent .paper__due-main {
  color: #a35b00;
}

.paper__due-date {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.paper__cta {
  justify-self: end;
}

.paper__score {
  display: flex;
  justify-content: flex-end;
}

.paper__score-value {
  font-size: 16px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.paper__score-value em {
  font-size: 10px;
  font-style: normal;
}

/* ---------- 骨架 ---------- */
.homework__loading {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.homework__sk-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.homework__sk-row {
  height: 74px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.homework__note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin: 30px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.homework__note .dot {
  margin-top: 7px;
  color: var(--color-lime-deep);
}

@media (max-width: 760px) {
  .focus {
    flex-direction: column;
    align-items: flex-start;
    gap: 18px;
    padding: 22px 20px;
  }

  .focus__side {
    width: 100%;
    justify-content: space-between;
  }

  .toolbar {
    justify-content: flex-start;
  }

  .paper {
    grid-template-columns: 46px minmax(0, 1fr) auto;
    grid-template-areas:
      'flag body cta'
      'due due score';
    gap: 10px 12px;
    padding: 15px 16px;
  }

  .paper__flag {
    grid-area: flag;
  }

  .paper__body {
    grid-area: body;
  }

  .paper__due {
    grid-area: due;
    flex-direction: row;
    align-items: baseline;
    gap: 8px;
  }

  .paper__cta {
    grid-area: cta;
    height: 32px;
    padding: 0 12px;
  }

  .paper__score {
    grid-area: score;
  }
}
</style>
