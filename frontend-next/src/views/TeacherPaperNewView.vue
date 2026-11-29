<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppInput from '@/components/ui/AppInput.vue'
import { classesApi, papersApi, questionsApi } from '@/api'
import type {
  BankQuestion,
  ClassDetail,
  Difficulty,
  PaperCreatePayload,
  PaperKind,
  QuestionBank,
} from '@/api/types'
import { toast } from '@/composables/useToast'
import { uiStore } from '@/stores/ui'
import {
  difficultyLabel,
  questionTypeLabel,
} from '@/lib/format'

const route = useRoute()
const router = useRouter()
const classId = computed(() => Number(route.params.classId))

const loading = ref(true)
const errorText = ref('')
const detail = ref<ClassDetail | null>(null)
const banks = ref<QuestionBank[]>([])
const questions = ref<BankQuestion[]>([])
const questionsTotal = ref(0)
const questionsTruncated = ref(false)
const questionsLoading = ref(false)
const questionsError = ref('')

const title = ref('')
const kind = ref<PaperKind>('homework')
const mode = ref<'fixed' | 'random'>('fixed')
const fixedMode = ref<'banks' | 'questions'>('banks')
const selectedBanks = ref<number[]>([])
const selectedQuestions = ref<number[]>([])
const randomBanks = ref<number[]>([])
const randomCount = ref(5)
const randomTag = ref('')
const randomDifficulty = ref<Difficulty | ''>('')
const duration = ref(20)
const dueAt = ref('')
const shuffle = ref(false)
const blankMode = ref<'smart' | 'strict'>('smart')

const questionBankFilter = ref<number | 0>(0)
const questionKeyword = ref('')

const submitting = ref(false)
const submitError = ref('')

const className = computed(() => detail.value?.class_name ?? '班级')

const bankMap = computed(() => new Map(banks.value.map((bank) => [bank.id, bank])))

const selectedBankCount = computed(() =>
  banks.value
    .filter((bank) => selectedBanks.value.includes(bank.id))
    .reduce((sum, bank) => sum + bank.question_count, 0),
)

const filteredQuestions = computed(() => {
  const keyword = questionKeyword.value.trim().toLowerCase()
  return questions.value.filter((question) => {
    if (questionBankFilter.value && question.bank_id !== questionBankFilter.value) return false
    if (!keyword) return true
    return (
      question.stem.toLowerCase().includes(keyword) ||
      (question.knowledge_tag ?? '').toLowerCase().includes(keyword)
    )
  })
})

const randomQuestionPool = computed(() => {
  if (!randomBanks.value.length) return questionsTotal.value
  return banks.value
    .filter((bank) => randomBanks.value.includes(bank.id))
    .reduce((sum, bank) => sum + bank.question_count, 0)
})

const plannedCount = computed(() => {
  if (mode.value === 'random') return randomCount.value
  if (fixedMode.value === 'banks') return selectedBankCount.value
  return selectedQuestions.value.length
})

const minDue = computed(() => {
  const date = new Date(Date.now() + 30 * 60000)
  return localValue(date)
})

function localValue(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不属于当前账号'
  if (code === 40305) return '班级已归档，暂停创建试卷'
  if (code === 40004) return '截止时间太近了，请至少留出 10 分钟'
  if (code === 40908) return '这个范围里的题目不够，请减少抽题数量或更换范围'
  if (code === 40001) return '题目已失效或已被删除，请重新选择'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const [classResult, bankResult] = await Promise.all([
      classesApi.detail(classId.value),
      questionsApi.banks(classId.value),
    ])
    detail.value = classResult
    uiStore.setTeacherClass(classId.value)
    banks.value = bankResult ?? []
    fixedMode.value = banks.value.length ? 'banks' : 'questions'
    await loadQuestions()
  } catch (cause) {
    errorText.value = messageOf(cause, '组卷数据加载失败')
  } finally {
    loading.value = false
  }
}

async function loadQuestions(): Promise<void> {
  questionsLoading.value = true
  questionsError.value = ''
  try {
    const pageSize = 50
    const first = await questionsApi.list(classId.value, { page: 1, page_size: pageSize })
    const rows = [...(first.list ?? [])]
    const total = first.total ?? rows.length
    let page = 1
    while (rows.length < total && page < 4) {
      page += 1
      const next = await questionsApi.list(classId.value, { page, page_size: pageSize })
      const batch = next.list ?? []
      if (!batch.length) break
      rows.push(...batch)
    }
    questions.value = rows
    questionsTotal.value = total
    questionsTruncated.value = rows.length < total
  } catch (cause) {
    questions.value = []
    questionsTotal.value = 0
    questionsTruncated.value = false
    questionsError.value = messageOf(cause, '题目加载失败')
  } finally {
    questionsLoading.value = false
  }
}

