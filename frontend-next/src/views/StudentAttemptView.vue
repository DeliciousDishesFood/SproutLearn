<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { attemptsApi } from '@/api'
import type { AttemptDetail, QuestionItem } from '@/api/types'
import { toast } from '@/composables/useToast'
import {
  formatDuration,
  isAnswered,
  paperKindLabel,
  questionTypeLabel,
} from '@/lib/format'

const route = useRoute()
const router = useRouter()

const attemptId = computed(() => Number(route.params.attemptId))

const loading = ref(true)
const errorText = ref('')
const submitting = ref(false)
const detail = ref<AttemptDetail | null>(null)
const answers = reactive<Record<string, unknown>>({})
const currentIndex = ref(0)

const saveState = ref<'idle' | 'saving' | 'saved' | 'error'>('idle')
const dirty = new Set<number>()
let flushTimer: ReturnType<typeof setTimeout> | null = null
let flushing: Promise<boolean> | null = null

const remaining = ref<number | null>(null)
let countdownBase = 0
let countdownAt = 0
let countdownTimer: ReturnType<typeof setInterval> | null = null

const sheetOpen = ref(false)
const submitOpen = ref(false)
const leaveOpen = ref(false)

const questions = computed<QuestionItem[]>(() => detail.value?.questions ?? [])
const current = computed<QuestionItem | null>(() => questions.value[currentIndex.value] ?? null)
const total = computed(() => questions.value.length)
const paper = computed(() => detail.value?.paper ?? null)
const attempt = computed(() => detail.value?.attempt ?? null)
const status = computed(() => attempt.value?.status ?? 'doing')
const expired = computed(() => remaining.value !== null && remaining.value <= 0)
const locked = computed(() => expired.value || status.value !== 'doing' || submitting.value)

const answeredCount = computed(
  () => questions.value.filter((question) => isAnswered(answers[String(question.id)])).length,
)
const unansweredCount = computed(() => total.value - answeredCount.value)

const timerLabel = computed(() =>
  remaining.value === null ? '不限时' : formatDuration(remaining.value),
)
const timerWarning = computed(() => remaining.value !== null && remaining.value <= 300)

const saveLabel = computed(() => {
  if (saveState.value === 'saving') return '正在保存…'
  if (saveState.value === 'error') return '保存失败'
  if (saveState.value === 'saved') return '已保存'
  return '自动保存'
})

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个作答不属于当前激活班，请先切换班级'
  if (code === 40401 || code === 40400) return '没有找到这次作答'
  if (code === 40917) return '作答已提交，不能继续修改'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

function startCountdown(seconds: number | null | undefined): void {
  if (countdownTimer) {
    clearInterval(countdownTimer)
    countdownTimer = null
  }
  if (seconds === null || seconds === undefined) {
    remaining.value = null
    return
  }
  countdownBase = Math.max(0, seconds)
  countdownAt = Date.now()
  remaining.value = countdownBase
  countdownTimer = setInterval(() => {
    const elapsed = Math.floor((Date.now() - countdownAt) / 1000)
    remaining.value = Math.max(0, countdownBase - elapsed)
    if (remaining.value <= 0 && countdownTimer) {
      clearInterval(countdownTimer)
      countdownTimer = null
    }
  }, 500)
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const result = await attemptsApi.detail(attemptId.value)
    if (result.attempt.status !== 'doing') {
      await router.replace(`/student/attempts/${attemptId.value}/result`)
      return
    }
    detail.value = result
    for (const question of result.questions ?? []) {
      const saved = result.answers?.[String(question.id)]
      if (saved !== undefined) answers[String(question.id)] = saved
    }
    startCountdown(result.remaining_seconds)
    saveState.value = Object.keys(result.answers ?? {}).length ? 'saved' : 'idle'
  } catch (cause) {
    errorText.value = messageOf(cause, '作答没有加载出来')
  } finally {
    loading.value = false
  }
}

/* ---------- 作答与保存 ---------- */

function valueOf(question: QuestionItem): unknown {
  return answers[String(question.id)]
}

