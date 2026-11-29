<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { attemptsApi, classesApi, papersApi } from '@/api'
import type { AttemptListItem, MyClassItem, PaperListItem } from '@/api/types'
import { session } from '@/lib/session'
import { toast } from '@/composables/useToast'
import {
  attemptStatusLabel,
  dueText,
  dueUrgent,
  formatDateTime,
  paperKindLabel,
  rateOf,
} from '@/lib/format'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const errorText = ref('')
const activeClass = ref<MyClassItem | null>(null)
const papers = ref<PaperListItem[]>([])
const attempts = ref<AttemptListItem[]>([])
const tab = ref<'papers' | 'attempts'>('papers')
const starting = ref<number | null>(null)
const selectedId = ref<number | null>(null)

function attemptOf(paperId: number): AttemptListItem | undefined {
  return attempts.value.find((item) => item.paper_id === paperId)
}

type RowStatus = 'doing' | 'submitted' | 'graded' | 'todo' | 'expired'

function statusOf(paper: PaperListItem): RowStatus {
  const attempt = attemptOf(paper.id)
  const raw = attempt?.status ?? paper.my_attempt_status ?? ''
  if (raw === 'doing' || raw === 'submitted' || raw === 'graded') return raw
  return paper.expired ? 'expired' : 'todo'
}

const statusText: Record<RowStatus, string> = {
  doing: '作答中',
  submitted: '待批改',
  graded: '已批改',
  todo: '未开始',
  expired: '已截止',
}

function toneOf(status: RowStatus): string {
  if (status === 'graded') return 'tone--lime'
  if (status === 'submitted') return 'tone--warn'
  if (status === 'doing') return 'tone--info'
  if (status === 'expired') return 'tone--danger'
  return 'tone--plain'
}

function actionOf(paper: PaperListItem): string {
  if (starting.value === paper.id) return '打开中…'
  const status = statusOf(paper)
  if (status === 'doing') return '继续作答'
  if (status === 'submitted' || status === 'graded') return '查看结果'
  if (status === 'expired') return '已截止'
  return '开始作答'
}

function canOpen(paper: PaperListItem): boolean {
  return statusOf(paper) !== 'expired' && starting.value === null
}

const sortedPapers = computed(() =>
  [...papers.value].sort((a, b) => {
    const left = a.due_at_utc ?? a.due_at ?? '9999'
    const right = b.due_at_utc ?? b.due_at ?? '9999'
    return left.localeCompare(right)
  }),
)

const sortedAttempts = computed(() =>
  [...attempts.value].sort((a, b) => {
    const left = a.submitted_at ?? a.started_at ?? ''
    const right = b.submitted_at ?? b.started_at ?? ''
    return right.localeCompare(left)
  }),
)

const todoCount = computed(
  () => papers.value.filter((paper) => ['todo', 'doing'].includes(statusOf(paper))).length,
)
const doneCount = computed(() => papers.value.length - todoCount.value)

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不是当前激活班，请先切换班级'
  if (code === 40305) return '这门课程已归档，暂停使用'
  if (code === 40916) return '尚未加入这门课程'
  if (code === 40911) return '这份试卷已截止或已收卷'
  if (code === 40910) return '这次作答已经提交，直接看结果即可'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function loadAttempts(): Promise<void> {
  try {
    const result = await attemptsApi.mine({ page: 1, page_size: 50 })
    attempts.value = result.list ?? []
  } catch {
    // 作答记录失败不挡试卷列表。
    attempts.value = []
  }
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const mine = await classesApi.mine()
    activeClass.value =
      (mine.list ?? []).find((item) => item.is_active) ??
      (mine.list ?? []).find((item) => item.class_id === session.activeClassId.value) ??
      null
    if (!activeClass.value) {
      papers.value = []
      attempts.value = []
      return
    }
    const [paperResult] = await Promise.allSettled([
      classesApi.papers(activeClass.value.class_id, 100),
      loadAttempts(),
    ])
    if (paperResult.status === 'fulfilled') papers.value = paperResult.value.list ?? []
    else errorText.value = messageOf(paperResult.reason, '试卷加载失败')
  } catch (cause) {
    errorText.value = messageOf(cause, '试卷加载失败')
  } finally {
    loading.value = false
  }
}

async function openPaperById(paperId: number): Promise<void> {
  const paper = papers.value.find((item) => item.id === paperId)
  if (!paper) {
    toast.info('没有找到这份试卷，可能已被撤回')
    return
  }
  selectedId.value = paperId
  await openPaper(paper)
}