function toggleBank(list: number[], id: number): number[] {
  return list.includes(id) ? list.filter((item) => item !== id) : [...list, id]
}

function toggleSelectedBank(id: number): void {
  selectedBanks.value = toggleBank(selectedBanks.value, id)
}

function toggleRandomBank(id: number): void {
  randomBanks.value = toggleBank(randomBanks.value, id)
}

function toggleQuestion(id: number): void {
  selectedQuestions.value = toggleBank(selectedQuestions.value, id)
}

function selectAllVisible(): void {
  const ids = filteredQuestions.value.map((question) => question.id)
  selectedQuestions.value = Array.from(new Set([...selectedQuestions.value, ...ids]))
}

function clearQuestions(): void {
  selectedQuestions.value = []
}

function switchMode(next: 'fixed' | 'random'): void {
  if (mode.value === next) return
  mode.value = next
  submitError.value = ''
}

function switchFixedMode(next: 'banks' | 'questions'): void {
  if (fixedMode.value === next) return
  fixedMode.value = next
  submitError.value = ''
}

function validate(): string {
  if (!title.value.trim()) return '请先填写试卷标题'
  if (mode.value === 'fixed') {
    if (fixedMode.value === 'banks') {
      if (!selectedBanks.value.length) return '至少选择一个题库'
      if (!selectedBankCount.value) return '选中的题库还没有题目，请换一个题库'
    }
    if (fixedMode.value === 'questions' && !selectedQuestions.value.length) return '至少选择一道题'
  } else {
    if (randomCount.value < 1) return '抽题数量至少为 1'
    if (!randomQuestionPool.value) return '这个范围里还没有题目可选'
    if (randomCount.value > randomQuestionPool.value) {
      return `可抽题目只有 ${randomQuestionPool.value} 道，请减少数量`
    }
  }
  if (dueAt.value) {
    const due = new Date(dueAt.value).getTime()
    if (Number.isNaN(due)) return '截止时间格式不正确'
    if (due < Date.now() + 5 * 60000) return '截止时间至少要在 5 分钟之后'
  }
  return ''
}