function markDirty(questionId: number): void {
  dirty.add(questionId)
  saveState.value = 'saving'
  if (flushTimer) clearTimeout(flushTimer)
  flushTimer = setTimeout(() => {
    flushTimer = null
    void flush()
  }, 500)
}

async function flush(): Promise<boolean> {
  if (flushing) return flushing
  if (!dirty.size) {
    if (saveState.value !== 'saved') saveState.value = 'saved'
    return true
  }
  const ids = [...dirty]
  dirty.clear()
  saveState.value = 'saving'
  flushing = (async () => {
    const results = await Promise.allSettled(
      ids.map((id) =>
        attemptsApi.saveAnswer(attemptId.value, id, { answer: answers[String(id)] ?? null }),
      ),
    )
    results.forEach((result, index) => {
      if (result.status === 'rejected') dirty.add(ids[index])
    })
    if (dirty.size) {
      saveState.value = 'error'
      return false
    }
    saveState.value = 'saved'
    return true
  })()
  try {
    return await flushing
  } finally {
    flushing = null
  }
}

function retrySave(): void {
  if (saveState.value === 'saving') return
  void flush().then((ok) => {
    if (ok) toast.success('答案已保存')
    else toast.error('仍有答案未保存，请检查网络后重试')
  })
}

function choose(question: QuestionItem, key: string): void {
  if (locked.value) return
  if (question.type === 'multiple') {
    const previous = Array.isArray(valueOf(question)) ? (valueOf(question) as string[]).map(String) : []
    const next = previous.includes(key)
      ? previous.filter((item) => item !== key)
      : [...previous, key]
    answers[String(question.id)] = next
  } else {
    answers[String(question.id)] = key
  }
  markDirty(question.id)
}

function chosen(question: QuestionItem, key: string): boolean {
  const value = valueOf(question)
  if (question.type === 'multiple') {
    return Array.isArray(value) && value.map(String).includes(key)
  }
  return String(value ?? '') === key
}

function chooseJudge(question: QuestionItem, flag: boolean): void {
  if (locked.value) return
  answers[String(question.id)] = flag
  markDirty(question.id)
}

function judgeValue(question: QuestionItem): boolean | null {
  const value = valueOf(question)
  if (value === true || value === 'true') return true
  if (value === false || value === 'false') return false
  return null
}

function onBlank(question: QuestionItem, event: Event): void {
  if (locked.value) return
  answers[String(question.id)] = (event.target as HTMLTextAreaElement).value
  markDirty(question.id)
}

/* ---------- 导航 ---------- */

function goTo(index: number): void {
  if (index < 0 || index >= total.value) return
  currentIndex.value = index
  sheetOpen.value = false
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function next(): void {
  if (currentIndex.value >= total.value - 1) {
    sheetOpen.value = true
    return
  }
  goTo(currentIndex.value + 1)
}

function prev(): void {
  goTo(Math.max(0, currentIndex.value - 1))
}

/* ---------- 提交 / 离开 ---------- */

async function confirmSubmit(): Promise<void> {
  if (submitting.value) return
  submitting.value = true
  try {
    if (!(await flush())) {
      await new Promise((resolve) => setTimeout(resolve, 250))
      if (!(await flush())) {
        toast.error('还有答案没有保存，暂时不能交卷')
        return
      }
    }
    const result = await attemptsApi.submit(attemptId.value)
    submitOpen.value = false
    toast.success(`已交卷 · ${result.attempt.total_score} / ${result.attempt.full_score} 分`)
    await router.replace(`/student/attempts/${attemptId.value}/result`)
  } catch (cause) {
    toast.error(messageOf(cause, '交卷失败，请稍后重试'))
  } finally {
    submitting.value = false
  }
}

async function leave(): Promise<void> {
  await flush()
  leaveOpen.value = false
  const classId = attempt.value?.class_id
  await router.push(
    classId ? `/student/courses/${classId}/homework` : '/student/courses',
  )
}

watch(sheetOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
})

