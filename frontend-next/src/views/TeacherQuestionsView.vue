<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppModal from '@/components/ui/AppModal.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import { questionsApi } from '@/api'
import type {
  BankQuestion,
  Difficulty,
  ImportPreviewResult,
  QuestionBank,
  QuestionUpdatePayload,
} from '@/api/types'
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
const editType = ref('single')
const editOptions = ref<Array<{ key: string; text: string }>>([])
const editAnswerKeys = ref<string[]>([])
const editJudgeValue = ref('true')
const editBlankAnswer = ref('')
const editBankId = ref(0)
const editTag = ref('')
const editDifficulty = ref('')
const editAnalysis = ref('')
const editError = ref('')
const saving = ref(false)

const deleteOpen = ref(false)
const deleting = ref(false)
const deleteTarget = ref<BankQuestion | null>(null)

/* ---------- 导入 ---------- */
const importOpen = ref(false)
const importStep = ref<1 | 2 | 3>(1)
const importText = ref('')
const importFilename = ref('')
/** 二进制文档（PDF/Word/PPT/Excel）原样保留，交给后端 AI 抽取文本。 */
const importFile = ref<File | null>(null)
const importError = ref('')
const importBusy = ref(false)
const templatePreview = ref<ImportPreviewResult | null>(null)
const aiPreview = ref<ImportPreviewResult | null>(null)
const aiBusy = ref(false)
const aiTried = ref(false)
const aiError = ref('')
const importMode = ref<'template' | 'ai'>('template')
const importBankId = ref(0)
const commitBusy = ref(false)
const importFileInput = ref<HTMLInputElement | null>(null)

/* ---------- 讲评 ---------- */
const explainTargetId = ref<number | null>(null)
const explainText = ref('')
const explainEngine = ref('')
const explainStatus = ref<'idle' | 'streaming' | 'done' | 'error'>('idle')
const explainError = ref('')
let explainAbort: AbortController | null = null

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
const editTypeOptions = [
  { value: 'single', label: '单选' },
  { value: 'multiple', label: '多选' },
  { value: 'judge', label: '判断' },
  { value: 'blank', label: '填空' },
]
const judgeOptions = [
  { value: 'true', label: '正确' },
  { value: 'false', label: '错误' },
]
const importBankOptions = computed(() => [
  { value: 0, label: '自动创建「导入题库」' },
  ...banks.value.map((bank) => ({ value: bank.id, label: bank.name })),
])
const importSource = computed<ImportPreviewResult | null>(() =>
  importMode.value === 'ai' ? aiPreview.value ?? templatePreview.value : templatePreview.value,
)
const importStepText = computed(() => {
  if (importStep.value === 1) return '粘贴或选择文本，先做模板解析'
  if (importStep.value === 2) return '模板已解析；再做一次 AI 识别，对比两边的题量'
  return '选择目标题库并确认入库'
})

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
  if (explainTargetId.value !== question.id) resetExplain()
  selected.value = question
  detailOpen.value = true
}

function openEdit(question: BankQuestion): void {
  editing.value = question
  editStem.value = question.stem
  editType.value = question.type
  editOptions.value = (question.options ?? []).map((option) => ({
    key: option.key,
    text: option.text,
  }))
  editAnswerKeys.value = answerKeys(question.answer)
  editJudgeValue.value =
    question.answer === true || String(question.answer).toLowerCase() === 'true' ? 'true' : 'false'
  editBlankAnswer.value = Array.isArray(question.answer)
    ? question.answer.map((item) => String(item)).join('\n')
    : question.answer === null || question.answer === undefined
      ? ''
      : String(question.answer)
  editBankId.value = question.bank_id ?? 0
  editTag.value = question.knowledge_tag ?? ''
  editDifficulty.value = question.difficulty ?? ''
  editAnalysis.value = question.analysis ?? ''
  editError.value = ''
  editOpen.value = true
}

function addEditOption(): void {
  const used = new Set(editOptions.value.map((option) => option.key.toUpperCase()))
  const key = 'ABCDEFGH'.split('').find((letter) => !used.has(letter))
  if (!key || editOptions.value.length >= 8) return
  editOptions.value = [...editOptions.value, { key, text: '' }]
}

function removeEditOption(index: number): void {
  const removed = editOptions.value[index]
  if (!removed) return
  editOptions.value = editOptions.value.filter((_, i) => i !== index)
  editAnswerKeys.value = editAnswerKeys.value.filter((key) => key !== removed.key)
}

function toggleEditAnswer(key: string): void {
  if (editType.value === 'single') {
    editAnswerKeys.value = [key]
    return
  }
  editAnswerKeys.value = editAnswerKeys.value.includes(key)
    ? editAnswerKeys.value.filter((item) => item !== key)
    : [...editAnswerKeys.value, key].sort()
}

function openDelete(question: BankQuestion): void {
  deleteTarget.value = question
  deleteOpen.value = true
}

function replaceRow(next: BankQuestion): void {
  rows.value = rows.value.map((row) => (row.id === next.id ? next : row))
  if (selected.value?.id === next.id) selected.value = next
}