async function submit(): Promise<void> {
  if (submitting.value) return
  const problem = validate()
  if (problem) {
    submitError.value = problem
    return
  }
  submitting.value = true
  submitError.value = ''
  try {
    const payload: PaperCreatePayload = {
      title: title.value.trim(),
      mode: mode.value,
      kind: kind.value,
      duration_minutes: Math.max(0, Number(duration.value) || 0),
      shuffle: shuffle.value,
      blank_mode: blankMode.value,
      due_at: dueAt.value || undefined,
      ...(mode.value === 'fixed'
        ? fixedMode.value === 'banks'
          ? { bank_ids: selectedBanks.value }
          : { question_ids: selectedQuestions.value }
        : {
            count: randomCount.value,
            ...(randomBanks.value.length ? { bank_ids: randomBanks.value } : {}),
            ...(randomTag.value.trim() ? { knowledge_tag: randomTag.value.trim() } : {}),
            ...(randomDifficulty.value ? { difficulty: randomDifficulty.value } : {}),
          }),
    }
    const created = await papersApi.create(classId.value, payload)
    toast.success('试卷已创建，当前为草稿')
    await router.push(`/teacher/papers/${created.id}`)
  } catch (cause) {
    submitError.value = messageOf(cause, '创建失败，请检查填写内容')
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page page-narrow compose">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/teacher/classes">我的班级</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink :to="`/teacher/classes/${classId}`">{{ className }}</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink :to="`/teacher/classes/${classId}/papers`">试卷</RouterLink>
      <span class="crumb__sep">/</span>
      <span>组卷</span>
    </nav>

    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">COMPOSE · 组卷</p>
        <h1 class="page-title">组一份新卷。</h1>
        <p class="page-sub">
          先定标题与截止时间，再选题目来源。创建后是草稿，确认题面后再发布给学生。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink :to="`/teacher/classes/${classId}/papers`" class="btn btn--ghost btn--sm">
          取消
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="compose-loading" aria-label="组卷数据加载中">
      <span class="sk-line" style="width: 36%; height: 18px" />
      <span class="compose-sk-block" />
      <span class="compose-sk-block" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">组卷页没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="questionsError" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">题目没有加载出来</p>
      <p class="state-card__sub">{{ questionsError }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="loadQuestions">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="!questions.length" class="state-card">
      <span class="state-card__icon"><Icon name="book" :size="19" /></span>
      <p class="state-card__title">这个班级还没有题目</p>
      <p class="state-card__sub">
        组卷需要先有题目。当前班级题库为空，导入题目后再回来组卷。
      </p>
      <RouterLink :to="`/teacher/classes/${classId}/papers`" class="btn btn--ghost btn--sm">
        回到试卷列表
      </RouterLink>
    </div>

    <div v-else class="compose-grid">
      <main class="compose-main">
        <!-- 基本信息 -->
        <section class="compose-card reveal" style="--i: 1" aria-labelledby="basic-title">
          <div class="compose-card__head">
            <span class="compose-step mono">01</span>
            <div>
              <h2 id="basic-title" class="compose-card__title">基本信息</h2>
              <p class="compose-card__sub">学生看到的标题、类型与时间安排。</p>
            </div>
          </div>

          <div class="field-stack">
            <AppInput
              v-model="title"
              label="试卷标题"
              placeholder="例如：TCP 三次握手随堂练习"
              :maxlength="100"
              required
            />

            <div class="field-row">
              <div class="field-group">
                <span class="field-group__label">类型</span>
                <div class="kind-pills">
                  <button
                    v-for="item in [
                      { key: 'practice', label: '练习' },
                      { key: 'homework', label: '作业' },
                      { key: 'exam', label: '测验' },
                    ]"
                    :key="item.key"
                    type="button"
                    class="kind-pill"
                    :class="{ 'is-on': kind === item.key }"
                    @click="kind = item.key as PaperKind"
                  >
                    {{ item.label }}
                  </button>
                </div>
              </div>

              <div class="field-group">
                <span class="field-group__label">限时</span>
                <div class="inline-input">
                  <input v-model.number="duration" type="number" min="0" max="600" class="num-input" />
                  <span>分钟 · 0 表示不限时</span>
                </div>
              </div>
            </div>

            <div class="field-group">
              <label class="field-group__label" for="due-at">截止时间</label>
              <input
                id="due-at"
                v-model="dueAt"
                type="datetime-local"
                class="date-input"
                :min="minDue"
              />
              <p class="field-group__hint">留空表示不设截止。截止前学生可以随时继续作答。</p>
            </div>
          </div>
        </section>

        <!-- 题目来源 -->
        <section class="compose-card reveal" style="--i: 2" aria-labelledby="source-title">
          <div class="compose-card__head">
            <span class="compose-step mono">02</span>
            <div>
              <h2 id="source-title" class="compose-card__title">题目来源</h2>
              <p class="compose-card__sub">固定选题适合作业；随机抽题适合反复练习。</p>
            </div>
          </div>

          <div class="mode-switch" role="tablist" aria-label="组卷方式">
            <button
              type="button"
              class="mode-btn"
              :class="{ 'is-on': mode === 'fixed' }"
              role="tab"
              :aria-selected="mode === 'fixed'"
              @click="switchMode('fixed')"
            >
              <span class="mode-btn__title">固定组卷</span>
              <span class="mode-btn__sub">指定题库或逐题挑选</span>
            </button>
            <button
              type="button"
              class="mode-btn"
              :class="{ 'is-on': mode === 'random' }"
              role="tab"
              :aria-selected="mode === 'random'"
              @click="switchMode('random')"
            >
              <span class="mode-btn__title">随机抽题</span>
              <span class="mode-btn__sub">按题库范围随机生成</span>
            </button>
          </div>

          <!-- 固定：整库 / 选题 -->
          <template v-if="mode === 'fixed'">
            <div class="sub-switch">
              <button
                type="button"
                class="sub-btn"
                :class="{ 'is-on': fixedMode === 'banks' }"
                @click="switchFixedMode('banks')"
              >
                按题库
              </button>
              <button
                type="button"
                class="sub-btn"
                :class="{ 'is-on': fixedMode === 'questions' }"
                @click="switchFixedMode('questions')"
              >
                逐题挑选
                <span v-if="selectedQuestions.length" class="sub-btn__count mono">{{ selectedQuestions.length }}</span>
              </button>
            </div>

            <div v-if="fixedMode === 'banks'" class="bank-list">
              <button
                v-for="bank in banks"
                :key="bank.id"
                type="button"
                class="bank-option"
                :class="{ 'is-on': selectedBanks.includes(bank.id) }"
                @click="toggleSelectedBank(bank.id)"
              >
                <span class="bank-option__check">
                  <Icon v-if="selectedBanks.includes(bank.id)" name="check" :size="11" :stroke="3" />
                </span>
                <span class="bank-option__main">
                  <span class="bank-option__name">{{ bank.name }}</span>
                  <span class="bank-option__desc">{{ bank.description || '暂无描述' }}</span>
                </span>
                <span class="bank-option__count mono">{{ bank.question_count }} 题</span>
              </button>
            </div>

            <div v-else class="question-picker">
              <div class="picker-toolbar">
                <div class="picker-banks">
                  <button
                    type="button"
                    class="picker-bank"
                    :class="{ 'is-on': questionBankFilter === 0 }"
                    @click="questionBankFilter = 0"
                  >
                    全部
                  </button>
                  <button
                    v-for="bank in banks"
                    :key="bank.id"
                    type="button"
                    class="picker-bank"
                    :class="{ 'is-on': questionBankFilter === bank.id }"
                    @click="questionBankFilter = bank.id"
                  >
                    {{ bank.name }}
                  </button>
                </div>
                <input
                  v-model="questionKeyword"
                  type="search"
                  class="picker-search"
                  placeholder="搜索题干或知识点"
                />
              </div>

              <div class="picker-actions">
                <button type="button" class="text-link" @click="selectAllVisible">
                  选中当前 {{ filteredQuestions.length }} 题
                </button>
                <button type="button" class="text-link is-muted" @click="clearQuestions">清空</button>
              </div>
              <p v-if="questionsTruncated" class="picker-truncated">
                题目较多，仅显示前 {{ questions.length }} 题；可按题库筛选或搜索缩小范围。
              </p>

              <div v-if="questionsLoading" class="picker-loading">
                <span v-for="index in 4" :key="index" class="sk-line" style="height: 28px" />
              </div>
              <div v-else-if="questionsError" class="picker-error">{{ questionsError }}</div>
              <ol v-else-if="filteredQuestions.length" class="picker-list">
                <li v-for="question in filteredQuestions" :key="question.id">
                  <button
                    type="button"
                    class="question-option"
                    :class="{ 'is-on': selectedQuestions.includes(question.id) }"
                    @click="toggleQuestion(question.id)"
                  >
                    <span class="question-option__check">
                      <Icon v-if="selectedQuestions.includes(question.id)" name="check" :size="10" :stroke="3" />
                    </span>
                    <span class="question-option__main">
                      <span class="question-option__stem">{{ question.stem }}</span>
                      <span class="question-option__meta">
                        {{ questionTypeLabel(question.type) }}
                        <template v-if="question.knowledge_tag"> · {{ question.knowledge_tag }}</template>
                        <template v-if="question.difficulty"> · {{ difficultyLabel(question.difficulty) }}</template>
                      </span>
                    </span>
                  </button>
                </li>
              </ol>
              <p v-else class="picker-empty">没有符合筛选的题目。</p>
            </div>
          </template>

          <!-- 随机 -->
          <template v-else>
            <div class="random-grid">
              <div class="field-group">
                <span class="field-group__label">抽题数量</span>
                <div class="inline-input">
                  <input
                    v-model.number="randomCount"
                    type="number"
                    min="1"
                    :max="Math.max(1, randomQuestionPool)"
                    class="num-input"
                  />
                  <span>题 · 当前范围共 {{ randomQuestionPool }} 题</span>
                </div>
              </div>

              <div class="field-group">
                <span class="field-group__label">难度（可选）</span>
                <div class="kind-pills">
                  <button
                    v-for="item in [
                      { key: '', label: '不限' },
                      { key: 'easy', label: '简单' },
                      { key: 'medium', label: '中等' },
                      { key: 'hard', label: '困难' },
                    ]"
                    :key="item.key"
                    type="button"
                    class="kind-pill"
                    :class="{ 'is-on': randomDifficulty === item.key }"
                    @click="randomDifficulty = item.key as Difficulty | ''"
                  >
                    {{ item.label }}
                  </button>
                </div>
              </div>
            </div>

            <div class="field-group">
              <span class="field-group__label">知识点（可选）</span>
              <input
                v-model="randomTag"
                type="text"
                class="text-input"
                maxlength="40"
                placeholder="例如：TCP 三次握手；留空表示不限制"
              />
            </div>

            <div class="field-group">
              <span class="field-group__label">抽题范围</span>
              <p class="field-group__hint">不选题库时从全班题目中抽取。</p>
              <div class="bank-list bank-list--compact">
                <button
                  v-for="bank in banks"
                  :key="bank.id"
                  type="button"
                  class="bank-option"
                  :class="{ 'is-on': randomBanks.includes(bank.id) }"
                  @click="toggleRandomBank(bank.id)"
                >
                  <span class="bank-option__check">
                    <Icon v-if="randomBanks.includes(bank.id)" name="check" :size="11" :stroke="3" />
                  </span>
                  <span class="bank-option__main">
                    <span class="bank-option__name">{{ bank.name }}</span>
                    <span class="bank-option__desc">{{ bank.description || '暂无描述' }}</span>
                  </span>
                  <span class="bank-option__count mono">{{ bank.question_count }} 题</span>
                </button>
              </div>
            </div>
          </template>
        </section>

        <!-- 作答设置 -->
        <section class="compose-card reveal" style="--i: 3" aria-labelledby="settings-title">
          <div class="compose-card__head">
            <span class="compose-step mono">03</span>
            <div>
              <h2 id="settings-title" class="compose-card__title">作答设置</h2>
              <p class="compose-card__sub">题序与填空判分方式。</p>
            </div>
          </div>

          <div class="settings-row">
            <div>
              <p class="settings-row__title">打乱题序</p>
              <p class="settings-row__sub">每位学生看到的题目顺序不同。</p>
            </div>
            <button
              type="button"
              class="toggle"
              :class="{ 'is-on': shuffle }"
              role="switch"
              :aria-checked="shuffle"
              @click="shuffle = !shuffle"
            >
              <span class="toggle__thumb" />
            </button>
          </div>

          <div class="settings-row settings-row--stack">
            <div>
              <p class="settings-row__title">填空判分</p>
              <p class="settings-row__sub">智能模式容忍同义表达；严格模式逐字比对。</p>
            </div>
            <div class="kind-pills">
              <button
                type="button"
                class="kind-pill"
                :class="{ 'is-on': blankMode === 'smart' }"
                @click="blankMode = 'smart'"
              >
                智能
              </button>
              <button
                type="button"
                class="kind-pill"
                :class="{ 'is-on': blankMode === 'strict' }"
                @click="blankMode = 'strict'"
              >
                严格
              </button>
            </div>
          </div>
        </section>
      </main>

      <aside class="compose-side reveal" style="--i: 3">
        <div class="summary panel-glass">
          <p class="eyebrow">SUMMARY · 这份卷</p>
          <h2 class="summary__title">{{ title.trim() || '未命名试卷' }}</h2>
          <p class="summary__kind">{{ kind === 'exam' ? '测验' : kind === 'homework' ? '作业' : '练习' }}</p>

          <dl class="summary__list">
            <div>
              <dt>组卷方式</dt>
              <dd>{{ mode === 'random' ? '随机抽题' : fixedMode === 'banks' ? '固定 · 按题库' : '固定 · 逐题挑选' }}</dd>
            </div>
            <div>
              <dt>题目数量</dt>
              <dd class="mono">{{ plannedCount }} 题</dd>
            </div>
            <div>
              <dt>限时</dt>
              <dd>{{ duration ? `${duration} 分钟` : '不限时' }}</dd>
            </div>
            <div>
              <dt>截止</dt>
              <dd>{{ dueAt ? dueAt.replace('T', ' ') : '不设截止' }}</dd>
            </div>
            <div>
              <dt>题序</dt>
              <dd>{{ shuffle ? '打乱' : '固定' }}</dd>
            </div>
            <div>
              <dt>填空判分</dt>
              <dd>{{ blankMode === 'smart' ? '智能' : '严格' }}</dd>
            </div>
          </dl>

          <p class="summary__hint">创建后为草稿，可在试卷详情里预览题目并发布。</p>

          <p v-if="submitError" class="summary__error" role="alert">{{ submitError }}</p>

          <button
            type="button"
            class="btn btn--ink summary__submit"
            :disabled="submitting"
            :aria-busy="submitting || undefined"
            @click="submit"
          >
            {{ submitting ? '创建中…' : '创建草稿' }}
            <Icon v-if="!submitting" name="arrowRight" :size="14" />
          </button>
        </div>

        <div class="summary-note">
          <p class="summary-note__title">固定组卷与随机组卷</p>
          <p class="summary-note__text">
            固定组卷把指定题目原样放进试卷；随机组卷在范围内抽题，适合分层练习。两者都会保存为真实试卷。
          </p>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.compose {
  padding-bottom: 96px;
}

.compose-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 292px;
  align-items: start;
  gap: 24px;
}

