<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AssistantDock from '@/components/AssistantDock.vue'
import { attemptsApi } from '@/api'
import type { AnswerResultRow, AttemptResult } from '@/api/types'
import {
  answerKeys,
  difficultyLabel,
  formatAnswer,
  formatDateTime,
  optionState,
  paperKindLabel,
  questionTypeLabel,
  rateOf,
} from '@/lib/format'

const route = useRoute()
const attemptId = computed(() => Number(route.params.attemptId))

const loading = ref(true)
const errorText = ref('')
const result = ref<AttemptResult | null>(null)

const attempt = computed(() => result.value?.attempt ?? null)
const paper = computed(() => result.value?.paper ?? null)
const answers = computed<AnswerResultRow[]>(() => result.value?.answers ?? [])

const rate = computed(() => {
  const row = attempt.value
  return row ? rateOf(row.total_score, row.full_score) : 0
})

const correctCount = computed(() => answers.value.filter((row) => row.is_correct === true).length)
const wrongCount = computed(() => answers.value.filter((row) => row.is_correct === false).length)
const reviewCount = computed(() => answers.value.filter((row) => row.needs_review).length)

const ringLength = 2 * Math.PI * 52
const ringDash = computed(() => `${(Math.min(100, Math.max(0, rate.value)) / 100) * ringLength} ${ringLength}`)
const ringTone = computed(() => (rate.value >= 80 ? 'is-high' : rate.value >= 60 ? 'is-mid' : 'is-low'))

const elapsed = computed(() => {
  const row = attempt.value
  if (!row?.started_at || !row?.submitted_at) return null
  const start = new Date(row.started_at.replace(' ', 'T')).getTime()
  const end = new Date(row.submitted_at.replace(' ', 'T')).getTime()
  if (Number.isNaN(start) || Number.isNaN(end)) return null
  return Math.max(1, Math.round((end - start) / 60000))
})

const classId = computed(() => attempt.value?.class_id ?? null)
const homeworkPath = computed(() =>
  classId.value ? `/student/courses/${classId.value}/homework` : '/student/courses',
)

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这份作答不属于当前激活班，请先切换班级'
  if (code === 40401 || code === 40400) return '没有找到这次作答'
  if (code === 40917 || code === 40918) return '这份作答还没有提交，暂时没有结果'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    result.value = await attemptsApi.result(attemptId.value)
  } catch (cause) {
    errorText.value = messageOf(cause, '结果没有加载出来')
  } finally {
    loading.value = false
  }
}

/* ---------- 小芽：整卷复盘 + 单题引导 ---------- */
const assistantOpen = ref(false)
const assistantPrefill = ref('')
const askLoading = ref<number | null>(null)
const askText = ref<Record<number, string>>({})
const askError = ref<Record<number, string>>({})

const paperTitle = computed(() => paper.value?.title || '这份作业')

function openAssistant(prefill?: string): void {
  assistantPrefill.value = prefill ?? `帮我复盘《${paperTitle.value}》，先说我最该补的是哪一块`
  assistantOpen.value = true
}

function closeAssistant(): void {
  assistantOpen.value = false
}

/**
 * 单题「讲讲这道题」：调用 /attempts/{id}/ask，苏格拉底式引导。
 * 后端明确不返回标准答案，因此这里只展示引导文本，不在前端臆测答案。
 */
async function askAbout(row: AnswerResultRow): Promise<void> {
  if (askLoading.value !== null) return
  askLoading.value = row.question_id
  askError.value = { ...askError.value, [row.question_id]: '' }
  try {
    const res = await attemptsApi.ask(attemptId.value, {
      question_id: row.question_id,
      message: row.is_correct
        ? '这道题我答对了，帮我总结一下考点'
        : '这道题我为什么错？一步步引导我，不要直接给答案',
    })
    askText.value = { ...askText.value, [row.question_id]: res.answer }
  } catch (cause) {
    askError.value = {
      ...askError.value,
      [row.question_id]: messageOf(cause, '小芽暂时没空，稍后再试一次'),
    }
  } finally {
    askLoading.value = null
  }
}

function optionClass(row: AnswerResultRow, key: string): Record<string, boolean> {
  const state = optionState(row.standard_answer, row.raw_answer, key)
  return {
    'is-correct': state.correct,
    'is-picked': state.picked,
    'is-wrong': state.wrong,
  }
}