function normalizedEditOptions(): Array<{ key: string; text: string }> | null {
  if (editType.value !== 'single' && editType.value !== 'multiple') return null
  return editOptions.value
    .map((option) => ({ key: option.key.trim().toUpperCase(), text: option.text.trim() }))
    .filter((option) => option.key && option.text)
}

function normalizedEditAnswer(): unknown {
  if (editType.value === 'single') return editAnswerKeys.value[0] ?? ''
  if (editType.value === 'multiple') return [...editAnswerKeys.value].sort()
  if (editType.value === 'judge') return editJudgeValue.value === 'true'
  return editBlankAnswer.value
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function validateEdit(): string {
  if (!editStem.value.trim()) return '题干不能为空'
  if (editType.value === 'single' || editType.value === 'multiple') {
    const options = normalizedEditOptions() ?? []
    if (options.length < 2) return '选择题至少需要两个有内容的选项'
    const keys = new Set(options.map((option) => option.key))
    if (keys.size !== options.length) return '选项 key 不能重复'
    if (!editAnswerKeys.value.length) return '请勾选标准答案'
    if (editAnswerKeys.value.some((key) => !keys.has(key))) return '标准答案不在选项中'
    if (editType.value === 'single' && editAnswerKeys.value.length !== 1) return '单选题只能有一个答案'
  }
  if (editType.value === 'blank') {
    const answers = normalizedEditAnswer() as string[]
    if (!answers.length) return '填空题至少填写一个答案'
  }
  return ''
}

async function submitEdit(): Promise<void> {
  const current = editing.value
  if (!current || saving.value) return
  const stem = editStem.value.trim()
  const validation = validateEdit()
  if (validation) {
    editError.value = validation
    return
  }
  const payload: QuestionUpdatePayload = {}
  if (editType.value !== current.type) payload.type = editType.value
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
  const nextOptions = normalizedEditOptions()
  if (JSON.stringify(nextOptions) !== JSON.stringify(current.options ?? null)) {
    payload.options = nextOptions
  }
  const nextAnswer = normalizedEditAnswer()
  if (JSON.stringify(nextAnswer) !== JSON.stringify(current.answer)) {
    payload.answer = nextAnswer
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

/* ---------- 导入闭环 ---------- */
function resetImport(): void {
  importStep.value = 1
  importText.value = ''
  importFilename.value = ''
  importFile.value = null
  importError.value = ''
  templatePreview.value = null
  aiPreview.value = null
  aiTried.value = false
  aiError.value = ''
  importMode.value = 'template'
  importBankId.value = bankId.value || 0
  if (importFileInput.value) importFileInput.value.value = ''
}

function openImport(): void {
  resetImport()
  importOpen.value = true
}

function importErrorText(cause: unknown, fallback: string): string {
  const data = (cause as { data?: { errors?: Array<{ row?: number; message?: string }> } }).data
  if (data?.errors?.length) {
    const rows = data.errors
      .slice(0, 3)
      .map((item) => `第 ${item.row ?? '?'} 行：${item.message ?? '格式不合法'}`)
      .join('；')
    return `${rows}${data.errors.length > 3 ? '…' : ''}`
  }
  return teacherErrorMessage(cause, fallback)
}

const TEXT_EXTS = ['txt', 'md', 'markdown', 'csv']
const BINARY_EXTS = ['pdf', 'docx', 'pptx', 'xlsx', 'xls', 'json']
const MAX_BINARY_BYTES = 20 * 1024 * 1024

/** 二进制文档直接走 AI 识别，模板解析只认结构化/纯文本。 */
function isBinaryDoc(name: string): boolean {
  return BINARY_EXTS.some((ext) => name.endsWith(`.${ext}`))
}

async function onImportFile(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const lower = file.name.toLowerCase()
  const ext = lower.slice(lower.lastIndexOf('.') + 1)
  const known = TEXT_EXTS.includes(ext) || BINARY_EXTS.includes(ext)
  if (!known) {
    importError.value = '支持 PDF / Word / PPT / Excel / CSV / JSON / TXT / MD 文件。'
    input.value = ''
    return
  }
  if (file.size > MAX_BINARY_BYTES) {
    importError.value = '文件超过 20MB，请拆分后导入。'
    input.value = ''
    return
  }
  if (isBinaryDoc(lower)) {
    // 二进制文档无法在前端读成文本：只记下文件，等「AI 智能识别」时整份上传。
    importFile.value = file
    importFilename.value = file.name
    importText.value = ''
    importError.value = ''
    input.value = ''
    return
  }
  if (file.size > 2 * 1024 * 1024) {
    importError.value = '文本文件超过 2MB，请拆分后导入。'
    input.value = ''
    return
  }
  try {
    importText.value = await file.text()
    importFile.value = null
    importFilename.value = file.name
    importError.value = ''
  } catch {
    importError.value = '文件读取失败，请换一个文本文件重试。'
  } finally {
    input.value = ''
  }
}

function importBlob(): Blob {
  return new Blob([importText.value], { type: 'text/plain;charset=utf-8' })
}

function importName(): string {
  return importFilename.value || '粘贴题目.md'
}

/**
 * 后端 `import/preview` 当前只接收 .json/.xlsx/.xls/.csv，不接 .txt/.md。
 * 粘贴文本在这里转成 CSV（仍由后端做真实解析），AI 对比则使用原文。
 * 这是前后端契约差异的前端兼容层，不改后端。
 */
function looksLikeCsv(text: string): boolean {
  const first = text.split(/\r?\n/).find((line) => line.trim()) ?? ''
  const lower = first.toLowerCase()
  return (
    lower.includes(',') &&
    (lower.includes('stem') || lower.includes('题干')) &&
    (lower.includes('answer') || lower.includes('答案'))
  )
}

function csvCell(value: string): string {
  return `"${value.replace(/"/g, '""')}"`
}

interface PastedQuestion {
  type: string
  stem: string
  options: Array<{ key: string; text: string }>
  answer: string
  analysis: string
  tag: string
  difficulty: string
}

function parsePastedQuestions(text: string): PastedQuestion[] {
  const difficultyMap: Record<string, string> = {
    简单: 'easy',
    容易: 'easy',
    easy: 'easy',
    中等: 'medium',
    medium: 'medium',
    困难: 'hard',
    难: 'hard',
    hard: 'hard',
  }
  const typeMap: Record<string, string> = {
    单选: 'single',
    单选题: 'single',
    多选: 'multiple',
    多选题: 'multiple',
    判断: 'judge',
    判断题: 'judge',
    填空: 'blank',
    填空题: 'blank',
  }
  let blocks = text.replace(/\r\n/g, '\n').trim().split(/\n\s*\n+/)
  if (blocks.length <= 1) {
    const numbered = text.split(/\n(?=\s*\d+\s*[.、)]\s*)/)
    if (numbered.length > 1) blocks = numbered
  }
  const questions: PastedQuestion[] = []
  for (const block of blocks) {
    const lines = block
      .split('\n')
      .map((line) => line.trim())
      .filter(Boolean)
    if (!lines.length) continue
    const stemParts: string[] = []
    const options: Array<{ key: string; text: string }> = []
    let answer = ''
    let analysis = ''
    let tag = ''
    let difficulty = ''
    let explicitType = ''
    for (const line of lines) {
      const option = line.match(/^([A-F])[.、)]\s*(.+)$/i)
      if (option) {
        options.push({ key: option[1].toUpperCase(), text: option[2].trim() })
        continue
      }
      const answerMatch = line.match(/^(答案|正确答案|参考答案)\s*[：:]\s*(.*)$/)
      if (answerMatch) {
        answer = answerMatch[2].trim()
        continue
      }
      const analysisMatch = line.match(/^(解析|答案解析|讲解)\s*[：:]\s*(.*)$/)
      if (analysisMatch) {
        analysis = analysisMatch[2].trim()
        continue
      }
      const tagMatch = line.match(/^(知识点|考点|标签)\s*[：:]\s*(.*)$/)
      if (tagMatch) {
        tag = tagMatch[2].trim()
        continue
      }
      const difficultyMatch = line.match(/^难度\s*[：:]\s*(.*)$/)
      if (difficultyMatch) {
        difficulty = difficultyMap[difficultyMatch[1].trim()] ?? ''
        continue
      }
      const typeMatch = line.match(/^题型\s*[：:]\s*(.*)$/)
      if (typeMatch) {
        explicitType = typeMap[typeMatch[1].trim()] ?? ''
        continue
      }
      if (!options.length && !answer && !analysis) {
        stemParts.push(line.replace(/^\d+\s*[.、)]\s*/, ''))
      }
    }
    const stem = stemParts.join(' ').trim()
    if (!stem) continue
    if (!answer && !options.length && !explicitType) continue
    const type =
      explicitType ||
      (options.length
        ? /[,，、;；]/.test(answer)
          ? 'multiple'
          : 'single'
        : /^(对|错|正确|错误|true|false|是|否)$/i.test(answer)
          ? 'judge'
          : 'blank')
    questions.push({ type, stem, options, answer, analysis, tag, difficulty })
  }
  return questions
}