onMounted(() => {
  void load()
  document.body.style.overflow = ''
})

onBeforeUnmount(() => {
  if (flushTimer) clearTimeout(flushTimer)
  if (countdownTimer) clearInterval(countdownTimer)
  document.body.style.overflow = ''
  if (!submitting.value && status.value === 'doing') void flush()
})
</script>

<template>
  <div class="exam">
    <header class="exam-bar">
      <div class="exam-bar__left">
        <button type="button" class="exam-bar__exit" aria-label="退作答" @click="leaveOpen = true">
          <Icon name="arrowLeft" :size="16" />
        </button>
        <div class="exam-bar__title">
          <p class="exam-bar__paper">{{ paper?.title || '作答' }}</p>
          <p class="exam-bar__meta">
            {{ paper ? paperKindLabel(paper.kind) : '作答' }}
            <template v-if="total"> · 共 {{ total }} 题</template>
          </p>
        </div>
      </div>

      <div class="exam-bar__right">
        <span class="exam-save" :class="`is-${saveState}`">
          <span class="exam-save__dot" />
          {{ saveLabel }}
          <button v-if="saveState === 'error'" type="button" class="exam-save__retry" @click="retrySave">
            重试
          </button>
        </span>
        <span class="exam-timer" :class="{ 'is-warning': timerWarning }">
          <Icon name="clock" :size="14" />
          <span class="mono">{{ timerLabel }}</span>
        </span>
        <button type="button" class="btn btn--ink btn--sm exam-bar__submit" @click="submitOpen = true">
          交卷
        </button>
      </div>
    </header>

    <div v-if="loading" class="exam-state">
      <span class="sk-line" style="width: 180px" />
      <span class="sk-line" style="width: 420px; height: 26px" />
      <span class="sk-line" style="width: 340px" />
    </div>

    <div v-else-if="errorText" class="exam-state exam-state--error" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">作答没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <div class="exam-state__actions">
        <button type="button" class="btn btn--ink btn--sm" @click="load">
          <Icon name="refresh" :size="14" />重新加载
        </button>
        <RouterLink to="/student/courses" class="btn btn--ghost btn--sm">回到课程</RouterLink>
      </div>
    </div>

    <template v-else-if="detail && current">
      <div v-if="expired" class="exam-expired" role="alert">
        <Icon name="alert" :size="15" />
        时间到了，已停止保存新答案。现在交卷会按最后一次保存的内容判分。
      </div>

      <main class="exam-body">
        <section class="exam-main" aria-live="polite">
          <div class="q-head">
            <span class="q-head__seq mono">
              {{ String(currentIndex + 1).padStart(2, '0') }}
              <em>/ {{ String(total).padStart(2, '0') }}</em>
            </span>
            <span class="q-head__type">{{ questionTypeLabel(current.type) }}</span>
            <span class="q-head__score mono">{{ current.score }} 分</span>
            <span v-if="current.knowledge_tag" class="q-head__tag">{{ current.knowledge_tag }}</span>
          </div>

          <h1 class="q-stem">{{ current.stem }}</h1>

          <!-- 判断 -->
          <div v-if="current.type === 'judge'" class="q-options q-options--judge">
            <button
              type="button"
              class="q-option"
              :class="{ 'is-on': judgeValue(current) === true }"
              :disabled="locked"
              @click="chooseJudge(current, true)"
            >
              <span class="q-option__key">✓</span>
              <span class="q-option__text">正确</span>
              <span class="q-option__mark" />
            </button>
            <button
              type="button"
              class="q-option"
              :class="{ 'is-on': judgeValue(current) === false }"
              :disabled="locked"
              @click="chooseJudge(current, false)"
            >
              <span class="q-option__key">✕</span>
              <span class="q-option__text">错误</span>
              <span class="q-option__mark" />
            </button>
          </div>

          <!-- 选择 -->
          <div v-else-if="current.options?.length" class="q-options">
            <button
              v-for="option in current.options"
              :key="option.key"
              type="button"
              class="q-option"
              :class="{
                'is-on': chosen(current, option.key),
                'is-multi': current.type === 'multiple',
              }"
              :disabled="locked"
              @click="choose(current, option.key)"
            >
              <span class="q-option__key mono">{{ option.key }}</span>
              <span class="q-option__text">{{ option.text }}</span>
              <span class="q-option__mark">
                <Icon v-if="chosen(current, option.key)" name="check" :size="12" :stroke="3" />
              </span>
            </button>
          </div>

          <!-- 填空 -->
          <div v-else class="q-blank">
            <label class="q-blank__label" :for="`blank-${current.id}`">你的答案</label>
            <textarea
              :id="`blank-${current.id}`"
              class="q-blank__input"
              rows="4"
              :value="valueOf(current) === undefined || valueOf(current) === null ? '' : String(valueOf(current))"
              :disabled="locked"
              placeholder="把答案写在这里，自动保存"
              @input="onBlank(current, $event)"
            />
            <p class="q-blank__hint">
              {{ current.type === 'blank' ? '多个空可以用换行分开；老师会按空判分。' : '写清楚关键步骤即可。' }}
            </p>
          </div>

          <footer class="q-foot">
            <button type="button" class="btn btn--ghost btn--sm" :disabled="currentIndex === 0" @click="prev">
              <Icon name="arrowLeft" :size="13" />上一题
            </button>
            <span class="q-foot__hint">
              {{ currentIndex === total - 1 ? '最后一题，检查后交卷' : '答完这题继续下一题' }}
            </span>
            <button type="button" class="btn btn--ink btn--sm" @click="next">
              {{ currentIndex === total - 1 ? '检查答题卡' : '下一题' }}
              <Icon name="arrowRight" :size="13" />
            </button>
          </footer>
        </section>

        <aside class="exam-sheet" aria-label="答题卡">
          <div class="sheet-panel">
            <div class="sheet-panel__head">
              <p class="sheet-panel__title">答题卡</p>
              <p class="sheet-panel__count mono">
                {{ answeredCount }}<em>/{{ total }}</em>
              </p>
            </div>

            <div class="sheet-dots">
              <button
                v-for="(question, index) in questions"
                :key="question.id"
                type="button"
                class="sheet-dot"
                :class="{
                  'is-on': index === currentIndex,
                  'is-done': isAnswered(answers[String(question.id)]),
                }"
                :aria-label="`第 ${index + 1} 题${isAnswered(answers[String(question.id)]) ? '，已作答' : '，未作答'}`"
                :aria-current="index === currentIndex ? 'true' : undefined"
                @click="goTo(index)"
              >
                <span class="mono">{{ index + 1 }}</span>
              </button>
            </div>

            <div class="sheet-legend">
              <span><i class="legend-dot is-done" />已答</span>
              <span><i class="legend-dot" />未答</span>
              <span><i class="legend-dot is-on" />当前</span>
            </div>

            <div class="sheet-progress">
              <span class="sheet-progress__bar">
                <span
                  class="sheet-progress__fill"
                  :style="{ width: `${total ? (answeredCount / total) * 100 : 0}%` }"
                />
              </span>
              <span class="sheet-progress__text">{{ unansweredCount ? `还有 ${unansweredCount} 题没答` : '全部答完，可以交卷' }}</span>
            </div>

            <button type="button" class="btn btn--ink sheet-submit" @click="submitOpen = true">
              交卷
              <Icon name="check" :size="14" />
            </button>
          </div>
        </aside>
      </main>

      <!-- 移动端底栏 -->
      <div class="exam-mobile">
        <button type="button" class="exam-mobile__sheet" @click="sheetOpen = true">
          <span class="exam-mobile__badge mono">{{ answeredCount }}/{{ total }}</span>
          答题卡
        </button>
        <button
          type="button"
          class="exam-mobile__nav"
          :disabled="currentIndex === 0"
          aria-label="上一题"
          @click="prev"
        >
          <Icon name="arrowLeft" :size="16" />
        </button>
        <button type="button" class="exam-mobile__nav" aria-label="下一题" @click="next">
          <Icon name="arrowRight" :size="16" />
        </button>
        <button type="button" class="exam-mobile__submit btn btn--ink btn--sm" @click="submitOpen = true">
          交卷
        </button>
      </div>

      <!-- 手机答题卡抽屉 -->
      <Teleport to="body">
        <Transition name="sheet">
          <div v-if="sheetOpen" class="sheet-layer">
            <div class="sheet-backdrop" @click="sheetOpen = false" />
            <div class="sheet exam-sheet-sheet" role="dialog" aria-modal="true" aria-label="答题卡">
              <span class="sheet__handle" aria-hidden="true" />
              <div class="sheet-mobile__head">
                <p class="sheet-panel__title">答题卡</p>
                <button type="button" class="sheet-mobile__close" aria-label="关闭" @click="sheetOpen = false">
                  <Icon name="close" :size="16" />
                </button>
              </div>
              <div class="sheet-dots sheet-dots--mobile">
                <button
                  v-for="(question, index) in questions"
                  :key="question.id"
                  type="button"
                  class="sheet-dot"
                  :class="{
                    'is-on': index === currentIndex,
                    'is-done': isAnswered(answers[String(question.id)]),
                  }"
                  @click="goTo(index)"
                >
                  <span class="mono">{{ index + 1 }}</span>
                </button>
              </div>
              <p class="sheet-progress__text">{{ unansweredCount ? `还有 ${unansweredCount} 题没答` : '全部答完，可以交卷' }}</p>
              <button type="button" class="btn btn--ink exam-sheet-sheet__submit" @click="submitOpen = true; sheetOpen = false">
                交卷
                <Icon name="check" :size="14" />
              </button>
            </div>
          </div>
        </Transition>
      </Teleport>

      <AppModal
        v-model="submitOpen"
        title="确认交卷"
        :description="`已答 ${answeredCount} / ${total} 题。交卷后不能修改答案。`"
      >
        <div class="submit-check">
          <div class="submit-check__row">
            <span>已作答</span>
            <b class="mono">{{ answeredCount }} 题</b>
          </div>
          <div class="submit-check__row">
            <span>未作答</span>
            <b class="mono" :class="{ 'is-warn': unansweredCount > 0 }">{{ unansweredCount }} 题</b>
          </div>
          <p v-if="unansweredCount" class="submit-check__note">
            还有空题，仍要交卷吗？空题会按 0 分计入。
          </p>
          <p v-if="saveState === 'error'" class="submit-check__note is-error">
            有答案没有保存成功，提交前会自动重试。
          </p>
        </div>
        <template #footer>
          <button type="button" class="btn btn--ghost btn--sm" @click="submitOpen = false">继续作答</button>
          <button
            type="button"
            class="btn btn--ink btn--sm"
            :disabled="submitting"
            :aria-busy="submitting || undefined"
            @click="confirmSubmit"
          >
            {{ submitting ? '正在交卷…' : '确认交卷' }}
          </button>
        </template>
      </AppModal>

      <AppModal
        v-model="leaveOpen"
        title="先离开一会儿？"
        description="答案会自动保存。回到作业页后，点“继续作答”就能接着写。"
        size="sm"
      >
        <template #footer>
          <button type="button" class="btn btn--ghost btn--sm" @click="leaveOpen = false">继续作答</button>
          <button type="button" class="btn btn--ink btn--sm" @click="leave">离开</button>
        </template>
      </AppModal>
    </template>
  </div>
