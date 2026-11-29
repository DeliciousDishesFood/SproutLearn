<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { attemptsApi, classesApi } from '@/api'
import type {
  AnswerResultRow,
  AttemptResult,
  ClassDetail,
  ClassStudentRow,
  ReviewRow,
} from '@/api/types'
import { toast } from '@/composables/useToast'
import { uiStore } from '@/stores/ui'
import {
  attemptStatusLabel,
  formatAnswer,
  formatDateTime,
  isAnswered,
  paperKindLabel,
  questionTypeLabel,
  rateOf,
} from '@/lib/format'

const route = useRoute()
const attemptId = computed(() => Number(route.params.attemptId))

const loading = ref(true)
const errorText = ref('')
const result = ref<AttemptResult | null>(null)
const detail = ref<ClassDetail | null>(null)
const student = ref<ClassStudentRow | null>(null)

const reviewOpen = ref(false)
const reviewTarget = ref<AnswerResultRow | null>(null)
const newScore = ref(0)
const comment = ref('')
const reviewError = ref('')
const saving = ref(false)

const attempt = computed(() => result.value?.attempt ?? null)
const paper = computed(() => result.value?.paper ?? null)
const answers = computed<AnswerResultRow[]>(() => result.value?.answers ?? [])
const reviews = computed<ReviewRow[]>(() => result.value?.reviews ?? [])
const canReview = computed(
  () => attempt.value?.status === 'submitted' || attempt.value?.status === 'graded',
)

const className = computed(() => detail.value?.class_name ?? '班级')
const classId = computed(() => attempt.value?.class_id ?? detail.value?.id ?? null)
const paperId = computed(() => paper.value?.id ?? attempt.value?.paper_id ?? null)
const studentName = computed(() => student.value?.name ?? `学生 #${attempt.value?.student_id ?? ''}`)
const studentNo = computed(() => student.value?.student_no ?? '')

const rate = computed(() => {
  if (!attempt.value) return 0
  return rateOf(attempt.value.total_score, attempt.value.full_score)
})

const correctCount = computed(() => answers.value.filter((row) => row.is_correct === true).length)
const wrongCount = computed(() => answers.value.filter((row) => row.is_correct === false).length)
const reviewCount = computed(() => answers.value.filter((row) => row.needs_review).length)
const reviewedCount = computed(() => new Set(reviews.value.map((row) => row.answer_record_id)).size)

const elapsed = computed(() => {
  const row = attempt.value
  if (!row?.started_at || !row?.submitted_at) return null
  const start = new Date(row.started_at.replace(' ', 'T')).getTime()
  const end = new Date(row.submitted_at.replace(' ', 'T')).getTime()
  if (Number.isNaN(start) || Number.isNaN(end)) return null
  return Math.max(1, Math.round((end - start) / 60000))
})

const reviewMap = computed(() => {
  const map = new Map<number, ReviewRow>()
  for (const row of reviews.value) map.set(row.answer_record_id, row)
  return map
})

const reviewListPath = computed(() => (paperId.value ? `/teacher/papers/${paperId.value}/attempts` : '/teacher/classes'))

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这份作答不属于当前账号'
  if (code === 40305) return '班级已归档，暂停复核'
  if (code === 40301) return '当前账号没有教师权限'
  if (code === 40401 || code === 40400) return '没有找到这次作答'
  if (code === 40910) return '这次作答还没有提交，不能复核'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const data = await attemptsApi.result(attemptId.value)
    result.value = data
    if (data.attempt.class_id) uiStore.setTeacherClass(data.attempt.class_id)
    const [classResult, rosterResult] = await Promise.allSettled([
      classesApi.detail(data.attempt.class_id),
      classesApi.students(data.attempt.class_id, { page: 1, page_size: 50 }),
    ])
    detail.value = classResult.status === 'fulfilled' ? classResult.value : null
    const roster = rosterResult.status === 'fulfilled' ? rosterResult.value.list ?? [] : []
    student.value = roster.find((item) => item.id === data.attempt.student_id) ?? null
  } catch (cause) {
    result.value = null
    errorText.value = messageOf(cause, '这份作答没有加载出来')
  } finally {
    loading.value = false
  }
}