function pastedTextToCsv(text: string): string {
  if (looksLikeCsv(text)) return text
  const questions = parsePastedQuestions(text)
  if (!questions.length) return text
  const letters = 'ABCDEF'.split('')
  const headers = [
    'type',
    'stem',
    ...letters.map((letter) => `option${letter}`),
    'answer',
    'analysis',
    'knowledge_tag',
    'difficulty',
  ]
  const rows = questions.map((question) => [
    question.type,
    question.stem,
    ...letters.map((letter) => question.options.find((item) => item.key === letter)?.text ?? ''),
    question.answer,
    question.analysis,
    question.tag,
    question.difficulty,
  ])
  return [headers, ...rows].map((row) => row.map(csvCell).join(',')).join('\r\n')
}

/** 模板预览的传输文件：CSV/JSON 原样；txt/md/粘贴文本转 CSV。 */
function templateUpload(): { blob: Blob; filename: string } {
  const name = importName().toLowerCase()
  if (name.endsWith('.csv') || name.endsWith('.json')) {
    return { blob: importBlob(), filename: importName() }
  }
  const base = importFilename.value.replace(/\.[^.]+$/, '') || '粘贴题目'
  return {
    blob: new Blob([pastedTextToCsv(importText.value)], { type: 'text/csv;charset=utf-8' }),
    filename: `${base}.csv`,
  }
}