async function openPaper(paper: PaperListItem): Promise<void> {
  if (starting.value !== null) return
  const status = statusOf(paper)
  if (status === 'expired') return
  const existing = attemptOf(paper.id)
  if (existing) {
    await router.push(
      existing.status === 'doing'
        ? `/student/attempts/${existing.id}`
        : `/student/attempts/${existing.id}/result`,
    )
    return
  }
  starting.value = paper.id
  try {
    const started = await papersApi.startAttempt(paper.id)
    const id = started.id ?? started.attempt_id
    if (!id) throw new Error('没有拿到作答编号')
    await router.push(
      started.status === 'submitted'
        ? `/student/attempts/${id}/result`
        : `/student/attempts/${id}`,
    )
  } catch (cause) {
    const code = (cause as { code?: number })?.code
    if (code === 40910) {
      await loadAttempts()
      const done = attemptOf(paper.id)
      if (done) {
        await router.push(`/student/attempts/${done.id}/result`)
        return
      }
    }
    toast.error(messageOf(cause, '无法开始作答'))
  } finally {
    starting.value = null
  }
}

function scoreText(item: AttemptListItem): string {
  return `${item.total_score} / ${item.full_score}`
}

function attemptTarget(item: AttemptListItem): string {
  return item.status === 'doing'
    ? `/student/attempts/${item.id}`
    : `/student/attempts/${item.id}/result`
}

async function consumePaperQuery(): Promise<void> {
  const raw = route.query.paper
  const value = Array.isArray(raw) ? raw[0] : raw
  const id = Number(value)
  if (!Number.isInteger(id) || id <= 0) return
  await router.replace({ query: {} })
  await openPaperById(id)
}

onMounted(async () => {
  await load()
  if (!errorText.value) await consumePaperQuery()
})
</script>