function scoreText(value?: number | null): string {
  if (value === null || value === undefined) return '—'
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

function answerKeys(value: unknown): string[] {
  if (Array.isArray(value)) return value.map((item) => String(item)).filter(Boolean)
  if (value === null || value === undefined || value === '') return []
  return [String(value)]
}

function optionClass(row: AnswerResultRow, key: string): Record<string, boolean> {
  const standard = answerKeys(row.standard_answer)
  const picked = answerKeys(row.raw_answer)
  return {
    'is-correct': standard.includes(key),
    'is-picked': picked.includes(key),
    'is-wrong': picked.includes(key) && !standard.includes(key),
  }
}

function sameAnswer(row: AnswerResultRow): boolean {
  const standard = [...answerKeys(row.standard_answer)].sort()
  const picked = [...answerKeys(row.raw_answer)].sort()
  return standard.length === picked.length && standard.every((item, index) => item === picked[index])
}

function isPartial(row: AnswerResultRow): boolean {
  return !row.needs_review && isAnswered(row.raw_answer) && row.score > 0 && row.score < row.full_score
}

function rowTone(row: AnswerResultRow): string {
  if (row.needs_review) return 'is-review'
  if (!isAnswered(row.raw_answer)) return 'is-empty'
  if (isPartial(row)) return 'is-partial'
  if (row.is_correct === true) return 'is-correct'
  if (row.is_correct === false) return 'is-wrong'
  return 'is-plain'
}

function verdict(row: AnswerResultRow): string {
  if (row.needs_review) return '待复核'
  if (!isAnswered(row.raw_answer)) return '未作答'
  if (isPartial(row)) return '部分分'
  if (row.is_correct === true) return '答对'
  if (row.is_correct === false) return '答错'
  return '已判分'
}

function rowReview(row: AnswerResultRow): ReviewRow | undefined {
  return reviewMap.value.get(row.answer_record_id)
}

function openReview(row: AnswerResultRow): void {
  if (!canReview.value) return
  reviewTarget.value = row
  newScore.value = row.score
  comment.value = ''
  reviewError.value = ''
  reviewOpen.value = true
}

function setScore(value: number): void {
  newScore.value = value
}

async function saveReview(): Promise<void> {
  const target = reviewTarget.value
  if (!target || saving.value) return
  const value = Number(newScore.value)
  if (!Number.isFinite(value) || value < 0) {
    reviewError.value = '请输入不小于 0 的分数'
    return
  }
  if (value > target.full_score) {
    reviewError.value = `本题满分 ${scoreText(target.full_score)} 分，不能超过`
    return
  }
  saving.value = true
  reviewError.value = ''
  try {
    const updated = await attemptsApi.review(attemptId.value, {
      answer_record_id: target.answer_record_id,
      new_score: value,
      comment: comment.value.trim() || null,
    })
    result.value = updated
    reviewOpen.value = false
    reviewTarget.value = null
    toast.success(`已改分，总分更新为 ${scoreText(updated.attempt.total_score)} 分`)
  } catch (cause) {
    reviewError.value = messageOf(cause, '改分失败，请稍后重试')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page page-narrow grading-page">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/teacher/classes">我的班级</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink v-if="classId" :to="`/teacher/classes/${classId}`">{{ className }}</RouterLink>
      <span v-else>班级</span>
      <span class="crumb__sep">/</span>
      <RouterLink v-if="paperId" :to="`/teacher/papers/${paperId}`">试卷详情</RouterLink>
      <span v-else>试卷</span>
      <span class="crumb__sep">/</span>
      <RouterLink v-if="paperId" :to="reviewListPath">作答</RouterLink>
      <span v-else>作答</span>
      <span class="crumb__sep">/</span>
      <span>复核</span>
    </nav>

    <div v-if="loading" class="grading-loading" aria-label="作答加载中">
      <span class="sk-line" style="width: 36%; height: 28px" />
      <span class="sk-line" style="width: 58%" />
      <span class="sk-line" style="width: 100%; height: 150px" />
      <span class="sk-line" style="width: 100%; height: 240px" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">这份作答没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <div class="state-card__actions">
        <button type="button" class="btn btn--ink btn--sm" @click="load">
          <Icon name="refresh" :size="14" />重新加载
        </button>
        <RouterLink :to="reviewListPath" class="btn btn--ghost btn--sm">返回作答列表</RouterLink>
      </div>
    </div>

    <template v-else-if="result && attempt">
      <header class="page-head reveal">
        <div class="page-head__main">
          <p class="eyebrow">GRADING · 批改复核</p>
          <h1 class="page-title">{{ studentName }}的作答。</h1>
          <p class="page-sub">
            《{{ paper?.title }}》·
            {{ paperKindLabel(paper?.kind) }} · {{ answers.length }} 题 ·
            {{ attempt.submitted_at ? `${formatDateTime(attempt.submitted_at)} 交卷` : '尚未交卷' }}
            <template v-if="studentNo"> · {{ studentNo }}</template>
          </p>
        </div>
        <div class="page-actions">
          <button type="button" class="btn btn--ghost btn--sm" @click="load">
            <Icon name="refresh" :size="14" />
            刷新
          </button>
          <RouterLink :to="reviewListPath" class="btn btn--ink btn--sm">
            <Icon name="arrowLeft" :size="14" />
            作答列表
          </RouterLink>
        </div>
      </header>

      <section class="score-hero reveal" style="--i: 1" aria-label="本次得分概览">
        <div class="score-hero__main">
          <p class="score-hero__label">本次得分</p>
          <div class="score-hero__number">
            <b class="mono">{{ scoreText(attempt.total_score) }}</b>
            <span class="mono">/ {{ scoreText(attempt.full_score) }}</span>
          </div>
          <div class="score-hero__chips">
            <span class="score-hero__rate mono">{{ rate }}%</span>
            <span class="score-hero__status" :class="`is-${attempt.status}`">
              {{ attemptStatusLabel(attempt.status) }}
            </span>
            <span v-if="attempt.late" class="score-hero__late">迟交</span>
          </div>
        </div>

        <div class="score-hero__stats">
          <div class="hero-stat">
            <span>答对</span>
            <b class="mono">{{ correctCount }}</b>
          </div>
          <div class="hero-stat">
            <span>失分</span>
            <b class="mono">{{ wrongCount }}</b>
          </div>
          <div class="hero-stat">
            <span>待复核</span>
            <b class="mono" :class="{ 'is-attention': reviewCount > 0 }">{{ reviewCount }}</b>
          </div>
          <div class="hero-stat">
            <span>已改分</span>
            <b class="mono">{{ reviewedCount }}</b>
          </div>
        </div>

        <div class="score-hero__meta">
          <span v-if="attempt.started_at">开始 {{ formatDateTime(attempt.started_at) }}</span>
          <span v-if="attempt.submitted_at">交卷 {{ formatDateTime(attempt.submitted_at) }}</span>
          <span v-if="elapsed">用时 {{ elapsed }} 分钟</span>
        </div>
      </section>

      <div v-if="!canReview" class="grading-notice reveal" style="--i: 2" role="status">
        <Icon name="info" :size="16" />
        <p>这次作答还没有提交，暂时不能复核。学生提交后即可改分。</p>
      </div>

      <section class="answers reveal" style="--i: 2" aria-labelledby="answers-title">
        <header class="answers__head">
          <div>
            <p class="eyebrow">RESPONSES · 逐题</p>
            <h2 id="answers-title" class="answers__title">共 {{ answers.length }} 道题</h2>
          </div>
          <p class="answers__hint">
            <template v-if="canReview">改分后总分自动重算</template>
            <template v-else>提交后才能改分</template>
          </p>
        </header>

        <article
          v-for="row in answers"
          :key="row.answer_record_id"
          class="answer-card"
          :class="rowTone(row)"
        >
          <header class="answer-card__head">
            <span class="answer-card__seq mono">Q{{ String(row.seq).padStart(2, '0') }}</span>
            <span class="answer-card__type">{{ questionTypeLabel(row.type) }}</span>
            <span class="answer-card__verdict">{{ verdict(row) }}</span>
            <span class="answer-card__score mono">
              {{ scoreText(row.score) }} <em>/ {{ scoreText(row.full_score) }} 分</em>
            </span>
            <button
              v-if="canReview"
              type="button"
              class="answer-card__review"
              :class="{ 'is-strong': row.needs_review }"
              @click="openReview(row)"
            >
              {{ row.needs_review ? '确认分数' : '改分' }}
            </button>
          </header>

          <p class="answer-card__stem">{{ row.stem }}</p>

          <ul v-if="row.options?.length" class="answer-options">
            <li
              v-for="option in row.options"
              :key="option.key"
              class="answer-option"
              :class="optionClass(row, option.key)"
            >
              <span class="answer-option__key mono">{{ option.key }}</span>
              <span class="answer-option__text">{{ option.text }}</span>
              <span
                v-if="optionClass(row, option.key)['is-wrong']"
                class="answer-option__mark is-wrong"
                aria-label="学生选错"
              >
                <Icon name="close" :size="11" :stroke="2.5" />
              </span>
              <span
                v-else-if="optionClass(row, option.key)['is-correct']"
                class="answer-option__mark is-right"
                aria-label="标准答案"
              >
                <Icon name="check" :size="11" :stroke="2.5" />
              </span>
            </li>
          </ul>

          <div class="answer-compare">
            <div class="answer-compare__col">
              <span class="answer-compare__label">学生答案</span>
              <b :class="{ 'is-empty': !isAnswered(row.raw_answer), 'is-wrong': row.is_correct === false && isAnswered(row.raw_answer) && !sameAnswer(row) }">
                {{ formatAnswer(row.raw_answer, row.type) }}
              </b>
            </div>
            <div class="answer-compare__col">
              <span class="answer-compare__label">标准答案</span>
              <b>{{ formatAnswer(row.standard_answer, row.type) }}</b>
            </div>
          </div>

          <div v-if="row.analysis" class="answer-analysis">
            <span class="answer-analysis__label">解析</span>
            <p class="answer-analysis__text">{{ row.analysis }}</p>
          </div>

          <div v-if="row.needs_review" class="review-flag">
            <Icon name="alert" :size="14" />
            <span>系统对这道题的判分不确定，请确认最终得分。</span>
          </div>

          <div v-if="rowReview(row)" class="review-note">
            <span class="review-note__label">已复核</span>
            <span class="review-note__scores mono">
              {{ scoreText(rowReview(row)?.old_score) }} → {{ scoreText(rowReview(row)?.new_score) }} 分
            </span>
            <span v-if="rowReview(row)?.comment" class="review-note__comment">
              “{{ rowReview(row)?.comment }}”
            </span>
            <span class="review-note__time">{{ formatDateTime(rowReview(row)?.created_at) }}</span>
          </div>
        </article>
      </section>
    </template>

    <AppModal
      v-model="reviewOpen"
      :title="reviewTarget ? `复核 Q${String(reviewTarget.seq).padStart(2, '0')}` : '复核'"
      :description="
        reviewTarget
          ? `本题满分 ${scoreText(reviewTarget.full_score)} 分。保存后会重新计算总分并通知学生。`
          : ''
      "
      size="sm"
    >
      <div v-if="reviewTarget" class="review-form">
        <div class="review-form__score">
          <label class="review-form__label" for="review-score">得分</label>
          <div class="review-form__row">
            <input
              id="review-score"
              v-model.number="newScore"
              type="number"
              min="0"
              :max="reviewTarget.full_score"
              step="0.5"
              class="review-form__input"
            />
            <span class="review-form__full mono">/ {{ scoreText(reviewTarget.full_score) }} 分</span>
            <span class="review-form__quick">
              <button type="button" @click="setScore(reviewTarget.full_score)">满分</button>
              <button type="button" @click="setScore(0)">零分</button>
            </span>
          </div>
        </div>

        <div class="review-form__comment">
          <label class="review-form__label" for="review-comment">评语（可选）</label>
          <textarea
            id="review-comment"
            v-model="comment"
            rows="3"
            maxlength="120"
            class="review-form__textarea"
            placeholder="写一句给学生看的说明"
          />
          <span class="review-form__count mono">{{ comment.length }}/120</span>
        </div>

        <p v-if="reviewError" class="review-form__error" role="alert">{{ reviewError }}</p>
      </div>

      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="reviewOpen = false">取消</button>
        <button
          type="button"
          class="btn btn--ink btn--sm"
          :disabled="saving"
          :aria-busy="saving || undefined"
          @click="saveReview"
        >
          {{ saving ? '保存中…' : '保存分数' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.grading-page {
  padding-bottom: 96px;
}

.grading-loading {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.state-card__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

/* ---------- 分数概览 ---------- */
.score-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 18px 28px;
  padding: 24px 26px 20px;
  border-radius: 26px;
  background:
    radial-gradient(120% 160% at 100% 0%, rgba(154, 230, 0, 0.18), transparent 52%),
    var(--color-ink);
  color: var(--color-paper-2);
}

.score-hero__main {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.score-hero__label {
  margin: 0;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.52);
}

.score-hero__number {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.score-hero__number b {
  font-size: 54px;
  font-weight: 650;
  line-height: 1;
  letter-spacing: -0.05em;
  color: var(--color-paper-2);
}

.score-hero__number span {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.5);
}

.score-hero__chips {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 4px;
}

.score-hero__rate {
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--color-lime);
  font-size: 10.5px;
  font-weight: 700;
  color: #16200a;
}

.score-hero__status {
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.12);
  font-size: 10px;
  font-weight: 550;
  color: rgba(255, 255, 255, 0.85);
}

.score-hero__late {
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(255, 128, 108, 0.16);
  font-size: 10px;
  color: #ff9c8d;
}

.score-hero__stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(84px, 1fr));
  gap: 8px;
}

.hero-stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 12px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.07);
}