/** AI 预览：二进制文档整份上传，文本/粘贴内容走原文。 */
function aiUpload(): { blob: Blob; filename: string } {
  if (importFile.value) return { blob: importFile.value, filename: importFile.value.name }
  return { blob: importBlob(), filename: importName() }
}

async function runImportPreview(): Promise<void> {
  if (importBusy.value || aiBusy.value) return
  if (importFile.value) {
    // PDF/Word/PPT/Excel 没有模板结构，直接进 AI 识别。
    importError.value = ''
    await runAiPreview()
    return
  }
  if (!importText.value.trim()) {
    importError.value = '先粘贴题目文本，或选择一个文档文件（PDF/Word/PPT/Excel/CSV/TXT/MD）。'
    return
  }
  importBusy.value = true
  importError.value = ''
  templatePreview.value = null
  aiPreview.value = null
  aiTried.value = false
  aiError.value = ''
  importMode.value = 'template'
  try {
    const upload = templateUpload()
    templatePreview.value = await questionsApi.importPreview(
      classId.value,
      upload.blob,
      upload.filename,
      importBankId.value || undefined,
    )
    importStep.value = 2
    toast.success(`模板解析到 ${templatePreview.value.total} 题`)
  } catch (cause) {
    importError.value = importErrorText(cause, '解析失败，请检查文本格式')
  } finally {
    importBusy.value = false
  }
}

async function runAiPreview(): Promise<void> {
  if (aiBusy.value || importBusy.value) return
  if (!templatePreview.value && !importFile.value) {
    importError.value = '先做一次模板解析，再让 AI 对比识别。'
    return
  }
  aiBusy.value = true
  aiError.value = ''
  aiTried.value = true
  try {
    const upload = aiUpload()
    aiPreview.value = await questionsApi.aiPreview(
      classId.value,
      upload.blob,
      upload.filename,
      importBankId.value || undefined,
      50,
    )
    importStep.value = 3
    if (importFile.value) {
      // 没有模板结果可比，直接采用 AI 识别。
      importMode.value = 'ai'
    } else if (aiPreview.value.valid_count > 0) {
      // 默认仍用模板结果；AI 结果作为对比项，由教师显式选择。
      importMode.value = 'template'
    }
    toast.success(`AI 识别到 ${aiPreview.value.valid_count} 题`)
  } catch (cause) {
    aiPreview.value = null
    aiError.value = importErrorText(cause, 'AI 识别暂不可用，可继续使用模板结果')
    importStep.value = 3
    importMode.value = 'template'
  } finally {
    aiBusy.value = false
  }
}

function chooseImportMode(mode: 'template' | 'ai'): void {
  if (mode === 'ai' && !aiPreview.value) return
  if (mode === 'template' && !templatePreview.value) return
  importMode.value = mode
}

async function commitImport(): Promise<void> {
  if (commitBusy.value) return
  const source = importSource.value
  if (!source?.token) {
    importError.value = '还没有可提交的解析结果，请先预览。'
    return
  }
  if (!aiTried.value) {
    importError.value = '请先做一次 AI 预览对比，再确认入库。'
    return
  }
  if (source.error_count > 0) {
    importError.value = `仍有 ${source.error_count} 题有警告，修正文本后重新解析才能入库。`
    return
  }
  if (source.valid_count <= 0) {
    importError.value = '没有解析到有效题目，检查文本后重试。'
    return
  }
  commitBusy.value = true
  importError.value = ''
  try {
    const result = await questionsApi.importCommit(classId.value, {
      token: source.token,
      bank_id: importBankId.value || null,
    })
    toast.success(`已入库 ${result.inserted} 道题`)
    importOpen.value = false
    await loadBanks()
    await load(true)
  } catch (cause) {
    importError.value = importErrorText(cause, '入库失败，请稍后重试')
  } finally {
    commitBusy.value = false
  }
}

/* ---------- 讲评 SSE ---------- */
function resetExplain(): void {
  explainAbort?.abort()
  explainAbort = null
  explainTargetId.value = null
  explainText.value = ''
  explainEngine.value = ''
  explainStatus.value = 'idle'
  explainError.value = ''
}