.compose-main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 16px;
}

.compose-card {
  border-radius: 24px;
  padding: 24px 26px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.compose-card__head {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  margin-bottom: 20px;
}

.compose-step {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: none;
  border-radius: 10px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: 10.5px;
  font-weight: 700;
}

.compose-card__title {
  margin: 0;
  font-size: 16px;
  font-weight: 650;
  letter-spacing: -0.02em;
}

.compose-card__sub {
  margin: 3px 0 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

/* ---------- 表单 ---------- */
.field-stack {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.field-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.field-group {
  min-width: 0;
}

.field-group__label {
  display: block;
  margin-bottom: 8px;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.field-group__hint {
  margin: 6px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.kind-pills {
  display: inline-flex;
  gap: 3px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
}

.kind-pill {
  height: 30px;
  padding: 0 13px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition: background var(--dur), color var(--dur);
}

.kind-pill:hover {
  color: var(--color-ink);
}

.kind-pill.is-on {
  background: var(--color-paper-2);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(13, 23, 18, 0.08);
}

.inline-input {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.num-input {
  width: 76px;
  height: 36px;
  padding: 0 10px;
  border: 0;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.04);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 13px;
  font-weight: 600;
  outline: none;
}

.num-input:focus {
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.date-input,
.text-input {
  width: 100%;
  height: 42px;
  padding: 0 12px;
  border: 0;
  border-radius: 11px;
  background: rgba(19, 26, 21, 0.035);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 13px;
  outline: none;
  transition: box-shadow var(--dur);
}

.date-input:focus,
.text-input:focus {
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.date-input {
  max-width: 280px;
}

/* ---------- 模式 ---------- */
.mode-switch {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-bottom: 16px;
}

.mode-btn {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 13px 15px;
  border: 0;
  border-radius: 14px;
  background: rgba(19, 26, 21, 0.03);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  text-align: left;
  transition:
    background var(--dur),
    box-shadow var(--dur);
}

.mode-btn:hover {
  background: rgba(19, 26, 21, 0.05);
}

.mode-btn.is-on {
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.mode-btn__title {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.mode-btn__sub {
  font-size: 10px;
  color: var(--color-ink-3);
}

.sub-switch {
  display: inline-flex;
  gap: 4px;
  margin-bottom: 14px;
  padding: 3px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.035);
}

.sub-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 11px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-ink-3);
}

.sub-btn.is-on {
  background: var(--color-paper-2);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(13, 23, 18, 0.08);
}

.sub-btn__count {
  font-size: 9.5px;
  color: var(--color-lime-deep);
}

/* ---------- 题库 ---------- */
.bank-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.bank-list--compact {
  margin-top: 8px;
}

.bank-option {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 12px 14px;
  border: 0;
  border-radius: 13px;
  background: rgba(19, 26, 21, 0.025);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  text-align: left;
  transition:
    background var(--dur),
    box-shadow var(--dur);
}

.bank-option:hover {
  background: rgba(19, 26, 21, 0.045);
}

.bank-option.is-on {
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.bank-option__check,
.question-option__check {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  flex: none;
  border-radius: 5px;
  box-shadow: inset 0 0 0 1.5px var(--color-line);
  color: #16200a;
  transition: background var(--dur), box-shadow var(--dur);
}

.bank-option.is-on .bank-option__check,
.question-option.is-on .question-option__check {
  background: var(--color-lime);
  box-shadow: none;
}

.bank-option__main {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 2px;
}

.bank-option__name {
  font-size: 12px;
  font-weight: 600;
}

.bank-option__desc {
  overflow: hidden;
  font-size: 10px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bank-option__count {
  flex: none;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

/* ---------- 选题 ---------- */
.picker-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.picker-banks {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
  min-width: 0;
}

.picker-bank {
  height: 26px;
  padding: 0 9px;
  border: 0;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.04);
  font-size: 10px;
  font-weight: 550;
  color: var(--color-ink-3);
}

.picker-bank.is-on {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.picker-search {
  flex: 1;
  min-width: 150px;
  height: 32px;
  padding: 0 11px;
  border: 0;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.035);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 11px;
  outline: none;
}

.picker-search:focus {
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.picker-actions {
  display: flex;
  gap: 16px;
  margin: 10px 0 8px;
}

.text-link.is-muted {
  font-weight: 500;
  color: var(--color-ink-3);
}

.picker-truncated {
  margin: 0 0 8px;
  font-size: 10px;
  color: var(--color-ink-3);
}

.picker-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
  max-height: 360px;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  list-style: none;
}

.question-option {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  width: 100%;
  padding: 10px 12px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  text-align: left;
  transition: background var(--dur);
}

.question-option:hover {
  background: rgba(19, 26, 21, 0.035);
}

.question-option.is-on {
  background: var(--color-lime-wash);
}

.question-option__check {
  margin-top: 2px;
}

.question-option__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.question-option__stem {
  display: -webkit-box;
  overflow: hidden;
  font-size: 11.5px;
  line-height: 1.5;
  color: var(--color-ink);
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.question-option__meta {
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.picker-loading {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.picker-error,
.picker-empty {
  margin: 10px 0 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

/* ---------- 随机 ---------- */
.random-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 18px;
}

/* ---------- 设置 ---------- */
.settings-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  padding: 13px 0;
  border-top: 1px solid var(--color-line-soft);
}

.settings-row:first-of-type {
  border-top: 0;
  padding-top: 0;
}

.settings-row__title {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
}

.settings-row__sub {
  margin: 3px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.settings-row--stack {
  align-items: flex-start;
}

.toggle {
  position: relative;
  width: 42px;
  height: 24px;
  flex: none;
  border: 0;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.12);
  transition: background var(--dur);
}

.toggle.is-on {
  background: var(--color-lime-deep);
}

.toggle__thumb {
  position: absolute;
  top: 3px;
  left: 3px;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(13, 23, 18, 0.2);
  transition: transform var(--dur) var(--ease-out);
}

.toggle.is-on .toggle__thumb {
  transform: translateX(18px);
}

/* ---------- 侧栏 ---------- */
.compose-side {
  position: sticky;
  top: 96px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.summary {
  border-radius: 24px;
  padding: 22px;
}

.summary__title {
  margin: 12px 0 0;
  font-size: 17px;
  font-weight: 650;
  line-height: 1.35;
  letter-spacing: -0.02em;
}

.summary__kind {
  margin: 4px 0 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

.summary__list {
  display: flex;
  flex-direction: column;
  gap: 0;
  margin: 16px 0 0;
  padding: 0;
}

.summary__list > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 0;
  border-top: 1px solid var(--color-line-soft);
}

.summary__list dt {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.summary__list dd {
  margin: 0;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-ink);
  text-align: right;
}

.summary__hint {
  margin: 14px 0 0;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.035);
  font-size: 10px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.summary__error {
  margin: 12px 0 0;
  padding: 9px 11px;
  border-radius: 10px;
  background: #fdf1ef;
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--color-danger);
}

.summary__submit {
  width: 100%;
  margin-top: 16px;
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.summary-note {
  border-radius: 16px;
  padding: 14px 16px;
  background: rgba(19, 26, 21, 0.03);
}

.summary-note__title {
  margin: 0;
  font-size: 10.5px;
  font-weight: 650;
  color: var(--color-ink-2);
}

.summary-note__text {
  margin: 5px 0 0;
  font-size: 10px;
  line-height: 1.65;
  color: var(--color-ink-3);
}

/* ---------- 骨架 ---------- */
.compose-loading {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.compose-sk-block {
  height: 180px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 1000px) {
  .compose-grid {
    grid-template-columns: 1fr;
  }

  .compose-side {
    position: static;
  }
}

@media (max-width: 640px) {
  .compose-card {
    padding: 20px 18px;
  }

  .field-row,
  .random-grid {
    grid-template-columns: 1fr;
    gap: 16px;
  }

  .mode-switch {
    grid-template-columns: 1fr;
  }

  .settings-row {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
  }

  .date-input {
    max-width: none;
  }
}
</style>