</template>

<style scoped>
.exam {
  min-height: 100dvh;
  padding-bottom: 40px;
}

/* ---------- 顶栏 ---------- */
.exam-bar {
  position: sticky;
  top: 0;
  z-index: 40;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 12px clamp(16px, 4vw, 36px);
  background: rgba(244, 248, 252, 0.78);
  backdrop-filter: blur(20px) saturate(1.15);
  -webkit-backdrop-filter: blur(20px) saturate(1.15);
  box-shadow: 0 1px 0 var(--color-line-soft);
}

.exam-bar__left {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}

.exam-bar__exit {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: none;
  border: 0;
  border-radius: 50%;
  background: rgba(19, 26, 21, 0.05);
  color: var(--color-ink-2);
  transition: background var(--dur), color var(--dur);
}

.exam-bar__exit:hover {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.exam-bar__title {
  min-width: 0;
}

.exam-bar__paper {
  overflow: hidden;
  margin: 0;
  font-size: 13.5px;
  font-weight: 650;
  letter-spacing: -0.01em;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.exam-bar__meta {
  margin: 2px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.exam-bar__right {
  display: flex;
  align-items: center;
  gap: 16px;
  flex: none;
}

.exam-save {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  font-weight: 550;
  color: var(--color-ink-3);
}

.exam-save__dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--color-ink-3);
}

.exam-save.is-saved .exam-save__dot {
  background: #3d8b63;
}

.exam-save.is-saving .exam-save__dot {
  background: var(--color-lime-deep);
  animation: pulse-dot 1.2s infinite;
}

.exam-save.is-error {
  color: var(--color-danger);
}

.exam-save.is-error .exam-save__dot {
  background: var(--color-danger);
}

.exam-save__retry {
  border: 0;
  background: transparent;
  font-size: 11px;
  font-weight: 650;
  color: var(--color-danger);
  text-decoration: underline;
}

.exam-timer {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.05);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.03em;
  color: var(--color-ink);
}