async function startExplain(question: BankQuestion): Promise<void> {
  if (explainStatus.value === 'streaming') return
  resetExplain()
  explainTargetId.value = question.id
  explainStatus.value = 'streaming'
  explainText.value = ''
  const controller = new AbortController()
  explainAbort = controller
  try {
    await questionsApi.explainStream(
      question.id,
      {
        onMeta: (meta) => {
          if (typeof meta.engine === 'string') explainEngine.value = meta.engine
        },
        onDelta: (content) => {
          explainText.value += content
        },
        onDone: (payload) => {
          if (typeof payload.engine === 'string') explainEngine.value = payload.engine
          explainStatus.value = 'done'
        },
      },
      controller.signal,
    )
    if (explainStatus.value === 'streaming') explainStatus.value = 'done'
  } catch (cause) {
    if ((cause as Error)?.name === 'AbortError') {
      explainStatus.value = explainText.value ? 'done' : 'idle'
      return
    }
    explainStatus.value = 'error'
    explainError.value = teacherErrorMessage(cause, '讲评失败，请稍后重试')
  } finally {
    if (explainAbort === controller) explainAbort = null
  }
}

function stopExplain(): void {
  explainAbort?.abort()
  explainAbort = null
  if (explainStatus.value === 'streaming') explainStatus.value = explainText.value ? 'done' : 'idle'
}

watch(importText, () => {
  if (importBusy.value || aiBusy.value) return
  if (!templatePreview.value && !aiPreview.value) return
  templatePreview.value = null
  aiPreview.value = null
  aiTried.value = false
  aiError.value = ''
  importMode.value = 'template'
  importStep.value = 1
})

