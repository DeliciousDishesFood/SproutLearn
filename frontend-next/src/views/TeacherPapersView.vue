<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { classesApi, papersApi } from '@/api'
import type { ClassDetail, PaperListItem } from '@/api/types'
import { toast } from '@/composables/useToast'
import { uiStore } from '@/stores/ui'
import {
  dueText,
  formatDateTime,
  paperKindLabel,
  paperStatusLabel,
} from '@/lib/format'

const route = useRoute()
const classId = computed(() => Number(route.params.classId))

const loading = ref(true)
const errorText = ref('')
const detail = ref<ClassDetail | null>(null)
const papers = ref<PaperListItem[]>([])
const filter = ref<'all' | 'published' | 'draft' | 'closed'>('all')
const actionTarget = ref<PaperListItem | null>(null)
const actionOpen = ref(false)
const acting = ref(false)

const counts = computed(() => ({
  all: papers.value.length,
  published: papers.value.filter((item) => item.status === 'published').length,
  draft: papers.value.filter((item) => item.status === 'draft').length,
  closed: papers.value.filter((item) => item.status === 'closed').length,
}))

const filtered = computed(() => {
  if (filter.value === 'all') return papers.value
  return papers.value.filter((item) => item.status === filter.value)
})

const className = computed(() => detail.value?.class_name ?? '班级')

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不属于当前账号'
  if (code === 40305) return '班级已归档，暂停操作'
  if (code === 40401 || code === 40400) return '班级不存在或已删除'
  if (code === 40911) return '试卷已发布，不能直接修改'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const [classResult, paperResult] = await Promise.all([
      classesApi.detail(classId.value),
      papersApi.list(classId.value, { page: 1, page_size: 100 }),
    ])
    detail.value = classResult
    uiStore.setTeacherClass(classId.value)
    papers.value = paperResult.list ?? []
  } catch (cause) {
    errorText.value = messageOf(cause, '试卷加载失败')
  } finally {
    loading.value = false
  }
}

function statusTone(status: string): string {
  if (status === 'published') return 'tone--lime'
  if (status === 'draft') return 'tone--warn'
  if (status === 'closed') return 'tone--plain'
  return 'tone--danger'
}

function askAction(paper: PaperListItem): void {
  actionTarget.value = paper
  actionOpen.value = true
}

function actionLabel(paper: PaperListItem): string {
  return paper.status === 'published' ? '撤回' : '发布'
}