.exam-timer.is-warning {
  background: var(--color-warn-wash);
  color: var(--color-warn);
}

/* ---------- 状态 ---------- */
.exam-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  max-width: 720px;
  margin: 16vh auto 0;
  padding: 0 24px;
  text-align: center;
}

.exam-state--error .state-card__title {
  font-size: 17px;
}

.exam-state__actions {
  display: flex;
  gap: 10px;
  margin-top: 6px;
}

.exam-expired {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin: 14px auto 0;
  max-width: 760px;
  padding: 9px 16px;
  border-radius: 999px;
  background: var(--color-warn-wash);
  color: var(--color-warn);
  font-size: 11.5px;
  font-weight: 550;
}

/* ---------- 主体 ---------- */
.exam-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 292px;
  align-items: start;
  gap: clamp(30px, 5vw, 64px);
  max-width: 1180px;
  margin: 0 auto;
  padding: 34px clamp(20px, 4vw, 40px) 80px;
}

.exam-main {
  min-width: 0;
  max-width: 760px;
}

.q-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.q-head__seq {
  font-size: 22px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.03em;
}

.q-head__seq em {
  font-size: 11px;
  font-style: normal;
  font-weight: 500;
  color: var(--color-ink-3);
}

.q-head__type {
  display: inline-flex;
  align-items: center;
  height: 23px;
  padding: 0 9px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: 10.5px;
  font-weight: 650;
}