watch(detailOpen, (open) => {
  if (!open) resetExplain()
})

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
  explainAbort?.abort()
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
        <button type="button" class="btn btn--primary btn--sm" @click="openImport">
          <Icon name="upload" :size="14" />
          导入题目
        </button>
        <button type="button" class="btn btn--ghost btn--sm" @click="goBanks">
          <Icon name="layers" :size="14" />
          题库管理
        </button>
        <button type="button" class="btn btn--ghost btn--sm" @click="goPapers">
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

        <section
          v-if="explainTargetId === selected.id || explainText || explainError"
          class="q-explain"
          aria-live="polite"
        >
          <div class="q-explain__head">
            <span class="q-explain__label">
              <Icon name="sparkle" :size="13" />
              AI 讲评
              <em v-if="explainEngine">{{ explainEngine === 'llm' ? '模型' : '模板' }}</em>
            </span>
            <span v-if="explainStatus === 'streaming'" class="q-explain__state">逐字生成中…</span>
            <button
              v-if="explainStatus === 'streaming'"
              type="button"
              class="q-explain__stop"
              @click="stopExplain"
            >
              停止
            </button>
          </div>
          <p v-if="explainError" class="q-explain__error">{{ explainError }}</p>
          <p v-else class="q-explain__text" :class="{ 'is-streaming': explainStatus === 'streaming' }">
            {{ explainText || '正在准备讲评…' }}
          </p>
        </section>
      </article>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="detailOpen = false">关闭</button>
        <button
          v-if="selected"
          type="button"
          class="btn btn--ghost btn--sm"
          :disabled="explainStatus === 'streaming'"
          @click="startExplain(selected)"
        >
          <Icon name="sparkle" :size="13" />
          {{
            explainStatus === 'streaming' && explainTargetId === selected.id
              ? '讲评中…'
              : explainTargetId === selected.id && explainStatus !== 'idle'
                ? '重新讲评'
                : 'AI 讲评'
          }}
        </button>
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
      size="lg"
      title="编辑题目"
      description="可改题干、题型、选项、标准答案、解析与难度；被已发布试卷引用的题只允许改解析。"
    >
      <form class="q-form" @submit.prevent="submitEdit">
        <label class="q-form__field">
          <span class="q-form__label">题干</span>
          <textarea v-model="editStem" class="q-form__textarea" rows="4" />
        </label>
        <div class="q-form__grid">
          <AppSelect v-model="editType" :options="editTypeOptions" label="题型" />
          <AppSelect v-model="editDifficulty" :options="editDifficultyOptions" label="难度" />
        </div>

        <div v-if="editType === 'single' || editType === 'multiple'" class="q-options-edit">
          <div class="q-options-edit__head">
            <span>选项</span>
            <span>勾选标准答案</span>
          </div>
          <div v-for="(option, index) in editOptions" :key="option.key" class="q-option-edit">
            <span class="q-option-edit__key mono">{{ option.key }}</span>
            <input
              v-model="option.text"
              class="q-option-edit__input"
              maxlength="300"
              :placeholder="`选项 ${option.key} 的内容`"
            />
            <label class="q-option-edit__check">
              <input
                :type="editType === 'single' ? 'radio' : 'checkbox'"
                :checked="editAnswerKeys.includes(option.key)"
                @change="toggleEditAnswer(option.key)"
              />
              答案
            </label>
            <button
              type="button"
              class="q-option-edit__remove"
              :aria-label="`删除选项 ${option.key}`"
              @click="removeEditOption(index)"
            >
              <Icon name="trash" :size="13" />
            </button>
          </div>
          <button
            type="button"
            class="q-option-add"
            :disabled="editOptions.length >= 8"
            @click="addEditOption"
          >
            <Icon name="plus" :size="13" />
            添加选项
          </button>
          <p class="q-form__hint">单选只能勾一个，多选可勾多个；删除选项会同步移除对应答案。</p>
        </div>

        <AppSelect
          v-else-if="editType === 'judge'"
          v-model="editJudgeValue"
          :options="judgeOptions"
          label="标准答案"
        />

        <label v-else class="q-form__field">
          <span class="q-form__label">标准答案</span>
          <textarea
            v-model="editBlankAnswer"
            class="q-form__textarea"
            rows="3"
            placeholder="每行一个答案；多个空按顺序填写"
          />
          <span class="q-form__hint">填空题每行一个答案，提交时会去除空行。</span>
        </label>

        <div class="q-form__grid">
          <AppSelect v-model="editBankId" :options="editBankOptions" label="题库归属" />
          <AppInput v-model="editTag" label="知识点" placeholder="例如：TCP 三次握手" :maxlength="60" />
        </div>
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

    <AppModal
      v-model="importOpen"
      size="lg"
      title="导入题目"
      description="三步：模板解析 → AI 对比 → 选择题库入库。预览不写库，确认后才会落库为草稿。"
    >
      <div class="imp">
        <ol class="imp-steps" aria-label="导入步骤">
          <li :class="{ 'is-active': importStep === 1, 'is-done': importStep > 1 }">
            <span>1</span>模板解析
          </li>
          <li :class="{ 'is-active': importStep === 2, 'is-done': importStep > 2 }">
            <span>2</span>AI 对比
          </li>
          <li :class="{ 'is-active': importStep === 3 }">
            <span>3</span>确认入库
          </li>
        </ol>
        <p class="imp-step-hint">{{ importStepText }}</p>

        <section class="imp-source" aria-labelledby="imp-source-title">
          <div class="imp-source__head">
            <span id="imp-source-title">粘贴题目文本</span>
            <span class="imp-source__count mono">{{ importText.length }} 字</span>
          </div>
          <textarea
            v-model="importText"
            class="imp-source__text"
            :rows="templatePreview ? 4 : 8"
            placeholder="支持每行一题，或 CSV（表头：type,stem,options,answer,analysis,difficulty,knowledge_tag）。选择题请写 A. / B. 选项。"
          />
          <div class="imp-source__row">
            <input
              ref="importFileInput"
              type="file"
              accept=".pdf,.docx,.pptx,.xlsx,.xls,.csv,.json,.txt,.md,.markdown,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/vnd.openxmlformats-officedocument.presentationml.presentation,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/plain,text/markdown,text/csv"
              class="sr-only"
              @change="onImportFile"
            />
            <button type="button" class="btn btn--ghost btn--sm" @click="importFileInput?.click()">
              <Icon name="upload" :size="13" />
              选择 PDF / Word / PPT / Excel / 文本
            </button>
            <span v-if="importFilename" class="imp-source__name">{{ importFilename }}</span>
            <span v-else class="imp-source__none">未选文件时会使用上方粘贴文本</span>
          </div>
          <p class="imp-source__note">
            PDF / Word / PPT / Excel 直接走 AI 智能识别；.txt / .md 文本会先转成 CSV 交给模板解析，AI 对比读取原文。
          </p>
        </section>

        <p v-if="importError" class="imp-error" role="alert">{{ importError }}</p>

        <div class="imp-actions">
          <button
            type="button"
            class="btn btn--ink btn--sm"
            :disabled="importBusy || aiBusy"
            @click="runImportPreview"
          >
            {{ importBusy ? '解析中…' : importFile ? '开始 AI 识别' : templatePreview ? '重新做模板解析' : '1. 模板解析预览' }}
          </button>
          <button
            type="button"
            class="btn btn--ghost btn--sm"
            :disabled="(!templatePreview && !importFile) || aiBusy || importBusy"
            @click="runAiPreview"
          >
            {{ aiBusy ? 'AI 识别中…' : '2. AI 智能识别对比' }}
          </button>
        </div>

        <div v-if="templatePreview || aiPreview || aiError" class="imp-compare">
          <article class="imp-card" :class="{ 'is-active': importMode === 'template' }">
            <header class="imp-card__head">
              <b>模板解析</b>
              <span class="mono">{{ templatePreview?.valid_count ?? 0 }} 题可用</span>
            </header>
            <p v-if="templatePreview" class="imp-card__text">
              解析到 {{ templatePreview.total }} 题，{{ templatePreview.error_count }} 题有警告
            </p>
            <p v-else class="imp-card__text is-muted">还没有模板结果</p>
            <button
              v-if="templatePreview && templatePreview.valid_count > 0"
              type="button"
              class="imp-card__pick"
              :aria-pressed="importMode === 'template'"
              @click="chooseImportMode('template')"
            >
              {{ importMode === 'template' ? '已选用模板结果' : '使用模板结果' }}
            </button>
          </article>

          <article class="imp-card" :class="{ 'is-active': importMode === 'ai' }">
            <header class="imp-card__head">
              <b>AI 识别</b>
              <span class="mono">{{ aiPreview?.valid_count ?? 0 }} 题可用</span>
            </header>
            <p v-if="aiPreview" class="imp-card__text">
              识别到 {{ aiPreview.valid_count }} 题，{{ aiPreview.error_count }} 题有警告
              <template v-if="aiPreview.model"> · {{ aiPreview.model }}</template>
            </p>
            <p v-else-if="aiError" class="imp-card__text is-error">{{ aiError }}</p>
            <p v-else class="imp-card__text is-muted">等待 AI 对比</p>
            <button
              v-if="aiPreview && aiPreview.valid_count > 0"
              type="button"
              class="imp-card__pick"
              :aria-pressed="importMode === 'ai'"
              @click="chooseImportMode('ai')"
            >
              {{ importMode === 'ai' ? '已选用 AI 结果' : '使用 AI 结果' }}
            </button>
          </article>
        </div>

        <section v-if="importSource" class="imp-preview" aria-live="polite">
          <div class="imp-preview__head">
            <b>预览 {{ importSource.valid_count }} 题</b>
            <span v-if="importSource.suggested_bank_name" class="imp-preview__hint">
              建议题库：{{ importSource.suggested_bank_name }}
            </span>
          </div>
          <ul v-if="importSource.errors?.length" class="imp-errors">
            <li v-for="(item, index) in importSource.errors.slice(0, 8)" :key="index">
              第 {{ item.row ?? '?' }} 行{{ item.column ? ` · ${item.column}` : '' }}：{{ item.message }}
            </li>
          </ul>
          <p v-if="importSource.warnings?.length" class="imp-warnings">
            {{ importSource.warnings.join('；') }}
          </p>
          <ol class="imp-rows">
            <li v-for="(row, index) in importSource.preview ?? []" :key="index" class="imp-row">
              <span class="imp-row__index mono">{{ index + 1 }}</span>
              <span class="imp-row__main">
                <span class="imp-row__stem">{{ row.stem || '（缺少题干）' }}</span>
                <span class="imp-row__meta">
                  {{ questionTypeLabel(row.type) }}
                  · 答案：{{ formatAnswer(row.answer, row.type) }}
                  <template v-if="row.options?.length"> · {{ row.options.length }} 个选项</template>
                  <template v-if="row.knowledge_tag"> · {{ row.knowledge_tag }}</template>
                </span>
              </span>
            </li>
          </ol>
          <p v-if="!importSource.preview?.length" class="imp-empty">没有可展示的题目行。</p>
        </section>

        <section class="imp-target">
          <AppSelect v-model="importBankId" :options="importBankOptions" label="目标题库" />
          <p class="imp-target__hint">
            选择「自动创建」时，后端会创建或复用「导入题库」；也可以先到题库管理建好分类。
          </p>
        </section>
      </div>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="commitBusy" @click="importOpen = false">
          取消
        </button>
        <button
          type="button"
          class="btn btn--primary btn--sm"
          :disabled="commitBusy || !importSource || importSource.error_count > 0 || !aiTried"
          @click="commitImport"
        >
          {{ commitBusy ? '入库中…' : '3. 确认入库' }}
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