.hero-stat span {
  font-size: 9px;
  letter-spacing: 0.08em;
  color: rgba(255, 255, 255, 0.5);
}

.hero-stat b {
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-paper-2);
}

.hero-stat b.is-attention {
  color: #ffb4a6;
}

.score-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 16px;
  grid-column: 1 / -1;
  padding-top: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.09);
  font-size: 10px;
  color: rgba(255, 255, 255, 0.5);
}

/* ---------- 提示 ---------- */
.grading-notice {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-top: 16px;
  padding: 12px 14px;
  border-radius: 14px;
  background: #fdf8ec;
  color: #8a6200;
}

.grading-notice p {
  margin: 0;
  font-size: 11px;
}

/* ---------- 逐题 ---------- */
.answers {
  margin-top: 22px;
}

.answers__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}

.answers__title {
  margin: 6px 0 0;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.025em;
}

.answers__hint {
  margin: 0;
  font-size: 10px;
  line-height: 1.6;
  white-space: nowrap;
  color: var(--color-ink-3);
}

.answer-card {
  position: relative;
  border-radius: 20px;
  padding: 20px 22px 22px;
  background: rgba(255, 255, 255, 0.68);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    inset 3px 0 0 var(--color-line);
}

.answer-card + .answer-card {
  margin-top: 10px;
}

