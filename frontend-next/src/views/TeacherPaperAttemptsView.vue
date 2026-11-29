<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { classesApi, papersApi } from '@/api'
import type { ClassDetail, PaperDetail, TeacherAttemptRow } from '@/api/types'
import { uiStore } from '@/stores/ui'
import {
  attemptStatusLabel,
  formatDateTime,
  paperKindLabel,
  paperStatusLabel,
  rateOf,
} from '@/lib/format'

const route = useRoute()
const paperId = computed(() => Number(route.params.paperId))

const loading = ref(true)
const errorText = ref('')
const paper = ref<PaperDetail | null>(null)
const detail = ref<ClassDetail | null>(null)
const rows = ref<TeacherAttemptRow[]>([])
const apiTotal = ref(0)
const truncated = ref(false)

type FilterKey = 'all' | 'review' | 'submitted' | 'graded' | 'doing'
const filter = ref<FilterKey>('all')
const page = ref(1)
const pageSize = 12

const className = computed(() => detail.value?.class_name ?? '班级')
const classId = computed(() => paper.value?.class_id ?? null)

const counts = computed(() => ({
  all: rows.value.length,
  review: rows.value.filter((row) => row.needs_review_count > 0).length,
  submitted: rows.value.filter((row) => row.status === 'submitted').length,
  graded: rows.value.filter((row) => row.status === 'graded').length,
  doing: rows.value.filter((row) => row.status === 'doing').length,
}))

const submittedCount = computed(() =>
  rows.value.filter((row) => row.status === 'submitted' || row.status === 'graded').length,
)
const reviewTotal = computed(() =>
  rows.value.reduce((sum, row) => sum + (row.needs_review_count || 0), 0),
)
const averageRate = computed(() => {
  const done = rows.value.filter((row) => row.status === 'submitted' || row.status === 'graded')
  if (!done.length) return null
  const total = done.reduce((sum, row) => sum + rateOf(row.total_score, row.full_score), 0)
  return Math.round(total / done.length)
})

const filtered = computed(() => {
  if (filter.value === 'review') return rows.value.filter((row) => row.needs_review_count > 0)
  if (filter.value === 'submitted') return rows.value.filter((row) => row.status === 'submitted')
  if (filter.value === 'graded') return rows.value.filter((row) => row.status === 'graded')
  if (filter.value === 'doing') return rows.value.filter((row) => row.status === 'doing')
  return rows.value
})

const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)))
const paged = computed(() => {
  const start = (page.value - 1) * pageSize
  return filtered.value.slice(start, start + pageSize)
})

const filterTabs = computed(() => [
  { key: 'all' as FilterKey, label: '全部', count: counts.value.all },
  { key: 'review' as FilterKey, label: '待复核', count: counts.value.review },
  { key: 'submitted' as FilterKey, label: '已提交', count: counts.value.submitted },
  { key: 'graded' as FilterKey, label: '已批改', count: counts.value.graded },
  { key: 'doing' as FilterKey, label: '作答中', count: counts.value.doing },
])

watch(filter, () => {
  page.value = 1
})

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这份试卷不属于当前账号'
  if (code === 40305) return '班级已归档，暂停查看作答'
  if (code === 40301) return '当前账号没有教师权限'
  if (code === 40401 || code === 40400) return '试卷不存在或已删除'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const result = await papersApi.detail(paperId.value)
    paper.value = result
    if (result.class_id) uiStore.setTeacherClass(result.class_id)

    const classPromise = classesApi.detail(result.class_id).catch(() => null)

    const first = await papersApi.attempts(result.id, { page: 1, page_size: 50 })
    const all = [...(first.list ?? [])]
    const total = first.total ?? all.length
    let nextPage = 1
    while (all.length < total && nextPage < 5) {
      nextPage += 1
      const next = await papersApi.attempts(result.id, { page: nextPage, page_size: 50 })
      const batch = next.list ?? []
      if (!batch.length) break
      all.push(...batch)
    }

    rows.value = all
    apiTotal.value = total
    truncated.value = all.length < total
    detail.value = await classPromise
  } catch (cause) {
    paper.value = null
    rows.value = []
    errorText.value = messageOf(cause, '作答记录没有加载出来')
  } finally {
    loading.value = false
  }
}

