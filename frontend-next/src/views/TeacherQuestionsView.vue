<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppModal from '@/components/ui/AppModal.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import { questionsApi } from '@/api'
import type { BankQuestion, Difficulty, QuestionBank, QuestionUpdatePayload } from '@/api/types'
import { teacherErrorMessage, useTeacherClass } from '@/composables/useTeacherClass'
import { toast } from '@/composables/useToast'
import {
  answerKeys,
  difficultyLabel,
  formatAnswer,
  formatDateTime,
  questionTypeLabel,
} from '@/lib/format'

const route = useRoute()
const router = useRouter()
const classId = computed(() => Number(route.params.classId))
const { detail, loadingClass, classError, className, classPath, loadClass } =
  useTeacherClass(classId)

const loading = ref(true)
const errorText = ref('')
const banks = ref<QuestionBank[]>([])
const rows = ref<BankQuestion[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20

const bankId = ref(0)
const type = ref('')
const difficulty = ref('')
const status = ref('')
const keyword = ref('')

const selected = ref<BankQuestion | null>(null)
const detailOpen = ref(false)

const editOpen = ref(false)
const editing = ref<BankQuestion | null>(null)
const editStem = ref('')
const editBankId = ref(0)
const editTag = ref('')
const editDifficulty = ref('')
const editAnalysis = ref('')
const editError = ref('')
const saving = ref(false)

const deleteOpen = ref(false)
const deleting = ref(false)
const deleteTarget = ref<BankQuestion | null>(null)

let keywordTimer: number | null = null

const bankOptions = computed(() => [
  { value: 0, label: '全部题库' },
  ...banks.value.map((bank) => ({ value: bank.id, label: bank.name })),
])
const editBankOptions = computed(() => [
  { value: 0, label: '不归入题库' },
  ...banks.value.map((bank) => ({ value: bank.id, label: bank.name })),
])
const typeOptions = [
  { value: '', label: '全部题型' },
  { value: 'single', label: '单选' },
  { value: 'multiple', label: '多选' },
  { value: 'judge', label: '判断' },
  { value: 'blank', label: '填空' },
]
const difficultyOptions = [
  { value: '', label: '全部难度' },
  { value: 'easy', label: '简单' },
  { value: 'medium', label: '中等' },
  { value: 'hard', label: '困难' },
]
const statusOptions = [
  { value: '', label: '全部状态' },
  { value: 'draft', label: '草稿' },
  { value: 'published', label: '已发布' },
]
const editDifficultyOptions = [
  { value: '', label: '不标注' },
  { value: 'easy', label: '简单' },
  { value: 'medium', label: '中等' },
  { value: 'hard', label: '困难' },
]

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const hasFilters = computed(
  () => Boolean(bankId.value || type.value || difficulty.value || status.value || keyword.value.trim()),
)
const currentBankName = computed(
  () => banks.value.find((bank) => bank.id === bankId.value)?.name ?? '',
)

function statusLabel(value?: string | null): string {
  if (value === 'published') return '已发布'
  if (value === 'draft') return '草稿'
  return value || '—'
}

function isRight(question: BankQuestion, key: string): boolean {
  return answerKeys(question.answer).includes(key)
}

function answerText(question: BankQuestion): string {
  return formatAnswer(question.answer, question.type)
}

async function loadBanks(): Promise<void> {
  banks.value = (await questionsApi.banks(classId.value)) ?? []
}

async function load(resetPage = false): Promise<void> {
  if (resetPage) page.value = 1
  loading.value = true
  errorText.value = ''
  try {
    const result = await questionsApi.list(classId.value, {
      bank_id: bankId.value || undefined,
      type: type.value || undefined,
      difficulty: (difficulty.value || undefined) as Difficulty | undefined,
      status: status.value || undefined,
      keyword: keyword.value.trim() || undefined,
      page: page.value,
      page_size: pageSize,
    })
    rows.value = result.list ?? []
    total.value = result.total ?? rows.value.length
    if (page.value > pageCount.value) {
      page.value = pageCount.value
      await load()
    }
  } catch (cause) {
    rows.value = []
    total.value = 0
    errorText.value = teacherErrorMessage(cause, '题目加载失败')
  } finally {
    loading.value = false
  }
}

async function boot(): Promise<void> {
  booting.value = true
  const ok = await loadClass()
  if (!ok) {
    booting.value = false
    return
  }
  try {
    await loadBanks()
    const fromQuery = Number(route.query.bank_id)
    if (Number.isFinite(fromQuery) && fromQuery > 0) bankId.value = fromQuery
    await load(true)
  } catch (cause) {
    errorText.value = teacherErrorMessage(cause, '题目加载失败')
  } finally {
    booting.value = false
  }
}

const booting = ref(true)

function syncBankQuery(): void {
  const query = { ...route.query }
  if (bankId.value) query.bank_id = String(bankId.value)
  else delete query.bank_id
  void router.replace({ query })
}

function applyFilters(): void {
  syncBankQuery()
  void load(true)
}

function resetFilters(): void {
  bankId.value = 0
  type.value = ''
  difficulty.value = ''
  status.value = ''
  keyword.value = ''
  applyFilters()
}

function onKeywordInput(): void {
  if (keywordTimer !== null) window.clearTimeout(keywordTimer)
  keywordTimer = window.setTimeout(() => {
    void load(true)
  }, 320)
}

function gotoPage(next: number): void {
  const target = Math.min(Math.max(1, next), pageCount.value)
  if (target === page.value) return
  page.value = target
  void load()
}

function openDetail(question: BankQuestion): void {
  selected.value = question
  detailOpen.value = true
}

function openEdit(question: BankQuestion): void {
  editing.value = question
  editStem.value = question.stem
  editBankId.value = question.bank_id ?? 0
  editTag.value = question.knowledge_tag ?? ''
  editDifficulty.value = question.difficulty ?? ''
  editAnalysis.value = question.analysis ?? ''
  editError.value = ''
  editOpen.value = true
}

function openDelete(question: BankQuestion): void {
  deleteTarget.value = question
  deleteOpen.value = true
}

function replaceRow(next: BankQuestion): void {
  rows.value = rows.value.map((row) => (row.id === next.id ? next : row))
  if (selected.value?.id === next.id) selected.value = next
}

async function submitEdit(): Promise<void> {
  const current = editing.value
  if (!current || saving.value) return
  const stem = editStem.value.trim()
  if (!stem) {
    editError.value = '题干不能为空'
    return
  }
  const payload: QuestionUpdatePayload = {}
  if (stem !== current.stem) payload.stem = stem
  if ((editBankId.value || null) !== (current.bank_id ?? null)) {
    payload.bank_id = editBankId.value || null
  }
  if (editTag.value.trim() !== (current.knowledge_tag ?? '')) {
    payload.knowledge_tag = editTag.value.trim() || null
  }
  if ((editDifficulty.value || null) !== (current.difficulty ?? null)) {
    payload.difficulty = (editDifficulty.value || null) as Difficulty | null
  }
  if (editAnalysis.value.trim() !== (current.analysis ?? '')) {
    payload.analysis = editAnalysis.value.trim() || null
  }
  if (!Object.keys(payload).length) {
    editError.value = '没有改动需要保存'
    return
  }
  saving.value = true
  editError.value = ''
  try {
    const bankName = banks.value.find((bank) => bank.id === editBankId.value)?.name ?? null
    const updated = await questionsApi.update(current.id, payload)
    replaceRow({ ...updated, bank_name: updated.bank_id ? bankName : null })
    editOpen.value = false
    toast.success('题目已更新')
    if (payload.bank_id !== undefined) await loadBanks()
  } catch (cause) {
    editError.value = teacherErrorMessage(cause, '保存失败，请稍后重试')
  } finally {
    saving.value = false
  }
}

async function confirmDelete(): Promise<void> {
  const target = deleteTarget.value
  if (!target || deleting.value) return
  deleting.value = true
  try {
    await questionsApi.remove(target.id)
    rows.value = rows.value.filter((row) => row.id !== target.id)
    total.value = Math.max(0, total.value - 1)
    deleteOpen.value = false
    detailOpen.value = false
    deleteTarget.value = null
    selected.value = null
    toast.success('题目已删除')
    await loadBanks()
    if (!rows.value.length && page.value > 1) await load(true)
  } catch (cause) {
    toast.error(teacherErrorMessage(cause, '删除失败，请稍后重试'))
  } finally {
    deleting.value = false
  }
}

function goBanks(): void {
  void router.push(`/teacher/classes/${classId.value}/banks`)
}

function goPapers(): void {
  void router.push(`/teacher/classes/${classId.value}/papers`)
}

watch(
  () => route.query.bank_id,
  (value) => {
    const next = Number(value)
    const target = Number.isFinite(next) && next > 0 ? next : 0
    if (target !== bankId.value && !booting.value) {
      bankId.value = target
      void load(true)
    }
  },
)

watch(classId, () => void boot())

onMounted(() => {
  void boot()
})

onBeforeUnmount(() => {
  if (keywordTimer !== null) window.clearTimeout(keywordTimer)
})
</script>

<template>
  <div class="page questions">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">QUESTION LIBRARY · 题目</p>
        <h1 class="page-title">每一道题，都能追溯到题库和知识点。</h1>
        <p class="page-sub">
          <template v-if="detail">
            {{ className }} · 共 <b class="mono">{{ total }}</b> 道题
            <template v-if="currentBankName"> · 筛选《{{ currentBankName }}》</template>
          </template>
          <template v-else>按题库、题型、难度和知识点筛选，点开可看答案与解析。</template>
        </p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn--ghost btn--sm" @click="goBanks">
          <Icon name="layers" :size="14" />
          题库管理
        </button>
        <button type="button" class="btn btn--primary btn--sm" @click="goPapers">
          <Icon name="book" :size="14" />
          去组卷
        </button>
      </div>
    </header>

    <section class="q-filters reveal" aria-label="题目筛选">
      <label class="q-search">
        <Icon name="search" :size="15" />
        <input
          v-model="keyword"
          type="search"
          placeholder="搜题干或知识点"
          maxlength="100"
          aria-label="搜索题干或知识点"
          @input="onKeywordInput"
        />
      </label>
      <AppSelect v-model="bankId" :options="bankOptions" aria-label="按题库筛选" @update:model-value="applyFilters" />
      <AppSelect v-model="type" :options="typeOptions" aria-label="按题型筛选" @update:model-value="applyFilters" />
      <AppSelect
        v-model="difficulty"
        :options="difficultyOptions"
        aria-label="按难度筛选"
        @update:model-value="applyFilters"
      />
      <AppSelect v-model="status" :options="statusOptions" aria-label="按状态筛选" @update:model-value="applyFilters" />
      <button
        v-if="hasFilters"
        type="button"
        class="q-reset"
        @click="resetFilters"
      >
        <Icon name="close" :size="12" />
        清除筛选
      </button>
    </section>

    <div v-if="booting || loadingClass" class="q-skeleton" aria-label="题目加载中">
      <span v-for="index in 6" :key="index" class="q-sk-row">
        <span class="sk-line" style="width: 8%" />
        <span class="sk-line" style="width: 62%" />
      </span>
    </div>

    <div v-else-if="classError" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">班级信息没有加载出来</p>
      <p class="state-card__sub">{{ classError }}</p>
      <RouterLink :to="classPath" class="btn btn--ink btn--sm">返回班级</RouterLink>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">题目没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load()">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <div v-else-if="loading && !rows.length" class="q-skeleton" aria-label="题目加载中">
      <span v-for="index in 6" :key="index" class="q-sk-row">
        <span class="sk-line" style="width: 8%" />
        <span class="sk-line" style="width: 62%" />
      </span>
    </div>

    <div v-else-if="!rows.length" class="state-card">
      <span class="state-card__icon"><Icon name="file" :size="19" /></span>
      <p class="state-card__title">
        {{ hasFilters ? '没有符合条件的题目。' : '题库里还没有题目。' }}
      </p>
      <p class="state-card__sub">
        {{
          hasFilters
            ? '换个筛选条件试试，或者清除筛选看全部题目。'
            : '题目导入后会按题库归类；也可以在题库里先建好分类。'
        }}
      </p>
      <div class="q-empty-actions">
        <button v-if="hasFilters" type="button" class="btn btn--ink btn--sm" @click="resetFilters">
          清除筛选
        </button>
        <button type="button" class="btn btn--ghost btn--sm" @click="goBanks">
          去题库管理
          <Icon name="arrowRight" :size="13" />
        </button>
      </div>
    </div>

    <template v-else>
      <div class="q-list-head">
        <p class="q-list-count mono">{{ rows.length }} / {{ total }}</p>
        <p class="q-list-tip">点任意一行，查看选项、标准答案与解析。</p>
      </div>

      <ol class="q-list" :class="{ 'is-loading': loading }">
        <li v-for="question in rows" :key="question.id">
          <button type="button" class="q-row" @click="openDetail(question)">
            <span class="q-row__type">{{ questionTypeLabel(question.type) }}</span>
            <span class="q-row__body">
              <span class="q-row__stem">{{ question.stem }}</span>
              <span class="q-row__meta">
                <span class="q-row__bank">{{ question.bank_name || '未归入题库' }}</span>
                <template v-if="question.knowledge_tag">
                  <span class="q-row__sep">·</span>
                  <span>{{ question.knowledge_tag }}</span>
                </template>
                <template v-if="question.difficulty">
                  <span class="q-row__sep">·</span>
                  <span>{{ difficultyLabel(question.difficulty) }}</span>
                </template>
              </span>
            </span>
            <span class="q-row__status" :class="`is-${question.status}`">
              {{ statusLabel(question.status) }}
            </span>
            <span class="q-row__go"><Icon name="chevronRight" :size="15" /></span>
          </button>
        </li>
      </ol>

      <nav v-if="pageCount > 1" class="q-pager" aria-label="题目分页">
        <button type="button" class="btn btn--ghost btn--sm" :disabled="page <= 1 || loading" @click="gotoPage(page - 1)">
          <Icon name="arrowLeft" :size="13" />
          上一页
        </button>
        <span class="q-pager__count mono">{{ page }} / {{ pageCount }}</span>
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :disabled="page >= pageCount || loading"
          @click="gotoPage(page + 1)"
        >
          下一页
          <Icon name="arrowRight" :size="13" />
        </button>
      </nav>
    </template>

    <AppModal v-model="detailOpen" size="lg" title="题目详情">
      <article v-if="selected" class="q-detail">
        <div class="q-detail__head">
          <span class="q-detail__type">{{ questionTypeLabel(selected.type) }}</span>
          <span class="q-detail__status" :class="`is-${selected.status}`">
            {{ statusLabel(selected.status) }}
          </span>
          <span v-if="selected.difficulty" class="q-detail__tag">
            {{ difficultyLabel(selected.difficulty) }}
          </span>
          <span v-if="selected.knowledge_tag" class="q-detail__tag">{{ selected.knowledge_tag }}</span>
        </div>
        <p class="q-detail__stem">{{ selected.stem }}</p>
        <p class="q-detail__bank">
          归属：{{ selected.bank_name || '未归入题库' }}
          <span class="q-detail__sep">·</span>
          更新 {{ formatDateTime(selected.updated_at) }}
        </p>

        <ul v-if="selected.options?.length" class="q-options">
          <li
            v-for="option in selected.options"
            :key="option.key"
            class="q-option"
            :class="{ 'is-right': isRight(selected, option.key) }"
          >
            <span class="q-option__key mono">{{ option.key }}</span>
            <span class="q-option__text">{{ option.text }}</span>
            <span v-if="isRight(selected, option.key)" class="q-option__mark">
              <Icon name="check" :size="12" :stroke="2.5" />
            </span>
          </li>
        </ul>

        <div class="q-answer">
          <span class="q-answer__label">标准答案</span>
          <span class="q-answer__value">{{ answerText(selected) }}</span>
        </div>

        <div v-if="selected.analysis" class="q-analysis">
          <span class="q-analysis__label">解析</span>
          <p class="q-analysis__text">{{ selected.analysis }}</p>
        </div>
        <p v-else class="q-analysis__empty">这道题还没有解析。</p>
      </article>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="detailOpen = false">关闭</button>
        <button
          v-if="selected"
          type="button"
          class="btn btn--danger-ghost btn--sm"
          @click="openDelete(selected)"
        >
          <Icon name="trash" :size="13" />
          删除题目
        </button>
        <button
          v-if="selected"
          type="button"
          class="btn btn--primary btn--sm"
          @click="openEdit(selected)"
        >
          <Icon name="edit" :size="13" />
          编辑题目
        </button>
      </template>
    </AppModal>

    <AppModal
      v-model="editOpen"
      size="md"
      title="编辑题目"
      description="可改题干、题库归属、知识点、难度和解析；选项与标准答案保持不变。"
    >
      <form class="q-form" @submit.prevent="submitEdit">
        <label class="q-form__field">
          <span class="q-form__label">题干</span>
          <textarea v-model="editStem" class="q-form__textarea" rows="4" />
        </label>
        <div class="q-form__grid">
          <AppSelect v-model="editBankId" :options="editBankOptions" label="题库归属" />
          <AppSelect v-model="editDifficulty" :options="editDifficultyOptions" label="难度" />
        </div>
        <AppInput v-model="editTag" label="知识点" placeholder="例如：TCP 三次握手" :maxlength="60" />
        <label class="q-form__field">
          <span class="q-form__label">解析</span>
          <textarea
            v-model="editAnalysis"
            class="q-form__textarea"
            rows="4"
            placeholder="讲解这道题为什么这样答。"
          />
        </label>
        <p v-if="editError" class="q-form__error" role="alert">{{ editError }}</p>
      </form>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="saving" @click="editOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--primary btn--sm" :disabled="saving" @click="submitEdit">
          {{ saving ? '保存中…' : '保存修改' }}
        </button>
      </template>
    </AppModal>

    <AppModal v-model="deleteOpen" size="sm" title="删除这道题？">
      <p class="q-delete__text">
        题目会从题库中移除。如果它已被已发布试卷引用，后端会拒绝删除并保留原题。
      </p>
      <p class="q-delete__stem">{{ deleteTarget?.stem }}</p>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="deleting" @click="deleteOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--danger btn--sm" :disabled="deleting" @click="confirmDelete">
          {{ deleting ? '删除中…' : '确认删除' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.questions {
  padding-bottom: 96px;
}

/* ---------- 筛选 ---------- */
.q-filters {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 10px;
  margin-bottom: 20px;
  padding: 14px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.q-search {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 220px;
  flex: 1 1 240px;
  height: 44px;
  padding: 0 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  color: var(--color-ink-3);
}

.q-search:focus-within {
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.q-search input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  font-size: var(--text-base);
  color: var(--color-ink);
}

.q-filters :deep(.ui-select) {
  min-width: 132px;
  flex: 0 1 150px;
}

.q-filters :deep(.ui-select__label) {
  display: none;
}

.q-reset {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 44px;
  padding: 0 10px;
  border: 0;
  background: transparent;
  color: var(--color-ink-3);
  font-size: var(--text-xs);
  font-weight: 600;
}

.q-reset:hover {
  color: var(--color-danger);
}

/* ---------- 列表 ---------- */
.q-list-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.q-list-count {
  margin: 0;
  font-size: var(--text-xs);
  font-weight: 650;
  color: var(--color-ink-2);
}

.q-list-tip {
  margin: 0;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.q-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
  transition: opacity var(--dur);
}

.q-list.is-loading {
  opacity: 0.55;
}

.q-row {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 14px;
  padding: 14px 16px;
  border: 0;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.56);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  text-align: left;
  transition:
    transform var(--dur) var(--ease-out),
    background var(--dur),
    box-shadow var(--dur);
}

.q-row:hover {
  transform: translateY(-1px);
  background: rgba(255, 255, 255, 0.82);
  box-shadow: inset 0 0 0 1px var(--color-line), var(--shadow-card);
}

.q-row__type {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  flex: none;
  border-radius: 12px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: var(--text-xs);
  font-weight: 700;
}

.q-row__body {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 4px;
}

.q-row__stem {
  overflow: hidden;
  font-size: var(--text-base);
  font-weight: 550;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.q-row__meta {
  display: flex;
  align-items: center;
  gap: 5px;
  overflow: hidden;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
  white-space: nowrap;
}

.q-row__bank {
  font-weight: 600;
  color: var(--color-ink-2);
}

.q-row__sep {
  color: var(--color-line);
}

.q-row__status,
.q-detail__status {
  flex: none;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: var(--text-2xs);
  font-weight: 650;
}

.q-row__status.is-published,
.q-detail__status.is-published {
  background: var(--color-success-wash);
  color: var(--color-success);
}

.q-row__status.is-draft,
.q-detail__status.is-draft {
  background: rgba(19, 26, 21, 0.055);
  color: var(--color-ink-2);
}

.q-row__go {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border-radius: 50%;
  color: var(--color-ink-3);
  transition: background var(--dur), color var(--dur);
}

.q-row:hover .q-row__go {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

/* ---------- 分页 ---------- */
.q-pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin-top: 22px;
}

.q-pager__count {
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

/* ---------- 详情 ---------- */
.q-detail__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 7px;
}

.q-detail__type {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--color-ink);
  color: var(--color-paper-2);
  font-size: var(--text-2xs);
  font-weight: 650;
}

.q-detail__tag {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 9px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.05);
  color: var(--color-ink-2);
  font-size: var(--text-2xs);
  font-weight: 600;
}

.q-detail__stem {
  margin: 16px 0 0;
  font-size: var(--text-md);
  font-weight: 550;
  line-height: 1.7;
  color: var(--color-ink);
  white-space: pre-wrap;
}

.q-detail__bank {
  margin: 10px 0 0;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.q-detail__sep {
  margin: 0 4px;
  color: var(--color-line);
}

.q-options {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 18px 0 0;
  padding: 0;
  list-style: none;
}

.q-option {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.025);
}

.q-option.is-right {
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px rgba(154, 230, 0, 0.55);
}

.q-option__key {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  flex: none;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.8);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 10px;
  font-weight: 700;
  color: var(--color-ink-2);
}

.q-option.is-right .q-option__key {
  background: var(--color-lime);
  box-shadow: none;
  color: #16200a;
}

.q-option__text {
  flex: 1;
  min-width: 0;
  font-size: var(--text-base);
  line-height: 1.6;
  color: var(--color-ink-2);
}

.q-option__mark {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  flex: none;
  border-radius: 50%;
  background: var(--color-lime);
  color: #16200a;
}

.q-answer {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-top: 18px;
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--color-success-wash);
  box-shadow: inset 0 0 0 1px var(--color-success-line);
}