.answer-card.is-correct {
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    inset 3px 0 0 var(--color-lime);
}

.answer-card.is-wrong {
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    inset 3px 0 0 #e78b7c;
}

.answer-card.is-review {
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    inset 3px 0 0 #e3b23c;
}

.answer-card.is-partial {
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    inset 3px 0 0 #d8b25a;
}

.answer-card__head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.answer-card__seq {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
}

.answer-card__type {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  font-size: 9.5px;
  font-weight: 650;
  color: var(--color-lime-deep);
}

.answer-card__verdict {
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.05);
  font-size: 9.5px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.answer-card.is-correct .answer-card__verdict {
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.answer-card.is-wrong .answer-card__verdict {
  background: #fdf1ef;
  color: var(--color-danger);
}

.answer-card.is-review .answer-card__verdict {
  background: #fdf8ec;
  color: #8a6200;
}

.answer-card.is-partial .answer-card__verdict {
  background: #fdf8ec;
  color: #8a6200;
}

.answer-card__score {
  margin-left: auto;
  font-size: 13px;
  font-weight: 650;
  color: var(--color-ink);
}

.answer-card__score em {
  font-size: 9.5px;
  font-style: normal;
  font-weight: 500;
  color: var(--color-ink-3);
}

.answer-card__review {
  height: 26px;
  padding: 0 10px;
  border: 0;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.05);
  font-size: 10px;
  font-weight: 600;
  color: var(--color-ink-2);
  transition: background var(--dur), color var(--dur);
}