function rowTone(row: AnswerResultRow): string {
  if (row.needs_review) return 'is-review'
  if (row.is_correct === true) return 'is-correct'
  if (row.is_correct === false) return 'is-wrong'
  return 'is-plain'
}

function rowVerdict(row: AnswerResultRow): string {
  if (row.needs_review) return '待复核'
  if (row.is_correct === true) return '答对'
  if (row.is_correct === false) return '答错'
  return '已判分'
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page page-narrow result-page">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink :to="homeworkPath">作业</RouterLink>
      <span class="crumb__sep">/</span>
      <span>作答结果</span>
    </nav>

    <div v-if="loading" class="result-loading" aria-label="结果加载中">
      <span class="sk-line" style="width: 32%; height: 24px" />
      <span class="sk-line" style="width: 56%" />
      <div class="result-loading__grid">
        <span class="result-loading__panel" />
        <span class="result-loading__panel" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">结果没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <div class="result-state__actions">
        <button type="button" class="btn btn--ink btn--sm" @click="load">
          <Icon name="refresh" :size="14" />重新加载
        </button>
        <RouterLink :to="homeworkPath" class="btn btn--ghost btn--sm">回到作业</RouterLink>
      </div>
    </div>

    <template v-else-if="result && attempt">
      <header class="page-head reveal">
        <div class="page-head__main">
          <p class="eyebrow">RESULT · 作答结果</p>
          <h1 class="page-title">这份交完了，复盘一下。</h1>
          <p class="page-sub">
            {{ paper?.title || '本次作答' }}
            <template v-if="attempt.submitted_at"> · 提交于 {{ formatDateTime(attempt.submitted_at) }}</template>
            <template v-if="elapsed"> · 用时约 {{ elapsed }} 分钟</template>
          </p>
        </div>
        <div class="page-actions">
          <RouterLink :to="homeworkPath" class="btn btn--ghost btn--sm">
            <Icon name="arrowLeft" :size="13" />
            回到作业
          </RouterLink>
        </div>
      </header>

      <div class="result-grid">
        <aside class="score-card panel-glass reveal" style="--i: 1">
          <div class="score-ring" :class="ringTone">
            <svg viewBox="0 0 120 120" role="img" :aria-label="`得分率 ${rate}%`">
              <circle class="score-ring__track" cx="60" cy="60" r="52" />
              <circle
                v-if="rate > 0"
                class="score-ring__fill"
                cx="60"
                cy="60"
                r="52"
                :stroke-dasharray="ringDash"
              />
            </svg>
            <div class="score-ring__center">
              <span class="score-ring__value mono">{{ rate }}<em>%</em></span>
              <span class="score-ring__label">得分率</span>
            </div>
          </div>

          <p class="score-card__points mono">
            {{ attempt.total_score }} <em>/ {{ attempt.full_score }} 分</em>
          </p>

          <div class="score-card__stats">
            <div class="score-stat">
              <span class="score-stat__value mono">{{ correctCount }}</span>
              <span class="score-stat__label">答对</span>
            </div>
            <div class="score-stat">
              <span class="score-stat__value mono">{{ wrongCount }}</span>
              <span class="score-stat__label">答错</span>
            </div>
            <div class="score-stat">
              <span class="score-stat__value mono">{{ reviewCount }}</span>
              <span class="score-stat__label">待复核</span>
            </div>
          </div>

          <div class="score-card__chips">
            <span v-if="attempt.late" class="tone tone--warn">超时提交</span>
            <span v-if="attempt.needs_review" class="tone tone--warn">含待复核题</span>
            <span class="tone tone--lime">{{ paperKindLabel(paper?.kind) }}</span>
          </div>

          <div class="score-card__actions">
            <RouterLink :to="homeworkPath" class="btn btn--ink btn--sm">
              查看其他作业
              <Icon name="arrowRight" :size="13" />
            </RouterLink>
            <RouterLink v-if="classId" :to="`/student/courses/${classId}`" class="text-link">
              回到课程
              <Icon name="arrowUpRight" :size="12" />
            </RouterLink>
          </div>
        </aside>

        <main class="review reveal" style="--i: 2" aria-label="逐题回顾">
          <div class="review__head">
            <p class="eyebrow">REVIEW · 逐题回顾</p>
            <p class="review__hint">绿色为正确答案，红色为你选错的选项。</p>
          </div>

          <ol class="answers">
            <li
              v-for="row in answers"
              :key="row.answer_record_id || row.id"
              class="ans"
              :class="rowTone(row)"
            >
              <div class="ans__head">
                <span class="ans__seq mono">{{ String(row.seq).padStart(2, '0') }}</span>
                <span class="ans__type">{{ questionTypeLabel(row.type) }}</span>
                <span class="ans__tag" :class="rowTone(row)">{{ rowVerdict(row) }}</span>
                <span class="ans__score mono">{{ row.score }}<em>/{{ row.full_score }}</em></span>
              </div>

              <p class="ans__stem">{{ row.stem }}</p>

              <div v-if="row.options?.length" class="ans__options">
                <div
                  v-for="option in row.options"
                  :key="option.key"
                  class="ans-option"
                  :class="optionClass(row, option.key)"
                >
                  <span class="ans-option__key mono">{{ option.key }}</span>
                  <span class="ans-option__text">{{ option.text }}</span>
                  <span class="ans-option__marks">
                    <span v-if="answerKeys(row.standard_answer).includes(option.key)" class="ans-option__mark is-correct">
                      <Icon name="check" :size="11" :stroke="3" />
                    </span>
                    <span v-if="answerKeys(row.raw_answer).includes(option.key)" class="ans-option__mark is-picked">
                      你
                    </span>
                  </span>
                </div>
              </div>

              <div v-else class="ans__blank">
                <div class="ans__compare">
                  <div>
                    <span class="ans__compare-label">你的答案</span>
                    <p class="ans__compare-value" :class="{ 'is-empty': !row.raw_answer }">
                      {{ formatAnswer(row.raw_answer, row.type) }}
                    </p>
                  </div>
                  <div>
                    <span class="ans__compare-label">标准答案</span>
                    <p class="ans__compare-value">{{ formatAnswer(row.standard_answer, row.type) }}</p>
                  </div>
                </div>
              </div>

              <p v-if="row.options?.length" class="ans__picked">
                你的答案
                <b :class="{ 'is-empty': !row.raw_answer }">{{ formatAnswer(row.raw_answer, row.type) }}</b>
                <span class="ans__picked-sep">·</span>
                标准答案
                <b>{{ formatAnswer(row.standard_answer, row.type) }}</b>
              </p>

              <div v-if="row.analysis" class="ans__analysis">
                <p class="ans__analysis-label">解析</p>
                <p class="ans__analysis-text">{{ row.analysis }}</p>
              </div>
              <p v-else class="ans__analysis-empty">这道题暂无解析。</p>

              <div class="ans__foot">
                <span v-if="row.knowledge_tag" class="chip">{{ row.knowledge_tag }}</span>
                <span v-if="difficultyLabel(row.difficulty)" class="chip">
                  难度 {{ difficultyLabel(row.difficulty) }}
                </span>
                <span v-if="row.needs_review" class="tone tone--warn ans__review">
                  <Icon name="clock" :size="11" />
                  老师复核后分数可能调整
                </span>
                <button
                  type="button"
                  class="ans__ask"
                  :disabled="askLoading === row.question_id"
                  @click="askAbout(row)"
                >
                  <Icon name="message" :size="12" />
                  {{ askLoading === row.question_id ? '小芽思考中…' : '讲讲这道题' }}
                </button>
              </div>

              <div v-if="askText[row.question_id] || askError[row.question_id]" class="ans__ai">
                <p class="ans__ai-label">
                  <Icon name="message" :size="12" />
                  小芽引导
                </p>
                <p v-if="askError[row.question_id]" class="ans__ai-error">{{ askError[row.question_id] }}</p>
                <p v-else class="ans__ai-text">{{ askText[row.question_id] }}</p>
              </div>
            </li>
          </ol>

          <p v-if="!answers.length" class="state-card">
            <span class="state-card__title">这份作答还没有逐题结果</span>
          </p>
        </main>
      </div>

      <p class="result-page__note reveal" style="--i: 3">
        <span class="dot" />
        分数与解析来自 /attempts/{id}/result 的真实判分；若含待复核题，老师改分后这里会更新。
      </p>
    </template>

    <button
      v-if="!assistantOpen"
      class="result-ask-fab"
      type="button"
      aria-label="打开小芽 AI 助手"
      title="问小芽"
      @click="openAssistant()"
    >
      <Icon name="message" :size="21" />
      <span class="result-ask-fab__dot" aria-hidden="true" />
    </button>

    <!-- 助手留在本页打开：任务与上下文取当前试卷，避免跳回首页丢失复盘对象 -->
    <Teleport to="body">
      <Transition name="sheet">
        <div v-if="assistantOpen" class="result-sheet-layer">
          <div class="result-sheet-backdrop" @click="closeAssistant" />
          <div class="result-sheet" role="dialog" aria-modal="true" aria-label="小芽 AI 助手">
            <AssistantDock
              :prefill="assistantPrefill"
              :task="paperTitle"
              :opening="`《${paperTitle}》已经交完了，我陪你把这份卷子过一遍：哪几道题最该重做、错在哪、下一步补什么。`"
              :context="`复盘 · 《${paperTitle}》`"
              @close="closeAssistant"
            />
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<style scoped>
.result-page {
  padding-bottom: 96px;
}

/* ---------- 布局 ---------- */
.result-grid {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  align-items: start;
  gap: 34px;
}

/* ---------- 分数卡 ---------- */
.score-card {
  position: sticky;
  top: 96px;
  display: flex;
  flex-direction: column;
  align-items: center;
  border-radius: 26px;
  padding: 28px 24px 24px;
}

.score-ring {
  position: relative;
  width: 168px;
  height: 168px;
}

.score-ring svg {
  width: 100%;
  height: 100%;
  transform: rotate(-90deg);
}

.score-ring__track {
  fill: none;
  stroke: rgba(19, 26, 21, 0.07);
  stroke-width: 8;
}

.score-ring__fill {
  fill: none;
  stroke: var(--color-lime-deep);
  stroke-width: 8;
  stroke-linecap: round;
  transition: stroke-dasharray 900ms var(--ease-out);
}

.score-ring.is-low .score-ring__fill {
  stroke: #b4682c;
}

.score-ring__center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
}