function scoreText(value?: number | null): string {
  if (value === null || value === undefined) return '—'
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

function rowRate(row: TeacherAttemptRow): number {
  return rateOf(row.total_score, row.full_score)
}

function scoreTone(row: TeacherAttemptRow): string {
  if (row.status === 'doing') return 'is-empty'
  const rate = rowRate(row)
  if (rate >= 80) return 'is-high'
  if (rate >= 60) return 'is-mid'
  return 'is-low'
}

function statusTone(status: string): string {
  if (status === 'graded') return 'tone--plain'
  if (status === 'submitted') return 'tone--lime'
  if (status === 'doing') return 'tone--warn'
  return 'tone--plain'
}

function initial(name: string): string {
  return name.trim().slice(0, 1) || '学'
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page attempts-page">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/teacher/classes">我的班级</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink v-if="classId" :to="`/teacher/classes/${classId}`">{{ className }}</RouterLink>
      <span v-else>班级</span>
      <span class="crumb__sep">/</span>
      <RouterLink :to="`/teacher/papers/${paperId}`">试卷详情</RouterLink>
      <span class="crumb__sep">/</span>
      <span>作答</span>
    </nav>

    <div v-if="loading" class="attempts-loading" aria-label="作答记录加载中">
      <span class="sk-line" style="width: 34%; height: 28px" />
      <span class="sk-line" style="width: 58%" />
      <span class="sk-line" style="width: 100%; height: 90px" />
      <span class="sk-line" style="width: 100%; height: 220px" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">作答记录没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <div class="state-card__actions">
        <button type="button" class="btn btn--ink btn--sm" @click="load">
          <Icon name="refresh" :size="14" />重新加载
        </button>
        <RouterLink :to="`/teacher/papers/${paperId}`" class="btn btn--ghost btn--sm">
          回到试卷详情
        </RouterLink>
      </div>
    </div>

    <template v-else-if="paper">
      <header class="page-head reveal">
        <div class="page-head__main">
          <p class="eyebrow">ATTEMPTS · 作答</p>
          <h1 class="page-title">作答记录。</h1>
          <p class="page-sub">
            《{{ paper.title }}》· {{ paperKindLabel(paper.kind) }} · {{ paper.question_count }} 题 ·
            总分 {{ scoreText(paper.total_score) }} · {{ paperStatusLabel(paper.status) }}
          </p>
        </div>
        <div class="page-actions">
          <button type="button" class="btn btn--ghost btn--sm" @click="load">
            <Icon name="refresh" :size="14" />
            刷新
          </button>
          <RouterLink :to="`/teacher/papers/${paper.id}`" class="btn btn--ink btn--sm">
            <Icon name="book" :size="14" />
            试卷详情
          </RouterLink>
        </div>
      </header>

      <div class="attempt-stats reveal" style="--i: 1">
        <div class="attempt-stat">
          <span class="attempt-stat__label">已交卷</span>
          <b class="attempt-stat__value mono">{{ submittedCount }}</b>
          <span class="attempt-stat__hint">共 {{ apiTotal }} 份作答</span>
        </div>
        <div class="attempt-stat">
          <span class="attempt-stat__label">待复核</span>
          <b class="attempt-stat__value mono" :class="{ 'is-attention': reviewTotal > 0 }">{{ reviewTotal }}</b>
          <span class="attempt-stat__hint">需要人工确认的题目</span>
        </div>
        <div class="attempt-stat">
          <span class="attempt-stat__label">已批改</span>
          <b class="attempt-stat__value mono">{{ counts.graded }}</b>
          <span class="attempt-stat__hint">已完成复核</span>
        </div>
        <div class="attempt-stat">
          <span class="attempt-stat__label">平均得分</span>
          <b class="attempt-stat__value mono">{{ averageRate === null ? '—' : `${averageRate}%` }}</b>
          <span class="attempt-stat__hint">按已交卷作答计算</span>
        </div>
      </div>

      <div v-if="rows.length" class="attempts-toolbar reveal" style="--i: 2">
        <div class="seg" role="tablist" aria-label="筛选用作答">
          <button
            v-for="item in filterTabs"
            :key="item.key"
            type="button"
            class="seg__btn"
            :class="{ 'is-on': filter === item.key }"
            role="tab"
            :aria-selected="filter === item.key"
            @click="filter = item.key"
          >
            {{ item.label }}
            <span class="seg__count mono">{{ item.count }}</span>
          </button>
        </div>
        <p class="attempts-toolbar__count mono">{{ filtered.length }} 份</p>
      </div>

      <div v-if="!rows.length" class="state-card">
        <span class="state-card__icon"><Icon name="chart" :size="19" /></span>
        <p class="state-card__title">还没有人作答</p>
        <p class="state-card__sub">
          <template v-if="paper.status === 'published'">
            学生开始作答后，这里会显示进度、得分与待复核题数。
          </template>
          <template v-else-if="paper.status === 'draft'">
            试卷还是草稿，发布后学生才能作答。
          </template>
          <template v-else>收卷时还没有学生提交作答。</template>
        </p>
        <RouterLink :to="`/teacher/papers/${paper.id}`" class="btn btn--ghost btn--sm">
          回到试卷详情
        </RouterLink>
      </div>

      <template v-else-if="paged.length">
        <ol class="attempt-list reveal" style="--i: 3">
          <li v-for="row in paged" :key="row.attempt_id" class="attempt-row">
            <div class="attempt-person">
              <span class="attempt-avatar">{{ initial(row.student_name) }}</span>
              <div class="attempt-person__main">
                <span class="attempt-person__name">{{ row.student_name }}</span>
                <span class="attempt-person__no mono">{{ row.student_no || '无学号' }}</span>
              </div>
            </div>

            <div class="attempt-status">
              <span class="tone" :class="statusTone(row.status)">{{ attemptStatusLabel(row.status) }}</span>
              <span v-if="row.needs_review_count" class="review-chip">待复核 {{ row.needs_review_count }}</span>
            </div>

            <div class="attempt-score" :class="scoreTone(row)">
              <template v-if="row.status === 'doing'">
                <b class="attempt-score__empty">—</b>
              </template>
              <template v-else>
                <b>{{ scoreText(row.total_score) }}</b>
                <span>/ {{ scoreText(row.full_score) }}</span>
                <em class="mono">{{ rowRate(row) }}%</em>
              </template>
            </div>

            <div class="attempt-time">
              <span class="attempt-time__label">
                {{ row.status === 'doing' ? '开始' : '交卷' }}
              </span>
              <span class="attempt-time__value">
                {{ formatDateTime(row.status === 'doing' ? row.started_at : row.submitted_at) }}
              </span>
            </div>

            <div class="attempt-action">
              <RouterLink
                v-if="row.status !== 'doing'"
                :to="`/teacher/attempts/${row.attempt_id}/result`"
                class="text-link"
              >
                {{ row.status === 'graded' ? '查看' : '复核' }}
                <Icon name="arrowRight" :size="12" />
              </RouterLink>
              <span v-else class="attempt-action__muted">未提交</span>
            </div>
          </li>
        </ol>

        <div class="attempts-foot">
          <p v-if="truncated" class="attempts-foot__note">
            只载入了前 {{ rows.length }} 份作答，另有 {{ apiTotal - rows.length }} 份未显示。
          </p>
          <div v-if="pageCount > 1" class="pager">
            <button
              type="button"
              class="pager__btn"
              :disabled="page <= 1"
              @click="page = Math.max(1, page - 1)"
            >
              <Icon name="arrowLeft" :size="13" />上一页
            </button>
            <span class="pager__label mono">{{ page }} / {{ pageCount }}</span>
            <button
              type="button"
              class="pager__btn"
              :disabled="page >= pageCount"
              @click="page = Math.min(pageCount, page + 1)"
            >
              下一页<Icon name="arrowRight" :size="13" />
            </button>
          </div>
        </div>
      </template>

      <div v-else class="state-card">
        <span class="state-card__icon"><Icon name="chart" :size="19" /></span>
        <p class="state-card__title">这个筛选下没有作答</p>
        <p class="state-card__sub">切回“全部”看看其他状态。</p>
      </div>
    </template>
  </div>
</template>

<style scoped>
.attempts-page {
  padding-bottom: 96px;
}

.attempts-loading {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.state-card__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

/* ---------- 统计 ---------- */
.attempt-stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 18px;
}

.attempt-stat {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 15px 16px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.6);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.attempt-stat__label {
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.attempt-stat__value {
  font-size: 24px;
  font-weight: 650;
  letter-spacing: -0.03em;
  line-height: 1.2;
  color: var(--color-ink);
}

.attempt-stat__value.is-attention {
  color: var(--color-danger);
}

.attempt-stat__hint {
  font-size: 9.5px;
  color: var(--color-ink-3);
}

/* ---------- 工具栏 ---------- */
.attempts-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.seg {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  overflow-x: auto;
}

.seg__btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 12px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-3);
  white-space: nowrap;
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
  font-size: 10px;
  color: var(--color-ink-3);
}

.attempts-toolbar__count {
  flex: none;
  font-size: 11px;
  color: var(--color-ink-3);
}

/* ---------- 列表 ---------- */
.attempt-list {
  margin: 0;
  padding: 0;
  list-style: none;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.64);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
  overflow: hidden;
}

