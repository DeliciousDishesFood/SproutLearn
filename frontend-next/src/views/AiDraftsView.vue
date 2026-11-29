<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { aiDraftsApi, classesApi } from '@/api'
import type { AiDraft, AiDraftStatus, AiDraftType, ClassListItem } from '@/api/types'
import { formatDateTime } from '@/lib/format'
import { toast } from '@/composables/useToast'

const DRAFT_TYPE_META: Record<AiDraftType, { label: string; tone: string }> = {
  import_questions: { label: '导入题目', tone: 'tone--lime' },
  create_paper: { label: '创建试卷', tone: 'tone--plain' },
  publish_paper: { label: '发布试卷', tone: 'tone--warn' },
}

const STATUS_META: Record<AiDraftStatus, { label: string; tone: string }> = {
  pending: { label: '待确认', tone: 'tone--warn' },
  confirmed: { label: '已确认', tone: 'tone--lime' },
  rejected: { label: '已拒绝', tone: 'tone--plain' },
  expired: { label: '已过期', tone: 'tone--plain' },
  failed: { label: '执行失败', tone: 'tone--danger' },
}

const QUESTION_TYPE_LABEL: Record<string, string> = {
  single: '单选',
  multiple: '多选',
  judge: '判断',
  blank: '填空',
}

const drafts = ref<AiDraft[]>([])
const classes = ref<ClassListItem[]>([])
const filter = ref<'pending' | 'all'>('pending')
const loading = ref(true)
const errorText = ref('')
const selectedId = ref<number | null>(null)
const now = ref(Date.now())

const confirmTarget = ref<AiDraft | null>(null)
const confirmOpen = computed({
  get: () => confirmTarget.value !== null,
  set: (value: boolean) => {
    if (!value) confirmTarget.value = null
  },
})
const confirming = ref(false)
const confirmError = ref('')

const rejectTarget = ref<AiDraft | null>(null)
const rejectOpen = computed({
  get: () => rejectTarget.value !== null,
  set: (value: boolean) => {
    if (!value) rejectTarget.value = null
  },
})
const rejectReason = ref('')
const rejecting = ref(false)
const rejectError = ref('')

let tick: number | undefined

const selected = computed<AiDraft | null>(
  () => drafts.value.find((item) => item.id === selectedId.value) ?? null,
)
const pendingCount = computed(() => drafts.value.filter((item) => item.status === 'pending').length)
const classNameById = computed(() => {
  const map: Record<number, string> = {}
  for (const item of classes.value) map[item.id] = item.course_name || item.class_name
  return map
})

function sourceLabel(source: string): string {
  if (source === 'mcp') return 'MCP 外部 AI'
  if (source === 'assistant') return '悬浮球小芽'
  return source || '未知来源'
}

function isExpired(draft: AiDraft): boolean {
  if (draft.status !== 'pending') return false
  const left = new Date(draft.expires_at).getTime() - now.value
  return Number.isFinite(left) && left <= 0
}