.q-answer__label {
  font-size: var(--text-2xs);
  font-weight: 650;
  letter-spacing: 0.1em;
  color: var(--color-success);
  text-transform: uppercase;
}

.q-answer__value {
  font-size: var(--text-base);
  font-weight: 650;
  color: var(--color-ink);
}

.q-analysis {
  margin-top: 18px;
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(19, 26, 21, 0.03);
}

.q-analysis__label {
  font-size: var(--text-2xs);
  font-weight: 650;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.q-analysis__text {
  margin: 8px 0 0;
  font-size: var(--text-base);
  line-height: 1.75;
  color: var(--color-ink-2);
  white-space: pre-wrap;
}

.q-analysis__empty {
  margin: 18px 0 0;
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

/* ---------- 表单 ---------- */
.q-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.q-form__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.q-form__label {
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.q-form__textarea {
  padding: 11px 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  font-size: var(--text-base);
  line-height: 1.65;
  resize: vertical;
}

.q-form__textarea:focus {
  outline: 0;
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.q-form__grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.q-form__error {
  margin: 0;
  border-radius: 10px;
  padding: 9px 12px;
  background: #fdf0ee;
  color: var(--color-danger);
  font-size: var(--text-xs);
}

.q-delete__text {
  margin: 0;
  font-size: var(--text-base);
  line-height: 1.75;
  color: var(--color-ink-2);
}

.q-delete__stem {
  display: -webkit-box;
  margin: 12px 0 0;
  overflow: hidden;
  padding: 12px 14px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.035);
  font-size: var(--text-sm);
  line-height: 1.6;
  color: var(--color-ink-2);
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
}

.q-empty-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
}

/* ---------- 骨架 ---------- */
.q-skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.q-sk-row {
  display: flex;
  align-items: center;
  gap: 16px;
  border-radius: 16px;
  padding: 20px 16px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.btn--danger {
  background: var(--color-danger);
  color: #fff;
}

.btn--danger:hover:not(:disabled) {
  background: #961b12;
}

.btn--danger-ghost {
  background: transparent;
  color: var(--color-danger);
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.24);
}

.btn--danger-ghost:hover {
  background: #fdf0ee;
}

@media (max-width: 900px) {
  .q-form__grid {
    grid-template-columns: 1fr;
  }

  .q-list-tip {
    display: none;
  }
}

@media (max-width: 640px) {
  .q-filters {
    padding: 12px;
  }

  .q-filters :deep(.ui-select) {
    flex: 1 1 46%;
  }

  .q-row {
    align-items: flex-start;
    gap: 10px;
    padding: 13px 12px;
  }

  .q-row__type {
    width: 38px;
    height: 38px;
  }

  .q-row__stem {
    display: -webkit-box;
    white-space: normal;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
  }

  .q-row__status {
    display: none;
  }

  .q-row__go {
    display: none;
  }
}
</style>