async function runAction(): Promise<void> {
  const target = actionTarget.value
  if (!target || acting.value) return
  acting.value = true
  try {
    if (target.status === 'published') await papersApi.withdraw(target.id)
    else await papersApi.publish(target.id)
    toast.success(target.status === 'published' ? '试卷已撤回' : '试卷已发布')
    actionOpen.value = false
    actionTarget.value = null
    await load()
  } catch (cause) {
    toast.error(messageOf(cause, '操作失败，请稍后重试'))
  } finally {
    acting.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page papers-page">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/teacher/classes">我的班级</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink :to="`/teacher/classes/${classId}`">{{ className }}</RouterLink>
      <span class="crumb__sep">/</span>
      <span>试卷</span>
    </nav>

    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">PAPERS · 试卷</p>
        <h1 class="page-title">
          <template v-if="loading">正在取回试卷…</template>
          <template v-else-if="errorText">试卷暂时没有加载出来。</template>
          <template v-else>{{ className }}的试卷。</template>
        </h1>
        <p class="page-sub">
          已发布 {{ counts.published }} 份，草稿 {{ counts.draft }} 份。发布后学生即可作答，撤回后停止接收新作答。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink :to="`/teacher/classes/${classId}/papers/new`" class="btn btn--ink btn--sm">
          <Icon name="plus" :size="14" />
          新建试卷
        </RouterLink>
      </div>
    </header>

    <div v-if="!loading && !errorText && papers.length" class="papers-toolbar reveal" style="--i: 1">
      <div class="seg" role="tablist" aria-label="筛选试卷">
        <button
          v-for="item in [
            { key: 'all', label: '全部', count: counts.all },
            { key: 'published', label: '已发布', count: counts.published },
            { key: 'draft', label: '草稿', count: counts.draft },
            { key: 'closed', label: '已收卷', count: counts.closed },
          ]"
          :key="item.key"
          type="button"
          class="seg__btn"
          :class="{ 'is-on': filter === item.key }"
          role="tab"
          :aria-selected="filter === item.key"
          @click="filter = item.key as 'all' | 'published' | 'draft' | 'closed'"
        >
          {{ item.label }}
          <span class="seg__count mono">{{ item.count }}</span>
        </button>
      </div>
      <p class="papers-toolbar__count mono">{{ papers.length }} 份</p>
    </div>

    <div v-if="loading" class="papers-skeleton" aria-label="试卷加载中">
      <span v-for="index in 3" :key="index" class="papers-sk-row">
        <span class="sk-line" style="width: 28%" />
        <span class="sk-line" style="width: 48%; height: 9px" />
      </span>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">试卷没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="!papers.length" class="state-card">
      <span class="state-card__icon"><Icon name="book" :size="19" /></span>
      <p class="state-card__title">这个班还没有试卷</p>
      <p class="state-card__sub">从题库选题或整库随机，设置截止时间后发布给学生。</p>
      <RouterLink :to="`/teacher/classes/${classId}/papers/new`" class="btn btn--ink btn--sm">
        组第一份卷
        <Icon name="arrowRight" :size="13" />
      </RouterLink>
    </div>

    <template v-else>
      <ol v-if="filtered.length" class="paper-list reveal" style="--i: 2">
        <li v-for="paper in filtered" :key="paper.id" class="paper-item">
          <div class="paper-item__kind" :class="`is-${paper.kind}`">
            {{ paperKindLabel(paper.kind) }}
          </div>

          <RouterLink :to="`/teacher/papers/${paper.id}`" class="paper-item__main">
            <span class="paper-item__title">{{ paper.title }}</span>
            <span class="paper-item__meta">
              {{ paper.mode === 'random' ? '随机组卷' : '固定组卷' }} · {{ paper.question_count }} 题 ·
              {{ paper.total_score }} 分
              <template v-if="paper.duration_minutes"> · {{ paper.duration_minutes }} 分钟</template>
            </span>
          </RouterLink>

          <span class="tone paper-item__status" :class="statusTone(paper.status)">
            {{ paperStatusLabel(paper.status) }}
          </span>

          <div class="paper-item__date">
            <span class="paper-item__date-label">截止</span>
            <span class="paper-item__date-value">{{ formatDateTime(paper.due_at) }}</span>
            <span
              v-if="paper.status === 'published'"
              class="paper-item__date-hint"
              :class="{ 'is-urgent': dueText(paper.due_at_utc) === '已截止' }"
            >
              {{ dueText(paper.due_at_utc) }}
            </span>
          </div>

          <div class="paper-item__actions">
            <RouterLink :to="`/teacher/papers/${paper.id}/attempts`" class="text-link">
              作答
            </RouterLink>
            <button
              v-if="paper.status === 'published' || paper.status === 'draft'"
              type="button"
              class="paper-item__action"
              :class="{ 'is-danger': paper.status === 'published' }"
              @click="askAction(paper)"
            >
              {{ actionLabel(paper) }}
            </button>
          </div>
        </li>
      </ol>

      <div v-else class="state-card">
        <span class="state-card__icon"><Icon name="book" :size="19" /></span>
        <p class="state-card__title">这个筛选下没有试卷</p>
        <p class="state-card__sub">切回“全部”看看其他状态的试卷。</p>
      </div>
    </template>

    <AppModal
      v-model="actionOpen"
      :title="actionTarget?.status === 'published' ? '撤回这份试卷？' : '发布这份试卷？'"
      :description="
        actionTarget?.status === 'published'
          ? `《${actionTarget?.title || ''}》撤回后学生不能再开始新作答，已有作答保留。`
          : `《${actionTarget?.title || ''}》发布后，学生会在作业页看到并收到通知。`
      "
      size="sm"
    >
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="actionOpen = false">取消</button>
        <button type="button" class="btn btn--ink btn--sm" :disabled="acting" @click="runAction">
          {{ acting ? '处理中…' : actionTarget?.status === 'published' ? '确认撤回' : '确认发布' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.papers-page {
  padding-bottom: 96px;
}

.papers-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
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

.papers-toolbar__count {
  font-size: 11px;
  color: var(--color-ink-3);
}

/* ---------- 行 ---------- */
.paper-list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
  overflow: hidden;
}

.paper-item {
  display: grid;
  grid-template-columns: 52px minmax(0, 1fr) 72px 148px 138px;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  transition: background var(--dur);
}

.paper-item + .paper-item {
  border-top: 1px solid var(--color-line-soft);
}

.paper-item:hover {
  background: rgba(154, 230, 0, 0.04);
}

.paper-item__kind {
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

.paper-item__kind.is-homework {
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.paper-item__kind.is-exam {
  background: #fdf1ef;
  color: var(--color-danger);
}

.paper-item__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.paper-item__title {
  overflow: hidden;
  font-size: 14px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.paper-item__meta {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.paper-item__status {
  justify-self: start;
}

.paper-item__date {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.paper-item__date-label {
  font-size: 9px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.paper-item__date-value {
  font-size: 11px;
  font-weight: 550;
  color: var(--color-ink-2);
}

.paper-item__date-hint {
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.paper-item__date-hint.is-urgent {
  color: #a35b00;
}

.paper-item__actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 18px;
}

.paper-item__action {
  border: 0;
  background: transparent;
  font-size: 11px;
  font-weight: 650;
  color: var(--color-ink-3);
  transition: color var(--dur);
}

.paper-item__action:hover {
  color: var(--color-ink);
}

.paper-item__action.is-danger:hover {
  color: var(--color-danger);
}

/* ---------- 骨架 ---------- */
.papers-skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.papers-sk-row {
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-radius: 18px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 980px) {
  .paper-item {
    grid-template-columns: 48px minmax(0, 1fr) auto;
    grid-template-areas:
      'kind main status'
      'date date actions';
    gap: 10px 12px;
  }

  .paper-item__kind {
    grid-area: kind;
  }

  .paper-item__main {
    grid-area: main;
  }

  .paper-item__status {
    grid-area: status;
  }

  .paper-item__date {
    grid-area: date;
    flex-direction: row;
    align-items: baseline;
    gap: 7px;
  }

  .paper-item__actions {
    grid-area: actions;
  }
}

@media (max-width: 640px) {
  .paper-item {
    padding: 15px 16px;
  }

  .paper-item__date-label,
  .paper-item__date-value {
    display: none;
  }

  .papers-toolbar {
    flex-wrap: wrap;
    gap: 10px;
  }
}
</style>