.q-head__score {
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.q-head__tag {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.q-stem {
  margin: 20px 0 28px;
  font-size: clamp(19px, 2.1vw, 23px);
  font-weight: 600;
  line-height: 1.62;
  letter-spacing: -0.015em;
  color: var(--color-ink);
  white-space: pre-wrap;
}

.q-options {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.q-option {
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  min-height: 56px;
  padding: 12px 16px;
  border: 0;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.68);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
  text-align: left;
  transition:
    background var(--dur),
    box-shadow var(--dur),
    transform var(--dur) var(--ease-out);
}

.q-option:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line);
}

.q-option.is-on {
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.q-option:disabled {
  cursor: default;
  opacity: 0.8;
}

.q-option__key {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: none;
  border-radius: 50%;
  background: rgba(19, 26, 21, 0.05);
  font-size: 12px;
  font-weight: 650;
  color: var(--color-ink-2);
  transition: background var(--dur), color var(--dur);
}

.q-option.is-multi .q-option__key {
  border-radius: 8px;
}

.q-option.is-on .q-option__key {
  background: var(--color-ink);
  color: var(--color-lime);
}

.q-option__text {
  flex: 1;
  min-width: 0;
  font-size: 14px;
  line-height: 1.55;
}

.q-option__mark {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  flex: none;
  border-radius: 50%;
  box-shadow: inset 0 0 0 1.5px var(--color-line);
  color: #16200a;
  transition: background var(--dur), box-shadow var(--dur);
}

.q-option.is-multi .q-option__mark {
  border-radius: 5px;
}

.q-option.is-on .q-option__mark {
  background: var(--color-lime);
  box-shadow: none;
}

.q-options--judge {
  display: grid;
  grid-template-columns: 1fr 1fr;
}

.q-options--judge .q-option {
  justify-content: center;
  min-height: 84px;
  flex-direction: column;
  gap: 6px;
  text-align: center;
}

.q-options--judge .q-option__key {
  width: 34px;
  height: 34px;
  background: rgba(19, 26, 21, 0.05);
  font-size: 15px;
}

.q-options--judge .q-option__text {
  flex: none;
  font-size: 14px;
  font-weight: 600;
}

.q-options--judge .q-option__mark {
  display: none;
}

.q-blank__label {
  display: block;
  margin-bottom: 8px;
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.q-blank__input {
  width: 100%;
  min-height: 128px;
  padding: 16px 18px;
  border: 0;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.72);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
  font-size: 15px;
  line-height: 1.7;
  resize: vertical;
  outline: none;
  transition: box-shadow var(--dur);
}

.q-blank__input:focus {
  box-shadow: inset 0 0 0 1.5px var(--color-lime);
}

.q-blank__input:disabled {
  opacity: 0.7;
}

.q-blank__hint {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

.q-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-top: 36px;
  padding-top: 22px;
  border-top: 1px solid var(--color-line-soft);
}

.q-foot__hint {
  font-size: 11px;
  color: var(--color-ink-3);
}

/* ---------- 答题卡 ---------- */
.exam-sheet {
  position: sticky;
  top: 86px;
}

.sheet-panel {
  border-radius: 24px;
  padding: 22px;
  background: rgba(255, 255, 255, 0.66);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
}

.sheet-panel__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
}