.answer-card__review:hover {
  background: rgba(19, 26, 21, 0.09);
}

.answer-card__review.is-strong {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.answer-card__stem {
  margin: 13px 0 0;
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--color-ink);
  white-space: pre-wrap;
}

/* ---------- 选项 ---------- */
.answer-options {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin: 13px 0 0;
  padding: 0;
  list-style: none;
}

.answer-option {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 8px 11px;
  border-radius: 9px;
  background: rgba(19, 26, 21, 0.025);
}

.answer-option.is-correct {
  background: var(--color-lime-wash);
}

.answer-option.is-wrong {
  background: #fdf1ef;
}

.answer-option__key {
  display: grid;
  place-items: center;
  width: 21px;
  height: 21px;
  flex: none;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.8);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 9.5px;
  font-weight: 700;
  color: var(--color-ink-2);
}

.answer-option.is-correct .answer-option__key {
  background: var(--color-lime);
  box-shadow: none;
  color: #16200a;
}

.answer-option.is-wrong .answer-option__key {
  background: #f3c0b8;
  box-shadow: none;
  color: #6f1f12;
}

.answer-option__text {
  flex: 1;
  min-width: 0;
  padding-top: 2px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--color-ink-2);
}

.answer-option.is-correct .answer-option__text {
  color: var(--color-ink);
}