function remainingText(draft: AiDraft): string {
  if (draft.status !== 'pending') return ''
  const left = new Date(draft.expires_at).getTime() - now.value
  if (!Number.isFinite(left)) return ''
  if (left <= 0) return '已过期'
  const minutes = Math.ceil(left / 60000)
  if (minutes < 60) return `剩余 ${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return rest ? `剩余 ${hours} 小时 ${rest} 分` : `剩余 ${hours} 小时`
}

function impactText(draft: AiDraft): string {
  const payload = draft.payload
  const className = classNameById.value[draft.class_id] ?? `课程 ${draft.class_id}`
  if (draft.draft_type === 'import_questions') {
    return `将向《${className}》导入 ${payload.questions?.length ?? 0} 道题，确认后无法撤销`
  }
  if (draft.draft_type === 'create_paper') {
    return `将在《${className}》用 ${payload.question_ids?.length ?? 0} 道题创建试卷《${payload.title ?? ''}》，确认后无法撤销`
  }
  if (draft.draft_type === 'publish_paper') {
    return `${draft.preview_text}；发布后学生立即可见，确认后无法撤销`
  }
  return `${draft.preview_text}；确认后无法撤销`
}

function totalScore(draft: AiDraft): number {
  const rows = draft.payload.questions ?? []
  return rows.reduce((sum, item) => sum + (typeof item.score === 'number' ? item.score : 5), 0)
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40301) return '当前账号不是教师，无法处理 AI 草稿'
  if (code === 40302) return '无权访问这个班级'
  if (code === 40305) return '班级已归档，不能执行写操作'
  if (code === 40401) return '草稿不存在或已被删除'
  if (code === 40910) return '草稿已过期或状态已变更，请刷新列表'
  if (code === 42901) return '待确认草稿过多，请先处理或等待过期'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return (cause as Error)?.message || fallback
}

async function loadClasses(): Promise<void> {
  try {
    const result = await classesApi.list({ page: 1, page_size: 50 })
    classes.value = result.list ?? []
  } catch {
    classes.value = []
  }
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const result = await aiDraftsApi.list(filter.value === 'pending' ? 'pending' : undefined)
    drafts.value = result.list ?? []
    if (!drafts.value.some((item) => item.id === selectedId.value)) {
      selectedId.value = drafts.value[0]?.id ?? null
    }
  } catch (cause) {
    drafts.value = []
    errorText.value = messageOf(cause, 'AI 待办加载失败')
  } finally {
    loading.value = false
  }
}

function changeFilter(next: 'pending' | 'all'): void {
  if (filter.value === next) return
  filter.value = next
  selectedId.value = null
  void load()
}

function openConfirm(draft: AiDraft): void {
  confirmError.value = ''
  confirmTarget.value = draft
}

async function doConfirm(): Promise<void> {
  const draft = confirmTarget.value
  if (!draft || confirming.value) return
  confirming.value = true
  confirmError.value = ''
  try {
    const result = await aiDraftsApi.confirm(draft.id)
    confirmTarget.value = null
    toast.success(result.already ? '这条草稿此前已确认执行' : '已确认执行，审计已记录')
    await load()
  } catch (cause) {
    confirmError.value = messageOf(cause, '确认执行失败')
    void load()
  } finally {
    confirming.value = false
  }
}

function openReject(draft: AiDraft): void {
  rejectError.value = ''
  rejectReason.value = ''
  rejectTarget.value = draft
}

async function doReject(): Promise<void> {
  const draft = rejectTarget.value
  if (!draft || rejecting.value) return
  rejecting.value = true
  rejectError.value = ''
  try {
    await aiDraftsApi.reject(draft.id, rejectReason.value)
    rejectTarget.value = null
    toast.success('已拒绝，草稿不会执行')
    await load()
  } catch (cause) {
    rejectError.value = messageOf(cause, '拒绝失败')
    void load()
  } finally {
    rejecting.value = false
  }
}

onMounted(async () => {
  await Promise.all([load(), loadClasses()])
  tick = window.setInterval(() => {
    now.value = Date.now()
  }, 30000)
})

onBeforeUnmount(() => {
  if (tick) window.clearInterval(tick)
})
</script>

<template>
  <div class="page aid">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">AI DRAFTS · AI 待办</p>
        <h1 class="page-title">AI 只能提议，确认才执行。</h1>
        <p class="page-sub">
          外部 AI 的写操作会先变成草稿。你在这一页逐条确认或拒绝；确认后立即写入班级数据并记录审计，无法撤销。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink to="/teacher/ai-workbench" class="btn btn--ghost btn--sm">
          AI 工作台
          <Icon name="arrowUpRight" :size="13" />
        </RouterLink>
      </div>
    </header>

    <div class="aid__bar reveal" style="--i: 1">
      <div class="seg" role="tablist" aria-label="筛选 AI 待办">
        <button
          type="button"
          class="seg__btn"
          :class="{ 'is-on': filter === 'pending' }"
          role="tab"
          :aria-selected="filter === 'pending'"
          @click="changeFilter('pending')"
        >
          待确认 <span class="seg__count mono">{{ filter === 'pending' ? drafts.length : pendingCount }}</span>
        </button>
        <button
          type="button"
          class="seg__btn"
          :class="{ 'is-on': filter === 'all' }"
          role="tab"
          :aria-selected="filter === 'all'"
          @click="changeFilter('all')"
        >
          全部
        </button>
      </div>
      <p class="aid__hint">
        <Icon name="clock" :size="12" />
        草稿过期后自动失效，需让 AI 重新提议
      </p>
    </div>

    <div v-if="loading" class="aid__loading" aria-label="AI 待办加载中">
      <span class="aid__sk-card" />
      <span class="aid__sk-card" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">AI 待办没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="!drafts.length" class="state-card">
      <span class="state-card__icon"><Icon name="sparkle" :size="19" /></span>
      <p class="state-card__title">
        {{ filter === 'pending' ? '暂无待确认的 AI 提议' : '还没有任何 AI 草稿' }}
      </p>
      <p class="state-card__sub">
        外部 AI 通过 MCP 提议导入题目、创建试卷或发布试卷时，会出现在这里，等你决定。
      </p>
      <RouterLink to="/teacher/ai-workbench" class="btn btn--ink btn--sm">
        去 AI 工作台
        <Icon name="arrowRight" :size="14" />
      </RouterLink>
    </div>

    <div v-else class="aid__columns">
      <section class="aid__list reveal" style="--i: 2" aria-label="草稿列表">
        <button
          v-for="draft in drafts"
          :key="draft.id"
          type="button"
          class="aitem"
          :class="{ 'is-active': draft.id === selectedId }"
          :aria-current="draft.id === selectedId ? 'true' : undefined"
          @click="selectedId = draft.id"
        >
          <span class="aitem__top">
            <span class="tone" :class="DRAFT_TYPE_META[draft.draft_type].tone">
              {{ DRAFT_TYPE_META[draft.draft_type].label }}
            </span>
            <span v-if="filter === 'all'" class="tone" :class="STATUS_META[draft.status].tone">
              {{ STATUS_META[draft.status].label }}
            </span>
            <span v-if="draft.status === 'pending'" class="aitem__remain" :class="{ 'is-expired': isExpired(draft) }">
              <Icon name="clock" :size="11" />
              {{ remainingText(draft) }}
            </span>
          </span>
          <span class="aitem__preview">{{ draft.preview_text }}</span>
          <span class="aitem__meta">
            <span>{{ classNameById[draft.class_id] || `课程 ${draft.class_id}` }}</span>
            <span>{{ sourceLabel(draft.source) }} · {{ formatDateTime(draft.created_at) }}</span>
          </span>
        </button>
      </section>

      <section class="aid__detail reveal" style="--i: 3" aria-label="草稿详情">
        <template v-if="selected">
          <header class="aid__detail-head">
            <div>
              <p class="aid__detail-kicker mono">草稿 #{{ selected.id }}</p>
              <h2 class="aid__detail-title">{{ DRAFT_TYPE_META[selected.draft_type].label }}</h2>
            </div>
            <span class="tone" :class="STATUS_META[selected.status].tone">
              {{ STATUS_META[selected.status].label }}
            </span>
          </header>

          <p class="aid__impact" :class="{ 'is-done': selected.status !== 'pending' }">
            {{ selected.status === 'pending' ? impactText(selected) : selected.preview_text }}
          </p>

          <dl class="facts">
            <div>
              <dt>目标班级</dt>
              <dd>{{ classNameById[selected.class_id] || `课程 ${selected.class_id}` }}</dd>
            </div>
            <div>
              <dt>来源</dt>
              <dd>{{ sourceLabel(selected.source) }}</dd>
            </div>
            <div>
              <dt>创建时间</dt>
              <dd>{{ formatDateTime(selected.created_at) }}</dd>
            </div>
            <div>
              <dt>有效期</dt>
              <dd>
                {{ formatDateTime(selected.expires_at) }}
                <em v-if="selected.status === 'pending'">（{{ remainingText(selected) }}）</em>
              </dd>
            </div>
          </dl>

          <template v-if="selected.draft_type === 'import_questions'">
            <div class="facts facts--two">
              <div>
                <dt>导入题数</dt>
                <dd>{{ selected.payload.questions?.length ?? 0 }} 道</dd>
              </div>
              <div>
                <dt>题目总分</dt>
                <dd>{{ totalScore(selected) }} 分</dd>
              </div>
            </div>
            <ol class="qlist">
              <li v-for="(question, index) in selected.payload.questions ?? []" :key="index" class="qrow">
                <p class="qrow__head mono">
                  第 {{ index + 1 }} 题 · {{ QUESTION_TYPE_LABEL[question.type] ?? question.type }} ·
                  {{ question.score ?? 5 }} 分
                </p>
                <p class="qrow__stem">{{ question.stem }}</p>
              </li>
            </ol>
          </template>

          <template v-else-if="selected.draft_type === 'create_paper'">
            <dl class="facts facts--two">
              <div>
                <dt>试卷标题</dt>
                <dd>{{ selected.payload.title || '—' }}</dd>
              </div>
              <div>
                <dt>组卷题目</dt>
                <dd>{{ selected.payload.question_ids?.length ?? 0 }} 道</dd>
              </div>
              <div>
                <dt>截止时间</dt>
                <dd>{{ selected.payload.due_at ? formatDateTime(selected.payload.due_at) : '未设置' }}</dd>
              </div>
            </dl>
          </template>

          <template v-else-if="selected.draft_type === 'publish_paper'">
            <dl class="facts facts--two">
              <div>
                <dt>发布对象</dt>
                <dd>班级全体在读学生</dd>
              </div>
              <div>
                <dt>试卷编号</dt>
                <dd class="mono">#{{ selected.payload.paper_id }}</dd>
              </div>
              <div>
                <dt>截止时间</dt>
                <dd>{{ selected.payload.due_at ? formatDateTime(selected.payload.due_at) : '未设置' }}</dd>
              </div>
            </dl>
          </template>

          <p v-if="selected.status === 'failed' && selected.error_message" class="aid__error">
            <Icon name="alert" :size="14" />
            执行失败：{{ selected.error_message }}
          </p>
          <p v-else-if="selected.decided_at" class="aid__decided">
            处理时间：{{ formatDateTime(selected.decided_at) }}
          </p>

          <div v-if="selected.status === 'pending'" class="aid__actions">
            <template v-if="isExpired(selected)">
              <p class="aid__expired">
                <Icon name="clock" :size="14" />
                草稿已过期，无法执行；请让外部 AI 重新提议。
              </p>
            </template>
            <template v-else>
              <button type="button" class="btn btn--primary" @click="openConfirm(selected)">
                <Icon name="check" :size="15" />
                确认执行
              </button>
              <button type="button" class="btn btn--ghost" @click="openReject(selected)">
                拒绝
              </button>
            </template>
          </div>
        </template>

        <div v-else class="state-card aid__detail-empty">
          <span class="state-card__icon"><Icon name="file" :size="19" /></span>
          <p class="state-card__title">选择一条草稿</p>
          <p class="state-card__sub">左侧点开任意一条，查看结构化内容后再决定是否执行。</p>
        </div>
      </section>
    </div>

    <!-- 确认执行：影响面 + 不可撤销 -->
    <AppModal
      v-model="confirmOpen"
      title="确认执行这条 AI 提议？"
      description="确认后立即写入班级数据并记录审计，操作不可撤销。"
      size="md"
    >
      <div v-if="confirmTarget" class="modal-body">
        <p class="modal-impact">{{ impactText(confirmTarget) }}</p>
        <div class="modal-facts">
          <span>来源 {{ sourceLabel(confirmTarget.source) }}</span>
          <span>草稿 #{{ confirmTarget.id }}</span>
          <span>{{ classNameById[confirmTarget.class_id] || `课程 ${confirmTarget.class_id}` }}</span>
        </div>
        <p v-if="confirmError" class="form-error" role="alert">
          <Icon name="info" :size="14" />
          {{ confirmError }}
        </p>
      </div>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="confirming" @click="confirmOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--sm btn--danger" :disabled="confirming" @click="doConfirm">
          <span v-if="confirming" class="spinner" aria-hidden="true" />
          {{ confirming ? '执行中…' : '确认执行' }}
        </button>
      </template>
    </AppModal>

    <!-- 拒绝：原因可选 -->
    <AppModal
      v-model="rejectOpen"
      title="拒绝这条 AI 提议"
      description="拒绝后草稿不会执行，并从待确认列表移除。"
      size="md"
    >
      <div v-if="rejectTarget" class="modal-body">
        <p class="modal-impact">{{ rejectTarget.preview_text }}</p>
        <label class="reason">
          <span class="reason__label">拒绝原因（可选）</span>
          <textarea
            v-model="rejectReason"
            class="reason__input"
            rows="3"
            maxlength="200"
            placeholder="例如：题目难度不合适，稍后重新组卷"
          />
          <span class="reason__count mono">{{ rejectReason.length }}/200</span>
        </label>
        <p v-if="rejectError" class="form-error" role="alert">
          <Icon name="info" :size="14" />
          {{ rejectError }}
        </p>
      </div>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="rejecting" @click="rejectOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--sm btn--danger" :disabled="rejecting" @click="doReject">
          {{ rejecting ? '拒绝中…' : '确认拒绝' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.aid__bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 16px;
}

.aid__hint {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 0;
  font-size: 11px;
  color: var(--color-ink-3);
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
}

.seg__btn.is-on {
  background: #fff;
  color: var(--color-ink);
  box-shadow: 0 1px 3px rgba(19, 26, 21, 0.08);
}

.seg__count {
  font-size: 10.5px;
  color: var(--color-lime-deep);
}

.aid__loading {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.4fr);
  gap: 14px;
}

.aid__sk-card {
  height: 420px;
  border-radius: 22px;
  background: var(--color-mist);
}

.aid__columns {
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.4fr);
  gap: 14px;
  align-items: start;
}

.aid__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.aitem {
  display: flex;
  flex-direction: column;
  gap: 8px;
  border: 0;
  border-radius: 16px;
  padding: 14px 15px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  text-align: left;
  transition:
    background var(--dur),
    box-shadow var(--dur);
}

.aitem:hover {
  background: #fff;
}

.aitem.is-active {
  background: #fff;
  box-shadow:
    inset 0 0 0 1px var(--color-lime-deep),
    0 10px 26px -20px rgba(19, 26, 21, 0.35);
}

.aitem__top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.aitem__remain {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: auto;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.aitem__remain.is-expired {
  color: var(--color-danger);
}

.aitem__preview {
  display: -webkit-box;
  overflow: hidden;
  font-size: 12.5px;
  font-weight: 550;
  line-height: 1.6;
  color: var(--color-ink);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.aitem__meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 4px 10px;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.aid__detail {
  border-radius: 22px;
  padding: 22px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.aid__detail-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.aid__detail-kicker {
  margin: 0;
  font-size: 10.5px;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.aid__detail-title {
  margin: 4px 0 0;
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.aid__impact {
  margin: 14px 0 0;
  border-radius: 12px;
  padding: 12px 14px;
  background: var(--color-warn-wash);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--color-warn);
}

.aid__impact.is-done {
  background: rgba(19, 26, 21, 0.035);
  color: var(--color-ink-2);
}

.facts {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin: 16px 0 0;
}

.facts--two {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.facts div {
  border-radius: 12px;
  padding: 10px 12px;
  background: rgba(19, 26, 21, 0.03);
}

.facts dt {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.facts dd {
  margin: 4px 0 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink);
  word-break: break-word;
}

.facts dd em {
  font-style: normal;
  font-weight: 500;
  color: var(--color-ink-3);
}

.qlist {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.qrow {
  border-radius: 12px;
  padding: 10px 12px;
  background: rgba(19, 26, 21, 0.025);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.qrow__head {
  margin: 0;
  font-size: 10px;
  color: var(--color-ink-3);
}

.qrow__stem {
  margin: 4px 0 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: var(--color-ink);
}

.aid__error {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 14px 0 0;
  border-radius: 10px;
  padding: 9px 11px;
  background: #fdf0ee;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-danger);
}

.aid__decided {
  margin: 14px 0 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

.aid__actions {
  display: flex;
  gap: 9px;
  margin-top: 18px;
}

.aid__expired {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 12px;
  color: var(--color-ink-3);
}

.aid__detail-empty {
  min-height: 360px;
  background: transparent;
  box-shadow: none;
}

.modal-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.modal-impact {
  margin: 0;
  border-radius: 12px;
  padding: 12px 14px;
  background: var(--color-warn-wash);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--color-warn);
}

.modal-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.reason {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.reason__label {
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.reason__input {
  width: 100%;
  resize: vertical;
  border: 1px solid var(--color-line);
  border-radius: 12px;
  padding: 10px 12px;
  background: rgba(255, 255, 255, 0.72);
  font: inherit;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--color-ink);
}

.reason__input:focus {
  border-color: var(--color-lime-deep);
  outline: 0;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.16);
}

.reason__count {
  align-self: flex-end;
  font-size: 10px;
  color: var(--color-ink-3);
}

.form-error {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 0;
  border-radius: 10px;
  padding: 8px 10px;
  background: #fdf0ee;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-danger);
}

.btn--danger {
  background: var(--color-danger);
  color: #fff;
}

.btn--danger:hover {
  background: #a73226;
}

.spinner {
  width: 12px;
  height: 12px;
  border: 1.5px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: aid-spin 0.7s linear infinite;
}

@keyframes aid-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 980px) {
  .aid__columns,
  .aid__loading {
    grid-template-columns: 1fr;
  }

  .facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .facts--two {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 620px) {
  .aid__bar {
    flex-direction: column;
    align-items: stretch;
  }

  .seg {
    width: 100%;
  }

  .seg__btn {
    flex: 1;
    justify-content: center;
  }

  .aid__detail {
    border-radius: 18px;
    padding: 16px;
  }

  .facts,
  .facts--two {
    grid-template-columns: 1fr;
  }

  .aid__actions {
    flex-direction: column;
  }

  .aid__actions .btn {
    width: 100%;
  }
}
</style>