.q-form__hint {
  margin: 0;
  font-size: var(--text-2xs);
  line-height: 1.6;
  color: var(--color-ink-3);
}

/* ---------- 编辑选项 ---------- */
.q-options-edit {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  border-radius: 14px;
  background: rgba(19, 26, 21, 0.028);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.q-options-edit__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: var(--text-2xs);
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.q-option-edit {
  display: flex;
  align-items: center;
  gap: 8px;
}

.q-option-edit__key {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border-radius: 8px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: var(--text-xs);
  font-weight: 700;
}

.q-option-edit__input {
  flex: 1;
  min-width: 0;
  height: 40px;
  padding: 0 10px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.8);
  font-size: var(--text-sm);
}

.q-option-edit__input:focus {
  outline: 0;
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.16);
}

.q-option-edit__check {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: none;
  font-size: var(--text-2xs);
  font-weight: 600;
  color: var(--color-ink-2);
  white-space: nowrap;
  cursor: pointer;
}

.q-option-edit__check input {
  accent-color: var(--color-lime-deep);
}

.q-option-edit__remove {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: none;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-ink-3);
}

.q-option-edit__remove:hover {
  background: #fdf0ee;
  color: var(--color-danger);
}

.q-option-add {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  gap: 5px;
  height: 32px;
  padding: 0 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-lime-deep);
  font-size: var(--text-xs);
  font-weight: 650;
}

.q-option-add:hover:not(:disabled) {
  background: var(--color-lime-wash);
}

.q-option-add:disabled {
  opacity: 0.4;
}

/* ---------- AI 讲评 ---------- */
.q-explain {
  margin-top: 16px;
  padding: 14px 16px;
  border-radius: 14px;
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
}

.q-explain__head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.q-explain__label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: var(--text-xs);
  font-weight: 650;
  letter-spacing: 0.06em;
  color: var(--color-lime-deep);
  text-transform: uppercase;
}