.attempt-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 128px 132px 152px 64px;
  align-items: center;
  gap: 14px;
  padding: 14px 20px;
  transition: background var(--dur);
}

.attempt-row + .attempt-row {
  border-top: 1px solid var(--color-line-soft);
}

.attempt-row:hover {
  background: rgba(154, 230, 0, 0.035);
}

.attempt-person {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
}

.attempt-avatar {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  border-radius: 11px;
  background: var(--color-lime-wash);
  font-size: 13px;
  font-weight: 650;
  color: var(--color-lime-deep);
}

.attempt-person__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.attempt-person__name {
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.attempt-person__no {
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.attempt-status {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  flex-wrap: wrap;
}

.review-chip {
  padding: 2px 7px;
  border-radius: 999px;
  background: #fdf1ef;
  font-size: 9px;
  font-weight: 600;
  color: var(--color-danger);
}

.attempt-score {
  display: flex;
  align-items: baseline;
  gap: 4px;
  color: var(--color-ink-3);
}

.attempt-score b {
  font-size: 17px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.attempt-score.is-high b {
  color: var(--color-lime-deep);
}

.attempt-score.is-mid b {
  color: #8a6200;
}

.attempt-score.is-low b {
  color: var(--color-danger);
}

.attempt-score span {
  font-size: 10px;
}

.attempt-score em {
  margin-left: 4px;
  font-size: 9.5px;
  font-style: normal;
  color: var(--color-ink-3);
}

.attempt-score__empty {
  color: var(--color-ink-3) !important;
}

.attempt-time {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.attempt-time__label {
  font-size: 8.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.attempt-time__value {
  font-size: 10.5px;
  color: var(--color-ink-2);
}

.attempt-action {
  text-align: right;
}

.attempt-action__muted {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

/* ---------- 分页 ---------- */
.attempts-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-top: 16px;
}

.attempts-foot__note {
  margin: 0;
  font-size: 10px;
  color: var(--color-ink-3);
}

.pager {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}

.pager__btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 11px;
  border: 0;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: 10.5px;
  font-weight: 600;
  color: var(--color-ink-2);
  transition: background var(--dur), color var(--dur);
}

.pager__btn:hover:not(:disabled) {
  background: rgba(19, 26, 21, 0.08);
  color: var(--color-ink);
}

.pager__btn:disabled {
  opacity: 0.4;
}

.pager__label {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

@media (max-width: 900px) {
  .attempt-stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .attempt-row {
    grid-template-columns: minmax(0, 1fr) auto auto;
    grid-template-areas:
      'person status score'
      'time time action';
    gap: 8px 12px;
  }

  .attempt-person {
    grid-area: person;
  }

  .attempt-status {
    grid-area: status;
    justify-content: flex-end;
  }

  .attempt-score {
    grid-area: score;
    justify-content: flex-end;
  }

  .attempt-time {
    grid-area: time;
    flex-direction: row;
    align-items: baseline;
    gap: 6px;
  }

  .attempt-action {
    grid-area: action;
  }
}

@media (max-width: 640px) {
  .attempts-toolbar {
    flex-wrap: wrap;
  }

  .seg {
    max-width: 100%;
  }

  .attempt-row {
    padding: 14px 16px;
  }

  .attempt-time__value {
    font-size: 10px;
  }

  .attempts-foot {
    flex-direction: column;
    align-items: stretch;
  }

  .pager {
    justify-content: center;
  }
}
</style>
