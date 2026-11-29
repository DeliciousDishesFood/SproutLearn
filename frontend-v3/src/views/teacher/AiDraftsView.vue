<script setup lang="ts">
// M2「AI 待办」：外部 AI 的写操作只能在这里由教师 session 确认后执行。
// 页面不做任何写路径的旁路：确认 / 拒绝各调一个后端接口，失败即失败，不静默。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Clock } from 'lucide-vue-next'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseSelect from '@/components/ui/BaseSelect.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { aiDraftsApi, type AiDraft, type AiDraftStatus, type AiDraftType } from '@/api/aiDrafts'
import { isApiError, toUserMessage } from '@/api/client'
import { ERROR_CODE } from '@/utils/constants'
import { formatDateTime } from '@/utils/format'
import { useUiStore } from '@/stores/ui'
import { useToast } from '@/composables/useToast'

const ui = useUiStore()
const toast = useToast()

const DRAFT_TYPE_META: Record<AiDraftType, { label: string; tone: 'lime' | 'amber' | 'plain' }> = {
  import_questions: { label: '导入题目', tone: 'lime' },
  create_paper: { label: '创建试卷', tone: 'plain' },
  publish_paper: { label: '发布试卷', tone: 'amber' },
}

const STATUS_META: Record<AiDraftStatus, { label: string; tone: 'lime' | 'amber' | 'danger' | 'plain' }> = {
  pending: { label: '待确认', tone: 'amber' },
  confirmed: { label: '已确认', tone: 'lime' },
  rejected: { label: '已拒绝', tone: 'plain' },
  expired: { label: '已过期', tone: 'plain' },
  failed: { label: '执行失败', tone: 'danger' },
}

const QUESTION_TYPE_LABEL: Record<string, string> = {
  single: '单选',
  multiple: '多选',
  judge: '判断',
  blank: '填空',
}

const FILTER_OPTIONS = [
  { label: '待确认', value: 'pending' },
  { label: '全部', value: 'all' },
]

const drafts = ref<AiDraft[]>([])
const filter = ref<'pending' | 'all'>('pending')
const loading = ref(true)
const errorText = ref('')
const selectedId = ref<number | null>(null)
const now = ref(Date.now())

const confirmTarget = ref<AiDraft | null>(null)
const confirming = ref(false)
const confirmError = ref('')

const rejectTarget = ref<AiDraft | null>(null)
const rejectReason = ref('')
const rejecting = ref(false)
const rejectError = ref('')

let tick: number | undefined

const selected = computed<AiDraft | null>(
  () => drafts.value.find((item) => item.id === selectedId.value) ?? null,
)

function sourceLabel(source: string): string {
  if (source === 'mcp') return 'MCP'
  if (source === 'assistant') return '悬浮球'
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
  if (draft.draft_type === 'import_questions') {
    return `将向课程 ${draft.class_id} 导入 ${payload.questions?.length ?? 0} 道题，写入后不可撤销`
  }
  if (draft.draft_type === 'create_paper') {
    return `将在课程 ${draft.class_id} 用 ${payload.question_ids?.length ?? 0} 道题创建试卷《${payload.title ?? ''}》，创建后不可撤销`
  }
  if (draft.draft_type === 'publish_paper') {
    return `${draft.preview_text}，发布后学生立即可见，不可撤销`
  }
  return `${draft.preview_text}，不可撤销`
}

function totalScore(draft: AiDraft): number {
  const rows = draft.payload.questions ?? []
  return rows.reduce((sum, item) => sum + (typeof item.score === 'number' ? item.score : 5), 0)
}

function actionErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    // 后端对过期 / 状态流转复用了 40910，全局文案是作答语义，这里按草稿语境改写。
    if (error.code === ERROR_CODE.ATTEMPT_SUBMITTED) return '草稿已过期或状态已变更，请刷新列表'
    if (error.code === ERROR_CODE.NOT_FOUND) return '草稿不存在或已被删除'
  }
  return toUserMessage(error)
}

async function refreshPendingCount(): Promise<void> {
  try {
    const result = await aiDraftsApi.list('pending')
    ui.setPendingDraftCount(result.list?.length ?? 0)
  } catch {
    // 红点计数失败不影响页面主体
  }
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const result = await aiDraftsApi.list(filter.value === 'pending' ? 'pending' : undefined)
    drafts.value = result.list ?? []
    if (filter.value === 'pending') ui.setPendingDraftCount(drafts.value.length)
    else void refreshPendingCount()
    if (!drafts.value.some((item) => item.id === selectedId.value)) {
      selectedId.value = drafts.value[0]?.id ?? null
    }
  } catch (error) {
    errorText.value = toUserMessage(error)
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
    toast.success(result.already ? '该草稿此前已确认执行' : '已确认执行，审计已记录')
    await load()
  } catch (error) {
    confirmError.value = actionErrorMessage(error)
    // 过期 / 状态变化后刷新列表，避免继续对着旧态确认。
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
  } catch (error) {
    rejectError.value = actionErrorMessage(error)
    void load()
  } finally {
    rejecting.value = false
  }
}