.q-explain__label em {
  padding: 1px 6px;
  border-radius: 999px;
  background: rgba(92, 133, 0, 0.1);
  font-size: var(--text-2xs);
  font-style: normal;
  letter-spacing: 0;
  text-transform: none;
}

.q-explain__state {
  margin-left: auto;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.q-explain__stop {
  border: 0;
  background: transparent;
  padding: 0;
  color: var(--color-danger);
  font-size: var(--text-2xs);
  font-weight: 600;
}

.q-explain__text {
  margin: 9px 0 0;
  font-size: var(--text-base);
  line-height: 1.8;
  color: var(--color-ink-2);
  white-space: pre-wrap;
}

.q-explain__text.is-streaming::after {
  content: '▍';
  margin-left: 2px;
  color: var(--color-lime-deep);
  animation: q-blink 1s step-end infinite;
}

.q-explain__error {
  margin: 9px 0 0;
  font-size: var(--text-xs);
  color: var(--color-danger);
}

@keyframes q-blink {
  50% {
    opacity: 0;
  }
}

/* ---------- 导入 ---------- */
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.imp {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.imp-steps {
  display: flex;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.imp-steps li {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.035);
  font-size: var(--text-2xs);
  font-weight: 600;
  color: var(--color-ink-3);
}

.imp-steps li span {
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  flex: none;
  border-radius: 50%;
  background: rgba(19, 26, 21, 0.08);
  color: var(--color-ink-2);
  font-size: 10px;
}

.imp-steps li.is-active {
  background: var(--color-lime-wash);
  color: var(--color-ink);
}

.imp-steps li.is-active span,
.imp-steps li.is-done span {
  background: var(--color-lime);
  color: #1b2708;
}

.imp-step-hint {
  margin: 0;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.imp-source {
  padding: 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.58);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.imp-source__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--color-ink-2);
}

.imp-source__count {
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.imp-source__text {
  width: 100%;
  margin-top: 8px;
  padding: 10px 12px;
  border: 1px solid var(--color-line);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.8);
  font-size: var(--text-sm);
  line-height: 1.7;
  resize: vertical;
}

.imp-source__text:focus {
  outline: 0;
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.16);
}

.imp-source__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}

.imp-source__name {
  font-family: var(--font-mono);
  font-size: var(--text-2xs);
  color: var(--color-ink-2);
}

.imp-source__none {
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.imp-source__note {
  margin: 8px 0 0;
  font-size: var(--text-2xs);
  line-height: 1.6;
  color: var(--color-ink-3);
}

.imp-error {
  margin: 0;
  padding: 9px 12px;
  border-radius: 10px;
  background: #fdf0ee;
  color: var(--color-danger);
  font-size: var(--text-xs);
  line-height: 1.6;
}

.imp-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.imp-compare {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.imp-card {
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.58);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.imp-card.is-active {
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
}

.imp-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: var(--text-xs);
  color: var(--color-ink-2);
}

.imp-card__text {
  margin: 8px 0 0;
  font-size: var(--text-2xs);
  line-height: 1.6;
  color: var(--color-ink-2);
}

.imp-card__text.is-muted {
  color: var(--color-ink-3);
}

.imp-card__text.is-error {
  color: var(--color-danger);
}

.imp-card__pick {
  margin-top: 10px;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--color-lime-deep);
  font-size: var(--text-2xs);
  font-weight: 650;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.imp-preview {
  padding: 12px 14px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.58);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.imp-preview__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: var(--text-xs);
  color: var(--color-ink-2);
}

.imp-preview__hint {
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.imp-errors {
  margin: 8px 0 0;
  padding-left: 1.2em;
  color: var(--color-danger);
  font-size: var(--text-2xs);
  line-height: 1.7;
}

.imp-warnings {
  margin: 8px 0 0;
  color: var(--color-warn);
  font-size: var(--text-2xs);
  line-height: 1.7;
}

.imp-rows {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 260px;
  margin: 10px 0 0;
  padding: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  list-style: none;
}

.imp-row {
  display: flex;
  gap: 10px;
  padding: 8px 0;
  border-top: 1px solid var(--color-line-soft);
}

.imp-row:first-child {
  border-top: 0;
}

.imp-row__index {
  width: 20px;
  flex: none;
  padding-top: 1px;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.imp-row__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
}

.imp-row__stem {
  font-size: var(--text-sm);
  line-height: 1.55;
  color: var(--color-ink);
}

.imp-row__meta {
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.imp-empty {
  margin: 10px 0 0;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.imp-target {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.imp-target__hint {
  margin: 0;
  font-size: var(--text-2xs);
  line-height: 1.6;
  color: var(--color-ink-3);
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

  .imp-compare {
    grid-template-columns: 1fr;
  }

  .imp-steps li {
    padding: 7px 8px;
    font-size: 10px;
  }

  .q-option-edit {
    flex-wrap: wrap;
  }

  .q-option-edit__input {
    flex: 1 1 calc(100% - 36px);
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