.sheet-panel__title {
  margin: 0;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: 0.02em;
}

.sheet-panel__count {
  font-size: 16px;
  font-weight: 600;
}

.sheet-panel__count em {
  font-size: 10px;
  font-style: normal;
  color: var(--color-ink-3);
}

.sheet-dots {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 7px;
  margin-top: 16px;
}

.sheet-dot {
  display: grid;
  place-items: center;
  aspect-ratio: 1;
  border: 0;
  border-radius: 9px;
  background: rgba(19, 26, 21, 0.04);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition:
    background var(--dur),
    color var(--dur),
    box-shadow var(--dur);
}

.sheet-dot.is-done {
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.sheet-dot.is-on {
  background: var(--color-ink);
  color: var(--color-paper-2);
  box-shadow: 0 0 0 2px var(--color-paper), 0 0 0 3.5px var(--color-ink);
}

.sheet-legend {
  display: flex;
  gap: 14px;
  margin-top: 16px;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.sheet-legend > span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.legend-dot {
  width: 8px;
  height: 8px;
  border-radius: 3px;
  background: rgba(19, 26, 21, 0.08);
}

.legend-dot.is-done {
  background: var(--color-lime);
}

.legend-dot.is-on {
  background: var(--color-ink);
}

.sheet-progress {
  margin-top: 18px;
}

.sheet-progress__bar {
  display: block;
  height: 4px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.07);
  overflow: hidden;
}

.sheet-progress__fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--color-lime-deep);
  transition: width 360ms var(--ease-out);
}

.sheet-progress__text {
  display: block;
  margin-top: 8px;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.sheet-submit {
  width: 100%;
  margin-top: 18px;
}

/* ---------- 移动端 ---------- */
.exam-mobile {
  display: none;
}

.sheet-layer {
  position: fixed;
  inset: 0;
  z-index: 90;
  display: flex;
  align-items: flex-end;
  justify-content: center;
}

.sheet-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(16, 25, 20, 0.38);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
}