.answer-option__mark {
  display: grid;
  place-items: center;
  width: 17px;
  height: 17px;
  flex: none;
  border-radius: 50%;
  margin-top: 2px;
}

.answer-option__mark.is-right {
  background: var(--color-lime-deep);
  color: var(--color-paper-2);
}

.answer-option__mark.is-wrong {
  background: #c9563f;
  color: #fff;
}

/* ---------- 答案对照 ---------- */
.answer-compare {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 34px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--color-line-soft);
}

.answer-compare__col {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.answer-compare__label {
  font-size: 9px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.answer-compare__col b {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink);
}

.answer-compare__col b.is-empty {
  font-weight: 500;
  color: var(--color-ink-3);
}

.answer-compare__col b.is-wrong {
  color: var(--color-danger);
}

/* ---------- 解析 / 复核 ---------- */
.answer-analysis {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.03);
}

.answer-analysis__label {
  flex: none;
  padding-top: 3px;
  font-size: 9px;
  font-weight: 650;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
}

.answer-analysis__text {
  flex: 1;
  margin: 0;
  font-size: 11px;
  line-height: 1.7;
  color: var(--color-ink-2);
  white-space: pre-wrap;
}

.review-flag {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-top: 10px;
  padding: 8px 11px;
  border-radius: 9px;
  background: #fdf8ec;
  font-size: 10.5px;
  color: #8a6200;
}

.review-note {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 7px;
  margin-top: 10px;
  padding: 9px 11px;
  border-radius: 9px;
  background: rgba(154, 230, 0, 0.09);
  font-size: 10px;
  color: var(--color-ink-2);
}

.review-note__label {
  font-weight: 650;
  color: var(--color-lime-deep);
}

.review-note__scores {
  font-weight: 600;
}

.review-note__comment {
  color: var(--color-ink-2);
}

.review-note__time {
  margin-left: auto;
  color: var(--color-ink-3);
}

/* ---------- 复核弹窗 ---------- */
.review-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.review-form__label {
  display: block;
  margin-bottom: 7px;
  font-size: 10px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.review-form__row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.review-form__input {
  width: 90px;
  height: 40px;
  padding: 0 11px;
  border: 0;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.04);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-size: 15px;
  font-weight: 650;
  color: var(--color-ink);
  outline: none;
}

.review-form__input:focus {
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.review-form__full {
  font-size: 11px;
  color: var(--color-ink-3);
}

.review-form__quick {
  display: inline-flex;
  gap: 4px;
  margin-left: auto;
}

.review-form__quick button {
  height: 26px;
  padding: 0 9px;
  border: 0;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.05);
  font-size: 10px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.review-form__quick button:hover {
  background: rgba(19, 26, 21, 0.09);
}

.review-form__comment {
  position: relative;
}

.review-form__textarea {
  width: 100%;
  padding: 10px 12px 22px;
  border: 0;
  border-radius: 11px;
  background: rgba(19, 26, 21, 0.035);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-family: inherit;
  font-size: 12px;
  line-height: 1.65;
  color: var(--color-ink);
  resize: vertical;
  outline: none;
}

.review-form__textarea:focus {
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.review-form__count {
  position: absolute;
  right: 10px;
  bottom: 7px;
  font-size: 9px;
  color: var(--color-ink-3);
}

.review-form__error {
  margin: 0;
  padding: 9px 11px;
  border-radius: 9px;
  background: #fdf1ef;
  font-size: 11px;
  color: var(--color-danger);
}

@media (max-width: 900px) {
  .score-hero {
    grid-template-columns: 1fr;
  }

  .score-hero__stats {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .score-hero {
    padding: 20px 18px 16px;
    border-radius: 20px;
  }

  .score-hero__number b {
    font-size: 44px;
  }

  .score-hero__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .answers__head {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }

  .answers__hint {
    text-align: left;
  }

  .answer-card {
    padding: 18px 16px 20px;
  }

  .answer-card__score {
    margin-left: 0;
  }

  .answer-card__review {
    margin-left: auto;
  }

  .answer-compare {
    gap: 8px 20px;
  }
}
</style>