<template>
  <div class="page page-narrow papers">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">PAPERS · 试卷</p>
        <h1 class="page-title">
          <template v-if="loading">正在整理你的试卷…</template>
          <template v-else-if="errorText">试卷暂时没有加载出来。</template>
          <template v-else-if="papers.length">所有试卷，按截止时间排好。</template>
          <template v-else>还没有发布试卷。</template>
        </h1>
        <p class="page-sub">
          <template v-if="activeClass">
            {{ activeClass.course_name || activeClass.class_name }} · 共 {{ papers.length }} 份，
            {{ todoCount }} 份还要完成。
          </template>
          <template v-else>试卷挂在当前班级下；先加入或切换课程。</template>
        </p>
      </div>
      <div class="page-actions">
        <RouterLink
          v-if="activeClass"
          :to="`/student/courses/${activeClass.class_id}/homework`"
          class="btn btn--ghost btn--sm"
        >
          课程作业
          <Icon name="arrowUpRight" :size="13" />
        </RouterLink>
        <RouterLink v-else to="/student/courses" class="btn btn--ghost btn--sm">
          我的课程
          <Icon name="arrowRight" :size="13" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="papers__loading" aria-label="试卷加载中">
      <div class="papers__stats">
        <span v-for="index in 3" :key="index" class="papers__sk-stat" />
      </div>
      <div class="papers__sk-list">
        <span v-for="index in 4" :key="index" class="papers__sk-row" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">试卷没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="!activeClass" class="state-card">
      <span class="state-card__icon"><Icon name="book" :size="19" /></span>
      <p class="state-card__title">还没有可用的班级</p>
      <p class="state-card__sub">试卷按班级发布；先加入班级，再从课程里进入作业。</p>
      <RouterLink to="/student/no-class" class="btn btn--ink btn--sm">
        加入班级
        <Icon name="arrowRight" :size="14" />
      </RouterLink>
    </div>

    <template v-else>
      <section class="papers__stats reveal" style="--i: 1" aria-label="试卷概要">
        <div class="papers__stat">
          <span class="papers__stat-value mono">{{ papers.length }}</span>
          <span class="papers__stat-label">全部试卷</span>
        </div>
        <div class="papers__stat">
          <span class="papers__stat-value mono">{{ todoCount }}</span>
          <span class="papers__stat-label">待完成</span>
        </div>
        <div class="papers__stat">
          <span class="papers__stat-value mono">{{ doneCount }}</span>
          <span class="papers__stat-label">已提交</span>
        </div>
      </section>

      <div class="papers__bar reveal" style="--i: 2">
        <div class="seg" role="tablist" aria-label="试卷视图">
          <button
            type="button"
            class="seg__btn"
            :class="{ 'is-on': tab === 'papers' }"
            role="tab"
            :aria-selected="tab === 'papers'"
            @click="tab = 'papers'"
          >
            全部试卷 <span class="seg__count mono">{{ papers.length }}</span>
          </button>
          <button
            type="button"
            class="seg__btn"
            :class="{ 'is-on': tab === 'attempts' }"
            role="tab"
            :aria-selected="tab === 'attempts'"
            @click="tab = 'attempts'"
          >
            我的作答 <span class="seg__count mono">{{ attempts.length }}</span>
          </button>
        </div>
      </div>

      <section v-if="tab === 'papers'" class="reveal" style="--i: 3">
        <div v-if="!papers.length" class="state-card">
          <span class="state-card__icon"><Icon name="file" :size="19" /></span>
          <p class="state-card__title">这门课还没有试卷</p>
          <p class="state-card__sub">老师发布作业或测验后，会按截止时间出现在这里。</p>
          <RouterLink :to="`/student/courses/${activeClass.class_id}`" class="btn btn--ghost btn--sm">
            回到课程
            <Icon name="arrowRight" :size="13" />
          </RouterLink>
        </div>

        <ol v-else class="plist">
          <li
            v-for="paper in sortedPapers"
            :id="`paper-${paper.id}`"
            :key="paper.id"
            class="prow"
            :class="{ 'is-target': paper.id === selectedId, 'is-done': ['submitted', 'graded'].includes(statusOf(paper)) }"
          >
            <span class="prow__kind">{{ paperKindLabel(paper.kind) }}</span>

            <button type="button" class="prow__main" @click="openPaper(paper)">
              <span class="prow__title">{{ paper.title }}</span>
              <span class="prow__meta">
                {{ paper.question_count }} 题 · {{ paper.total_score }} 分
                <template v-if="paper.duration_minutes"> · {{ paper.duration_minutes }} 分钟</template>
              </span>
            </button>

            <div class="prow__due" :class="{ 'is-urgent': dueUrgent(paper.due_at_utc) && !paper.expired }">
              <span class="prow__due-main">{{ paper.expired ? '已截止' : dueText(paper.due_at_utc) }}</span>
              <span v-if="paper.due_at_utc" class="prow__due-date">{{ formatDateTime(paper.due_at_utc) }}</span>
            </div>

            <span class="tone prow__status" :class="toneOf(statusOf(paper))">
              {{ statusText[statusOf(paper)] }}
            </span>

            <button
              type="button"
              class="btn btn--sm prow__cta"
              :class="statusOf(paper) === 'doing' ? 'btn--ink' : 'btn--ghost'"
              :disabled="!canOpen(paper)"
              @click="openPaper(paper)"
            >
              {{ actionOf(paper) }}
              <Icon v-if="canOpen(paper)" name="arrowRight" :size="13" />
            </button>
          </li>
        </ol>
      </section>

      <section v-else class="reveal" style="--i: 3">
        <div v-if="!sortedAttempts.length" class="state-card">
          <span class="state-card__icon"><Icon name="chart" :size="19" /></span>
          <p class="state-card__title">还没有作答记录</p>
          <p class="state-card__sub">开始一份试卷并提交后，成绩和批改状态会留在这里。</p>
          <button type="button" class="btn btn--ink btn--sm" @click="tab = 'papers'">
            去看看试卷
            <Icon name="arrowRight" :size="13" />
          </button>
        </div>

        <ol v-else class="alist">
          <li v-for="item in sortedAttempts" :key="item.id" class="arow">
            <RouterLink :to="attemptTarget(item)" class="arow__main">
              <span class="arow__title">{{ item.paper_title || `试卷 #${item.paper_id}` }}</span>
              <span class="arow__meta">
                {{ item.submitted_at ? `提交于 ${formatDateTime(item.submitted_at)}` : '尚未提交' }}
                <template v-if="item.status !== 'doing'">
                  · 得分率 {{ rateOf(item.total_score, item.full_score) }}%
                </template>
              </span>
            </RouterLink>

            <span class="tone arow__status" :class="item.status === 'graded' ? 'tone--lime' : item.status === 'submitted' ? 'tone--warn' : 'tone--info'">
              {{ attemptStatusLabel(item.status) }}
            </span>

            <span v-if="item.status !== 'doing'" class="arow__score mono">
              {{ scoreText(item) }}<em>分</em>
            </span>

            <RouterLink
              :to="attemptTarget(item)"
              class="btn btn--ghost btn--sm arow__cta"
            >
              {{ item.status === 'doing' ? '继续' : '结果' }}
              <Icon name="arrowRight" :size="13" />
            </RouterLink>
          </li>
        </ol>
      </section>
    </template>
  </div>
</template>

<style scoped>
.papers__loading {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.papers__stats {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 22px;
}

.papers__stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
  border-radius: 18px;
  padding: 16px 18px;
  background: rgba(255, 255, 255, 0.55);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.papers__stat-value {
  font-size: 26px;
  font-weight: 650;
  letter-spacing: -0.03em;
  color: var(--color-ink);
}

.papers__stat-label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.papers__sk-stat {
  height: 80px;
  border-radius: 18px;
  background: var(--color-mist);
}

.papers__sk-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.papers__sk-row {
  height: 78px;
  border-radius: 18px;
  background: var(--color-mist);
}

.papers__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 14px;
}