onMounted(() => {
  void load()
  // 有效期倒计时：30s 刷新一次，避免整页重渲染。
  tick = window.setInterval(() => {
    now.value = Date.now()
  }, 30000)
})

onBeforeUnmount(() => {
  if (tick) window.clearInterval(tick)
})
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <p class="page-head__crumb">管理 · AI 待办</p>
      <h1>AI 待办</h1>
      <p class="page-head__lede">外部 AI 只能提议，写操作必须由你在这里确认后才会执行。</p>
    </div>
  </header>

  <p v-if="errorText" class="notice notice--danger">{{ errorText }}</p>

  <div class="columns ai-page">
    <section class="card">
      <header class="card__head">
        <h2>待办列表</h2>
        <span class="row row--wrap">
          <span class="card__meta">共 {{ drafts.length }} 条</span>
          <div class="ai-filter">
            <BaseSelect
              :model-value="filter"
              :options="FILTER_OPTIONS"
              size="sm"
              aria-label="筛选待办"
              @update:model-value="(value) => changeFilter(value === 'all' ? 'all' : 'pending')"
            />
          </div>
        </span>
      </header>

      <p v-if="loading" class="loading-line">正在读取 AI 待办…</p>
      <EmptyState
        v-else-if="drafts.length === 0"
        title="暂无 AI 待办"
        description="外部 AI 提议的操作会出现在这里，需你确认后才会执行"
      />
      <div v-else class="ai-list">
        <button
          v-for="draft in drafts"
          :key="draft.id"
          type="button"
          class="ai-item"
          :class="{ 'is-active': draft.id === selectedId }"
          :aria-current="draft.id === selectedId ? 'true' : undefined"
          @click="selectedId = draft.id"
        >
          <span class="ai-item__top">
            <BaseBadge :tone="DRAFT_TYPE_META[draft.draft_type].tone">
              {{ DRAFT_TYPE_META[draft.draft_type].label }}
            </BaseBadge>
            <BaseBadge v-if="filter === 'all'" :tone="STATUS_META[draft.status].tone">
              {{ STATUS_META[draft.status].label }}
            </BaseBadge>
            <span
              v-if="draft.status === 'pending'"
              class="ai-remain"
              :class="{ 'is-expired': isExpired(draft) }"
            >
              <Clock :size="12" aria-hidden="true" />
              {{ remainingText(draft) }}
            </span>
          </span>
          <span class="ai-item__preview">{{ draft.preview_text }}</span>
          <span class="ai-item__meta">
            <span>来源：{{ sourceLabel(draft.source) }}</span>
            <span>{{ formatDateTime(draft.created_at) }}</span>
          </span>
        </button>
      </div>
    </section>

    <section class="card">
      <template v-if="!selected">
        <header class="card__head"><h2>详情</h2></header>
        <p class="small tertiary">从左侧选择一条待办查看结构化预览。</p>
      </template>

      <template v-else>
        <header class="card__head">
          <h2>{{ DRAFT_TYPE_META[selected.draft_type].label }} · 草稿 #{{ selected.id }}</h2>
          <BaseBadge :tone="STATUS_META[selected.status].tone">
            {{ STATUS_META[selected.status].label }}
          </BaseBadge>
        </header>

        <div class="ai-stack">
          <p class="ai-impact">{{ impactText(selected) }}</p>

          <dl class="ai-kv">
            <dt>目标课程</dt>
            <dd>课程 {{ selected.class_id }}</dd>
            <dt>来源</dt>
            <dd>{{ sourceLabel(selected.source) }}</dd>
            <dt>创建时间</dt>
            <dd>{{ formatDateTime(selected.created_at) }}</dd>
            <dt>有效期</dt>
            <dd>
              {{ formatDateTime(selected.expires_at) }}
              <template v-if="selected.status === 'pending'">
                （{{ remainingText(selected) }}）
              </template>
            </dd>
          </dl>

          <template v-if="selected.draft_type === 'import_questions'">
            <dl class="ai-kv">
              <dt>导入题数</dt>
              <dd>{{ selected.payload.questions?.length ?? 0 }} 道</dd>
              <dt>题目总分</dt>
              <dd>{{ totalScore(selected) }} 分</dd>
            </dl>
            <div class="ai-qlist">
              <div v-for="(question, index) in selected.payload.questions ?? []" :key="index" class="ai-q">
                <p class="ai-q__head">
                  第 {{ index + 1 }} 题 · {{ QUESTION_TYPE_LABEL[question.type] ?? question.type }}
                  · {{ question.score ?? 5 }} 分
                </p>
                <p>{{ question.stem }}</p>
              </div>
            </div>
          </template>

          <template v-else-if="selected.draft_type === 'create_paper'">
            <dl class="ai-kv">
              <dt>试卷标题</dt>
              <dd>{{ selected.payload.title }}</dd>
              <dt>组卷题目</dt>
              <dd>{{ selected.payload.question_ids?.length ?? 0 }} 道</dd>
              <dt>截止时间</dt>
              <dd>{{ formatDateTime(selected.payload.due_at) }}</dd>
            </dl>
          </template>

          <template v-else-if="selected.draft_type === 'publish_paper'">
            <dl class="ai-kv">
              <dt>发布对象</dt>
              <dd>课程 {{ selected.class_id }} 的在读学生</dd>
              <dt>试卷编号</dt>
              <dd>#{{ selected.payload.paper_id }}</dd>
              <dt>截止时间</dt>
              <dd>{{ selected.payload.due_at ? formatDateTime(selected.payload.due_at) : '未设置' }}</dd>
            </dl>
          </template>

          <p v-if="selected.status === 'failed' && selected.error_message" class="notice notice--danger">
            执行失败：{{ selected.error_message }}
          </p>
          <p v-else-if="selected.decided_at" class="small tertiary">
            处理时间：{{ formatDateTime(selected.decided_at) }}
          </p>

          <div v-if="selected.status === 'pending'" class="ai-detail__actions">
            <template v-if="isExpired(selected)">
              <p class="small tertiary">草稿已过期，无法执行；请让外部 AI 重新提议。</p>
            </template>
            <template v-else>
              <BaseButton variant="primary" @click="openConfirm(selected)">确认执行</BaseButton>
              <BaseButton variant="danger" @click="openReject(selected)">拒绝</BaseButton>
            </template>
          </div>
        </div>
      </template>
    </section>
  </div>

  <!-- 二次确认：确认前明确影响面与不可撤销。 -->
  <ConfirmDialog
    :open="Boolean(confirmTarget)"
    title="确认执行这条 AI 提议？"
    :target="confirmTarget ? impactText(confirmTarget) : ''"
    message="确认后立即写入班级数据并记录审计，操作不可撤销。"
    confirm-label="确认执行"
    tone="danger"
    :loading="confirming"
    :error="confirmError"
    @cancel="confirmTarget = null"
    @confirm="doConfirm"
  />

  <BaseModal
    :open="Boolean(rejectTarget)"
    title="拒绝这条 AI 提议"
    description="拒绝后草稿不会执行，并从待确认列表移除。"
    :close-on-mask="!rejecting"
    @close="rejectTarget = null"
  >
    <div class="ai-stack">
      <p class="ai-impact">{{ rejectTarget ? rejectTarget.preview_text : '' }}</p>
      <label class="ai-field">
        <span>拒绝原因（可选）</span>
        <textarea
          v-model="rejectReason"
          class="input"
          rows="3"
          placeholder="例如：题目难度不合适，稍后重新组卷"
        />
      </label>
      <p v-if="rejectError" class="form-error" role="alert">{{ rejectError }}</p>
    </div>
    <template #footer>
      <BaseButton :disabled="rejecting" @click="rejectTarget = null">取消</BaseButton>
      <BaseButton variant="danger" :loading="rejecting" @click="doReject">确认拒绝</BaseButton>
    </template>
  </BaseModal>