.sheet {
  position: relative;
  width: 100%;
  max-width: 560px;
  border-radius: 26px 26px 0 0;
  background: linear-gradient(170deg, rgba(255, 255, 255, 0.98), rgba(248, 251, 254, 0.98));
  box-shadow: 0 -20px 50px -30px rgba(13, 23, 18, 0.5);
  animation: sheet-up 320ms var(--ease-out) both;
}

.sheet__handle {
  display: block;
  width: 38px;
  height: 4px;
  margin: 10px auto 0;
  border-radius: 999px;
  background: var(--color-line);
}

@keyframes sheet-up {
  from {
    transform: translateY(24px);
    opacity: 0;
  }
  to {
    transform: none;
    opacity: 1;
  }
}

.exam-sheet-sheet {
  max-height: 70dvh;
  padding: 8px 22px 30px;
}

.sheet-mobile__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 18px;
}

.sheet-mobile__close {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 0;
  border-radius: 50%;
  background: rgba(19, 26, 21, 0.05);
  color: var(--color-ink-2);
}

.sheet-dots--mobile {
  grid-template-columns: repeat(5, 1fr);
  gap: 10px;
}

.sheet-dots--mobile .sheet-dot {
  font-size: 13px;
}

.exam-sheet-sheet__submit {
  width: 100%;
  margin-top: 22px;
}

/* 提交摘要 */
.submit-check {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.submit-check__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: var(--color-ink-2);
}

.submit-check__row b {
  font-weight: 650;
  color: var(--color-ink);
}

.submit-check__row b.is-warn {
  color: #a35b00;
}

.submit-check__note {
  margin: 8px 0 0;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--color-warn-wash);
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-warn);
}

.submit-check__note.is-error {
  background: #fdf1ef;
  color: var(--color-danger);
}

@media (max-width: 900px) {
  .exam-body {
    grid-template-columns: 1fr;
    padding-bottom: 130px;
  }

  .exam-sheet {
    display: none;
  }

  .exam-mobile {
    position: fixed;
    left: 12px;
    right: 12px;
    bottom: 12px;
    z-index: 45;
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.86);
    box-shadow:
      inset 0 0 0 1px rgba(255, 255, 255, 0.9),
      0 18px 40px -24px rgba(13, 23, 18, 0.4);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
  }

  .exam-mobile__sheet {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    height: 38px;
    padding: 0 13px;
    border: 0;
    border-radius: 999px;
    background: rgba(19, 26, 21, 0.05);
    font-size: 11.5px;
    font-weight: 600;
    color: var(--color-ink-2);
  }

  .exam-mobile__badge {
    font-size: 10px;
    color: var(--color-lime-deep);
  }

  .exam-mobile__nav {
    display: grid;
    place-items: center;
    width: 38px;
    height: 38px;
    border: 0;
    border-radius: 50%;
    background: rgba(19, 26, 21, 0.05);
    color: var(--color-ink-2);
  }

  .exam-mobile__nav:disabled {
    opacity: 0.35;
  }

  .exam-mobile__submit {
    margin-left: auto;
  }

  .exam-bar__submit {
    display: none;
  }

  .exam-save {
    display: none;
  }
}

@media (max-width: 560px) {
  .exam-bar {
    padding: 10px 14px;
  }

  .exam-bar__right {
    gap: 10px;
  }

  .exam-timer {
    height: 30px;
    padding: 0 10px;
    font-size: 12px;
  }

  .exam-body {
    padding: 24px 18px 130px;
  }

  .q-stem {
    margin: 16px 0 22px;
  }

  .q-options--judge {
    grid-template-columns: 1fr;
  }

  .q-options--judge .q-option {
    min-height: 62px;
    flex-direction: row;
  }

  .q-foot__hint {
    display: none;
  }

  .exam-expired {
    margin: 10px 14px 0;
    border-radius: 14px;
    text-align: left;
  }
}
</style>