.score-ring__value {
  font-size: 38px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.04em;
}

.score-ring__value em {
  font-size: 13px;
  font-style: normal;
  color: var(--color-ink-3);
}

.score-ring__label {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.score-card__points {
  margin: 14px 0 0;
  font-size: 16px;
  font-weight: 600;
}

.score-card__points em {
  font-size: 11px;
  font-style: normal;
  font-weight: 500;
  color: var(--color-ink-3);
}

.score-card__stats {
  display: flex;
  gap: 26px;
  margin-top: 20px;
  padding-top: 18px;
  border-top: 1px solid var(--color-line-soft);
  width: 100%;
  justify-content: center;
}

.score-stat {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.score-stat__value {
  font-size: 19px;
  font-weight: 600;
  line-height: 1;
}

.score-stat__label {
  font-size: 10px;
  color: var(--color-ink-3);
}

.score-card__chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 16px;
}

.score-card__actions {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  width: 100%;
  margin-top: 20px;
}

/* ---------- 逐题 ---------- */
.review__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}

.review__hint {
  margin: 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.answers {
  display: flex;
  flex-direction: column;
  gap: 14px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.ans {
  border-radius: 22px;
  padding: 20px 22px 18px;
  background: rgba(255, 255, 255, 0.68);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.ans.is-correct {
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px rgba(61, 139, 99, 0.28);
}

.ans.is-wrong {
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px rgba(180, 104, 44, 0.3);
}

.ans.is-review {
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px rgba(138, 82, 0, 0.32);
}

.ans__head {
  display: flex;
  align-items: center;
  gap: 9px;
}

.ans__seq {
  font-size: 12px;
  font-weight: 650;
  color: var(--color-ink-3);
}

.ans__type {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: 10px;
  font-weight: 650;
  color: var(--color-ink-2);
}

.ans__tag {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 650;
}

.ans__tag.is-correct {
  background: var(--color-success-wash);
  color: var(--color-success);
}

.ans__tag.is-wrong {
  background: #fdf1ef;
  color: #a33b2c;
}

.ans__tag.is-review {
  background: var(--color-warn-wash);
  color: var(--color-warn);
}

.ans__tag.is-plain {
  background: rgba(19, 26, 21, 0.045);
  color: var(--color-ink-3);
}

.ans__score {
  margin-left: auto;
  font-size: 14px;
  font-weight: 600;
}

.ans__score em {
  font-size: 10px;
  font-style: normal;
  font-weight: 500;
  color: var(--color-ink-3);
}

.ans__stem {
  margin: 12px 0 0;
  font-size: 14.5px;
  font-weight: 600;
  line-height: 1.65;
  white-space: pre-wrap;
}

.ans__options {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 14px;
}

.ans-option {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 36px;
  padding: 7px 10px;
  border-radius: 10px;
  font-size: 12.5px;
  color: var(--color-ink-2);
  background: rgba(19, 26, 21, 0.022);
}

.ans-option.is-correct {
  background: var(--color-success-wash);
  color: #1c5f33;
}

.ans-option.is-wrong {
  background: #fdf1ef;
  color: #8f3327;
}

.ans-option__key {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  flex: none;
  border-radius: 50%;
  background: rgba(19, 26, 21, 0.05);
  font-size: 10.5px;
  font-weight: 650;
}

.ans-option.is-correct .ans-option__key {
  background: #3d8b63;
  color: #f3fbf6;
}

.ans-option.is-wrong .ans-option__key {
  background: #b4682c;
  color: #fff8f2;
}

.ans-option__text {
  flex: 1;
  min-width: 0;
}

.ans-option__marks {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.ans-option__mark {
  display: grid;
  place-items: center;
  height: 18px;
  min-width: 18px;
  padding: 0 4px;
  border-radius: 5px;
  font-size: 9px;
  font-weight: 650;
}

.ans-option__mark.is-correct {
  background: #3d8b63;
  color: #f3fbf6;
}

.ans-option__mark.is-picked {
  background: rgba(19, 26, 21, 0.1);
  color: var(--color-ink-2);
}

.ans-option.is-correct .ans-option__mark.is-picked {
  background: rgba(61, 139, 99, 0.16);
  color: #1c5f33;
}

.ans-option.is-wrong .ans-option__mark.is-picked {
  background: rgba(180, 104, 44, 0.15);
  color: #8f3327;
}

.ans__blank {
  margin-top: 14px;
}

.ans__compare {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 14px;
}

.ans__compare--row {
  padding-top: 12px;
  border-top: 1px dashed var(--color-line-soft);
}

.ans__compare-label {
  display: block;
  margin-bottom: 4px;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.ans__compare-value {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.6;
  font-weight: 550;
  color: var(--color-ink);
  white-space: pre-wrap;
}

.ans__compare-value.is-empty {
  color: var(--color-ink-3);
  font-weight: 500;
}

.ans__picked {
  margin: 10px 0 0;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.ans__picked b {
  margin-left: 4px;
  font-weight: 650;
  color: var(--color-ink);
}

.ans__picked b.is-empty {
  color: var(--color-ink-3);
  font-weight: 550;
}

.ans__picked-sep {
  margin: 0 8px;
  color: var(--color-line);
}

.ans__analysis {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(154, 230, 0, 0.06);
}

.ans__analysis-label {
  margin: 0 0 4px;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-lime-deep);
}

.ans__analysis-text {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
  color: var(--color-ink-2);
  white-space: pre-wrap;
}

.ans__analysis-empty {
  margin: 12px 0 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

.ans__foot {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 12px;
}

.ans__review {
  margin-left: auto;
}

/* ---------- 骨架 / 说明 ---------- */
.result-loading {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.result-loading__grid {
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 34px;
  margin-top: 10px;
}

.result-loading__panel {
  height: 320px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.result-state__actions {
  display: flex;
  gap: 10px;
  margin-top: 8px;
}

.result-page__note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin: 28px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.result-page__note .dot {
  margin-top: 7px;
  color: var(--color-lime-deep);
}

@media (max-width: 960px) {
  .result-grid,
  .result-loading__grid {
    grid-template-columns: 1fr;
  }

  .score-card {
    position: static;
  }
}

@media (max-width: 640px) {
  .score-card {
    flex-direction: row;
    flex-wrap: wrap;
    justify-content: center;
    gap: 16px;
    padding: 22px 18px;
  }

  .score-ring {
    width: 128px;
    height: 128px;
  }

  .score-ring__value {
    font-size: 30px;
  }

  .score-card__points {
    margin: 0;
  }

  .score-card__stats {
    width: auto;
    margin-top: 0;
    padding-top: 0;
    border-top: 0;
  }

  .score-card__chips,
  .score-card__actions {
    width: 100%;
    margin-top: 4px;
  }

  .score-card__actions {
    flex-direction: row;
    justify-content: center;
  }

  .ans {
    padding: 18px 16px;
  }

  .ans__compare {
    grid-template-columns: 1fr;
    gap: 8px;
  }

  .ans__review {
    margin-left: 0;
    width: 100%;
  }
}
/* ---------- 小芽：单题引导与右侧抽屉 ---------- */
.ans__ask {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: #fff;
  color: var(--color-ink-soft);
  font-size: 11.5px;
  cursor: pointer;
  transition: border-color 160ms ease, color 160ms ease;
}

.ans__ask:hover:not(:disabled) {
  border-color: var(--color-lime-line);
  color: var(--color-ink);
}

.ans__ask:disabled {
  opacity: 0.6;
  cursor: default;
}

.ans__ai {
  margin-top: 10px;
  padding: 10px 12px;
  border-left: 3px solid var(--color-lime-line);
  border-radius: 0 10px 10px 0;
  background: #f7faf5;
}

.ans__ai-label {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 0 0 6px;
  font-size: 11.5px;
  letter-spacing: 0.04em;
  color: #7b8b80;
}

.ans__ai-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--color-ink);
  white-space: pre-wrap;
}

.ans__ai-error {
  margin: 0;
  font-size: 12.5px;
  color: #c0553e;
}

/* 常驻悬浮球：与全局学生入口同形，不再额外放页头按钮 */
.result-ask-fab {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 46;
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  border: 0;
  border-radius: 50%;
  background: var(--color-ink);
  color: var(--color-paper-2);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.08),
    0 14px 32px -14px rgba(16, 19, 15, 0.62);
  cursor: pointer;
  transition:
    transform 180ms var(--ease-soft),
    background 180ms var(--ease-soft);
}

.result-ask-fab:hover {
  transform: translateY(-2px);
  background: #1f2b20;
}

.result-ask-fab__dot {
  position: absolute;
  top: 13px;
  right: 13px;
  width: 7px;
  height: 7px;
  border: 1.5px solid var(--color-ink);
  border-radius: 50%;
  background: var(--color-lime);
}

/* 悬浮窗只承载助手本体，不再套一层方框/底色 */
.result-sheet-layer {
  position: fixed;
  inset: 0;
  z-index: 80;
}

.result-sheet-backdrop {
  position: absolute;
  inset: 0;
  background: transparent;
}

.result-sheet {
  position: absolute;
  top: 16px;
  right: 16px;
  bottom: 16px;
  width: min(430px, calc(100vw - 32px));
  animation: result-drawer-in 240ms var(--ease-soft) both;
}

.result-sheet :deep(.dock) {
  height: 100%;
  box-shadow: 0 24px 60px -28px rgba(16, 26, 20, 0.38);
}

@keyframes result-drawer-in {
  from {
    transform: translateX(28px);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

@media (max-width: 900px) {
  .result-ask-fab {
    right: 16px;
    bottom: calc(82px + env(safe-area-inset-bottom));
    width: 52px;
    height: 52px;
  }
}

/* ≤1100px 时助手本体被组件自己抹平了圆角、底色和内边距，这里统一补回来，
   否则面板就是一块贴着屏幕的方板、下面的题目还会透上来。 */
@media (max-width: 1100px) {
  .result-sheet :deep(.dock) {
    padding: 16px 16px 12px;
    border-radius: 26px;
    background: #fbfdfb;
    overflow: hidden;
    backdrop-filter: none;
    box-shadow: 0 24px 60px -28px rgba(16, 26, 20, 0.38);
  }
}

@media (max-width: 720px) {
  /* 手机上助手铺满大半屏，加一层遮罩把「浮层」和「页面」分开。 */
  .result-sheet-backdrop {
    background: rgba(16, 26, 20, 0.28);
    backdrop-filter: blur(2px);
  }

  .result-sheet {
    top: auto;
    left: 12px;
    right: 12px;
    bottom: 12px;
    width: auto;
    height: auto;
    max-height: 88dvh;
  }

  .result-sheet :deep(.dock) {
    height: 86dvh;
    min-height: 0;
  }

  .ans {
    background: rgba(255, 255, 255, 0.94);
  }
}

</style>