.seg {
  display: inline-flex;
  gap: 3px;
  border-radius: 999px;
  padding: 3px;
  background: rgba(19, 26, 21, 0.045);
}

.seg__btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 34px;
  border: 0;
  border-radius: 999px;
  padding: 0 16px;
  background: transparent;
  font-size: 12.5px;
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
  background: #fff;
  color: var(--color-ink);
  box-shadow: 0 1px 3px rgba(19, 26, 21, 0.08);
}

.seg__count {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.seg__btn.is-on .seg__count {
  color: var(--color-lime-deep);
}

.plist,
.alist {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.prow,
.arow {
  display: grid;
  align-items: center;
  gap: 14px;
  border-radius: 18px;
  padding: 14px 16px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  transition:
    box-shadow var(--dur),
    background var(--dur),
    transform var(--dur) var(--ease-out);
}

.prow {
  grid-template-columns: auto minmax(0, 1fr) 132px auto auto;
}

.arow {
  grid-template-columns: minmax(0, 1fr) auto 100px auto;
}

.prow:hover,
.arow:hover {
  background: #fff;
  box-shadow:
    inset 0 0 0 1px var(--color-line),
    0 10px 26px -18px rgba(19, 26, 21, 0.3);
}

.prow.is-target {
  box-shadow:
    inset 0 0 0 1px var(--color-lime-deep),
    0 12px 30px -20px rgba(19, 26, 21, 0.4);
}

.prow.is-done {
  background: rgba(255, 255, 255, 0.42);
}

.prow__kind {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  flex: none;
  border-radius: 14px;
  background: rgba(19, 26, 21, 0.045);
  font-size: 11.5px;
  font-weight: 700;
  color: var(--color-ink-2);
}

.prow__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
  border: 0;
  padding: 0;
  background: transparent;
  text-align: left;
}

.prow__title,
.arow__title {
  overflow: hidden;
  font-size: 14.5px;
  font-weight: 650;
  letter-spacing: -0.01em;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prow__meta,
.arow__meta {
  overflow: hidden;
  font-size: 11.5px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.prow__due {
  display: flex;
  flex-direction: column;
  gap: 2px;
  text-align: right;
}

.prow__due-main {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.prow__due.is-urgent .prow__due-main {
  color: var(--color-warn);
}

.prow__due-date {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.prow__status,
.arow__status {
  justify-self: start;
}

.prow__cta:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.arow__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.arow__score {
  text-align: right;
  font-size: 14px;
  font-weight: 650;
  color: var(--color-ink);
}

.arow__score em {
  margin-left: 2px;
  font-size: 10px;
  font-style: normal;
  font-weight: 500;
  color: var(--color-ink-3);
}

@media (max-width: 860px) {
  .prow {
    grid-template-columns: auto minmax(0, 1fr) auto;
    grid-template-areas:
      'kind main status'
      'kind due cta';
    row-gap: 10px;
  }

  .prow__kind {
    grid-area: kind;
  }

  .prow__main {
    grid-area: main;
  }

  .prow__status {
    grid-area: status;
    justify-self: end;
  }

  .prow__due {
    grid-area: due;
    flex-direction: row;
    align-items: baseline;
    gap: 8px;
    text-align: left;
  }

  .prow__cta {
    grid-area: cta;
    justify-self: end;
  }

  .arow {
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      'main status'
      'score cta';
    row-gap: 10px;
  }

  .arow__main {
    grid-area: main;
  }

  .arow__status {
    grid-area: status;
    justify-self: end;
  }

  .arow__score {
    grid-area: score;
    text-align: left;
  }

  .arow__cta {
    grid-area: cta;
    justify-self: end;
  }
}

@media (max-width: 560px) {
  .papers__stats {
    gap: 7px;
  }

  .papers__stat {
    padding: 12px;
  }

  .papers__stat-value {
    font-size: 21px;
  }

  .papers__stat-label {
    font-size: 10px;
    letter-spacing: 0.06em;
  }

  .seg {
    width: 100%;
  }

  .seg__btn {
    flex: 1;
    justify-content: center;
    padding: 0 10px;
  }

  .prow {
    grid-template-columns: auto minmax(0, 1fr);
    grid-template-areas:
      'kind main'
      'due due'
      'status cta';
    row-gap: 10px;
    padding: 13px 14px;
  }

  .prow__status {
    justify-self: start;
  }

  .prow__cta {
    width: auto;
  }

  .arow {
    grid-template-columns: 1fr auto;
    grid-template-areas:
      'main main'
      'status score'
      'cta cta';
    row-gap: 8px;
  }

  .arow__score {
    text-align: right;
  }

  .arow__cta {
    width: 100%;
  }
}
</style>