</template>

<style scoped>
/* 两栏在 860px 以下自动堆叠（.columns 全局规则）。 */
.ai-page {
  align-items: start;
}

.ai-filter {
  width: 132px;
}

.ai-list {
  display: flex;
  flex-direction: column;
  margin-top: 2px;
}

.ai-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  padding: 13px 10px;
  border: 0;
  border-top: 1px solid var(--line-soft);
  border-radius: 10px;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.ai-item:first-child {
  border-top: 0;
}

.ai-item:hover {
  background: var(--surface-alt);
}

.ai-item.is-active {
  background: var(--lime-wash);
  box-shadow: inset 2px 0 0 var(--lime);
}

.ai-item__top {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ai-item__preview {
  display: -webkit-box;
  overflow: hidden;
  color: var(--text);
  font-size: 13px;
  line-height: 1.55;
  word-break: break-word;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.ai-item__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  color: var(--text-3);
  font-size: 11.5px;
}

.ai-remain {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
  color: var(--amber);
  font-size: 11.5px;
}

.ai-remain.is-expired {
  color: var(--danger);
  font-weight: 600;
}

.ai-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}

.ai-impact {
  padding: 10px 12px;
  border: 1px solid var(--amber-line);
  border-radius: 10px;
  background: var(--amber-soft);
  font-size: 12.5px;
  line-height: 1.6;
  word-break: break-word;
}

.ai-kv {
  display: grid;
  grid-template-columns: 76px minmax(0, 1fr);
  gap: 8px 12px;
  font-size: 12.5px;
  line-height: 1.55;
}

.ai-kv dt {
  color: var(--muted);
}

.ai-kv dd {
  word-break: break-word;
}

.ai-qlist {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 280px;
  padding-right: 4px;
  overflow: auto;
}

.ai-q {
  padding: 9px 10px;
  border: 1px solid var(--line-soft);
  border-radius: 10px;
  background: var(--surface-alt);
  font-size: 12.5px;
  line-height: 1.55;
  word-break: break-word;
}

.ai-q__head {
  margin-bottom: 4px;
  color: var(--text-3);
  font-size: 11.5px;
}

.ai-detail__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding-top: 2px;
}

.ai-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
  color: var(--muted);
}

.ai-field .input {
  color: var(--text);
  resize: vertical;
}
</style>
