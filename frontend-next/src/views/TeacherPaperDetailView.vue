<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { classesApi, papersApi } from '@/api'
import type { ClassDetail, PaperDetail, PaperQuestionItem } from '@/api/types'
import { toast } from '@/composables/useToast'
import { uiStore } from '@/stores/ui'
import {
  difficultyLabel,
  dueText,
  formatAnswer,
  formatDateTime,
  paperKindLabel,
  paperStatusLabel,
  questionTypeLabel,
} from '@/lib/format'

const route = useRoute()
const paperId = computed(() => Number(route.params.paperId))

const loading = ref(true)
const errorText = ref('')
const paper = ref<PaperDetail | null>(null)
const detail = ref<ClassDetail | null>(null)
const attemptTotal = ref<number | null>(null)

const actionOpen = ref(false)
const acting = ref(false)

const questions = computed<PaperQuestionItem[]>(() => paper.value?.questions ?? [])
const className = computed(() => detail.value?.class_name ?? '班级')
const classId = computed(() => paper.value?.class_id ?? detail.value?.id ?? null)
const isPublished = computed(() => paper.value?.status === 'published')
const canToggle = computed(
  () => paper.value?.status === 'published' || paper.value?.status === 'draft' || paper.value?.status === 'closed',
)

const statusTone = computed(() => {
  if (paper.value?.status === 'published') return 'is-published'
  if (paper.value?.status === 'draft') return 'is-draft'
  return 'is-closed'
})

const statusIcon = computed(() => {
  if (paper.value?.status === 'published') return 'eye'
  return 'lock'
})

const statusLine = computed(() => {
  if (!paper.value) return ''
  if (paper.value.status === 'published') {
    return paper.value.due_at
      ? `学生可以作答，${dueText(paper.value.due_at_utc ?? paper.value.due_at)}`
      : '学生可以作答，未设置截止时间'
  }
  if (paper.value.status === 'draft') return '草稿只对你可见，发布后学生才能在作业页看到。'
  return '已收卷，学生不能开始新作答；已提交的作答与成绩仍然保留。'
})

const actionLabel = computed(() => (isPublished.value ? '撤回试卷' : '发布试卷'))

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这份试卷不属于当前账号'
  if (code === 40305) return '班级已归档，暂停发布或撤回'
  if (code === 40301) return '当前账号没有教师权限'
  if (code === 40401 || code === 40400) return '试卷不存在或已删除'
  if (code === 40908) return '试卷没有题目，无法发布'
  if (code === 40909) return '试卷包含已删除的题目，无法发布'
  if (code === 40911) return '当前状态不允许撤回'
  if (code === 40004) return '截止时间已过，暂时无法发布'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const result = await papersApi.detail(paperId.value)
    paper.value = result
    if (result.class_id) uiStore.setTeacherClass(result.class_id)
    const [classResult, attemptResult] = await Promise.allSettled([
      classesApi.detail(result.class_id),
      papersApi.attempts(result.id, { page: 1, page_size: 1 }),
    ])
    detail.value = classResult.status === 'fulfilled' ? classResult.value : null
    attemptTotal.value = attemptResult.status === 'fulfilled' ? attemptResult.value.total : null
  } catch (cause) {
    paper.value = null
    errorText.value = messageOf(cause, '试卷没有加载出来')
  } finally {
    loading.value = false
  }
}

function openAction(): void {
  if (!canToggle.value) return
  actionOpen.value = true
}

async function runAction(): Promise<void> {
  const target = paper.value
  if (!target || acting.value) return
  acting.value = true
  const wasPublished = isPublished.value
  try {
    const updated = wasPublished
      ? await papersApi.withdraw(target.id)
      : await papersApi.publish(target.id)
    paper.value = updated
    actionOpen.value = false
    toast.success(wasPublished ? '试卷已撤回' : '试卷已发布')
  } catch (cause) {
    toast.error(messageOf(cause, '操作失败，请稍后重试'))
  } finally {
    acting.value = false
  }
}

function scoreText(value?: number | null): string {
  if (value === null || value === undefined) return '—'
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

function answerSet(value: unknown): string[] {
  if (Array.isArray(value)) return value.map((item) => String(item))
  if (value === null || value === undefined) return []
  return [String(value)]
}

function isRight(question: PaperQuestionItem, key: string): boolean {
  if (question.type === 'judge') return false
  return answerSet(question.answer).includes(key)
}

function answerText(question: PaperQuestionItem): string {
  return formatAnswer(question.answer, question.type)
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page paper-page">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/teacher/classes">我的班级</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink v-if="classId" :to="`/teacher/classes/${classId}`">{{ className }}</RouterLink>
      <span v-else>班级</span>
      <span class="crumb__sep">/</span>
      <RouterLink v-if="classId" :to="`/teacher/classes/${classId}/papers`">试卷</RouterLink>
      <span v-else>试卷</span>
      <span class="crumb__sep">/</span>
      <span>详情</span>
    </nav>

    <div v-if="loading" class="paper-loading" aria-label="试卷加载中">
      <span class="sk-line" style="width: 42%; height: 30px" />
      <span class="sk-line" style="width: 62%" />
      <span class="sk-line" style="width: 100%; height: 220px" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">试卷没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <div class="state-card__actions">
        <button type="button" class="btn btn--ink btn--sm" @click="load">
          <Icon name="refresh" :size="14" />重新加载
        </button>
        <RouterLink v-if="classId" :to="`/teacher/classes/${classId}/papers`" class="btn btn--ghost btn--sm">
          回到试卷列表
        </RouterLink>
      </div>
    </div>

    <template v-else-if="paper">
      <header class="page-head reveal">
        <div class="page-head__main">
          <p class="eyebrow">PAPER · 试卷详情</p>
          <h1 class="page-title">{{ paper.title }}</h1>
          <p class="page-sub">
            {{ paperKindLabel(paper.kind) }} ·
            {{ paper.mode === 'random' ? '随机组卷' : '固定组卷' }} ·
            {{ paper.question_count }} 题 · {{ scoreText(paper.total_score) }} 分
            <template v-if="paper.duration_minutes"> · {{ paper.duration_minutes }} 分钟</template>
            <template v-if="paper.due_at"> · 截止 {{ formatDateTime(paper.due_at) }}</template>
          </p>
        </div>
        <div class="page-actions">
          <RouterLink :to="`/teacher/papers/${paper.id}/attempts`" class="btn btn--ghost btn--sm">
            <Icon name="chart" :size="14" />
            查看作答
          </RouterLink>
          <button
            v-if="canToggle"
            type="button"
            class="btn btn--sm"
            :class="isPublished ? 'btn--ghost paper-page__withdraw' : 'btn--ink'"
            @click="openAction"
          >
            <Icon :name="isPublished ? 'lock' : 'send'" :size="14" />
            {{ actionLabel }}
          </button>
        </div>
      </header>

      <div class="paper-status reveal" :class="statusTone" style="--i: 1">
        <span class="paper-status__icon"><Icon :name="statusIcon" :size="16" /></span>
        <div class="paper-status__body">
          <p class="paper-status__title">
            {{ paperStatusLabel(paper.status) }}
          </p>
          <p class="paper-status__sub">{{ statusLine }}</p>
        </div>
        <span v-if="paper.expired" class="tone tone--plain paper-status__badge">已截止</span>
      </div>

      <div class="paper-grid">
        <main class="paper-main">
          <section class="sheet reveal" style="--i: 2" aria-labelledby="sheet-title">
            <header class="sheet__head">
              <div>
                <p class="eyebrow">CONTENT · 试卷内容</p>
                <h2 id="sheet-title" class="sheet__title">共 {{ questions.length }} 道题</h2>
              </div>
              <div class="sheet__score">
                <b class="mono">{{ scoreText(paper.total_score) }}</b>
                <span>总分</span>
              </div>
            </header>

            <ol v-if="questions.length" class="q-list">
              <li v-for="question in questions" :key="question.id" class="q-item">
                <div class="q-item__head">
                  <span class="q-item__seq mono">Q{{ String(question.seq).padStart(2, '0') }}</span>
                  <span class="q-item__type">{{ questionTypeLabel(question.type) }}</span>
                  <span class="q-item__score mono">{{ scoreText(question.score) }} 分</span>
                  <span v-if="question.difficulty" class="q-item__tag">
                    {{ difficultyLabel(question.difficulty) }}
                  </span>
                  <span v-if="question.knowledge_tag" class="q-item__tag q-item__tag--plain">
                    {{ question.knowledge_tag }}
                  </span>
                </div>

                <p class="q-item__stem">{{ question.stem }}</p>

                <ul v-if="question.options?.length" class="q-options">
                  <li
                    v-for="option in question.options"
                    :key="option.key"
                    class="q-option"
                    :class="{ 'is-right': isRight(question, option.key) }"
                  >
                    <span class="q-option__key mono">{{ option.key }}</span>
                    <span class="q-option__text">{{ option.text }}</span>
                    <span v-if="isRight(question, option.key)" class="q-option__mark" aria-label="标准答案">
                      <Icon name="check" :size="12" :stroke="2.5" />
                    </span>
                  </li>
                </ul>

                <div class="q-answer">
                  <span class="q-answer__label">标准答案</span>
                  <span class="q-answer__value">{{ answerText(question) }}</span>
                </div>

                <div v-if="question.analysis" class="q-analysis">
                  <span class="q-analysis__label">解析</span>
                  <p class="q-analysis__text">{{ question.analysis }}</p>
                </div>
              </li>
            </ol>

            <div v-else class="sheet__empty">
              <Icon name="book" :size="18" />
              <p>这份试卷还没有题目。</p>
            </div>
          </section>
        </main>

        <aside class="paper-side">
          <section class="side-card reveal" style="--i: 2" aria-labelledby="attempts-title">
            <p class="eyebrow">ATTEMPTS · 作答</p>
            <h2 id="attempts-title" class="side-card__title">
              <template v-if="attemptTotal === null">作答记录</template>
              <template v-else-if="attemptTotal">已收到 {{ attemptTotal }} 份</template>
              <template v-else>还没有作答</template>
            </h2>
            <p class="side-card__sub">
              <template v-if="paper.status === 'draft'">发布后学生才能开始作答。</template>
              <template v-else-if="attemptTotal === null">暂时取不到作答统计。</template>
              <template v-else-if="paper.status === 'closed'">已收卷，仍有待复核的作答可继续处理。</template>
              <template v-else>学生提交后可在这里逐份复核。</template>
            </p>
            <RouterLink :to="`/teacher/papers/${paper.id}/attempts`" class="btn btn--ghost btn--sm side-card__cta">
              查看作答列表
              <Icon name="arrowRight" :size="13" />
            </RouterLink>
          </section>

          <section class="meta-card reveal" style="--i: 3" aria-labelledby="meta-title">
            <p class="eyebrow">META · 试卷信息</p>
            <h2 id="meta-title" class="meta-card__title">设置与来源</h2>

            <dl class="meta-list">
              <div>
                <dt>状态</dt>
                <dd>{{ paperStatusLabel(paper.status) }}</dd>
              </div>
              <div>
                <dt>类型</dt>
                <dd>{{ paperKindLabel(paper.kind) }}</dd>
              </div>
              <div>
                <dt>组卷方式</dt>
                <dd>{{ paper.mode === 'random' ? '随机抽题' : '固定组卷' }}</dd>
              </div>
              <div>
                <dt>题序</dt>
                <dd>{{ paper.shuffle ? '逐人打乱' : '固定顺序' }}</dd>
              </div>
              <div>
                <dt>填空判分</dt>
                <dd>{{ paper.blank_mode === 'strict' ? '严格' : '智能' }}</dd>
              </div>
              <div>
                <dt>创建时间</dt>
                <dd>{{ formatDateTime(paper.created_at) }}</dd>
              </div>
              <div>
                <dt>发布时间</dt>
                <dd>{{ paper.published_at ? formatDateTime(paper.published_at) : '未发布' }}</dd>
              </div>
              <div>
                <dt>截止时间</dt>
                <dd>{{ paper.due_at ? formatDateTime(paper.due_at) : '不设截止' }}</dd>
              </div>
            </dl>

            <div v-if="paper.banks?.length" class="meta-banks">
              <p class="meta-banks__label">来源题库</p>
              <div class="meta-banks__list">
                <span v-for="bank in paper.banks" :key="bank.id" class="meta-bank">{{ bank.name }}</span>
              </div>
            </div>
          </section>

          <p class="side-note">
            发布后学生会收到通知；撤回不删除已有作答，成绩与批改记录都会保留。
          </p>
        </aside>
      </div>
    </template>

    <AppModal
      v-model="actionOpen"
      :title="isPublished ? '撤回这份试卷？' : '发布这份试卷？'"
      :description="
        isPublished
          ? `《${paper?.title || ''}》撤回后学生不能再开始新作答，已提交的作答和成绩会保留。`
          : `《${paper?.title || ''}》发布后，学生会收到通知并可以在作业页作答。`
      "
      size="sm"
    >
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="actionOpen = false">取消</button>
        <button type="button" class="btn btn--ink btn--sm" :disabled="acting" @click="runAction">
          {{ acting ? '处理中…' : isPublished ? '确认撤回' : '确认发布' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.paper-page {
  padding-bottom: 96px;
}

.paper-page__withdraw {
  color: var(--color-danger);
}

/* ---------- 状态条 ---------- */
.paper-status {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 20px;
  padding: 14px 16px;
  border-radius: 16px;
  background: rgba(19, 26, 21, 0.03);
}

.paper-status.is-published {
  background: var(--color-lime-wash);
}

.paper-status.is-draft {
  background: #fdf8ec;
}

.paper-status.is-closed {
  background: rgba(19, 26, 21, 0.045);
}

.paper-status__icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border-radius: 9px;
  background: rgba(255, 255, 255, 0.7);
  color: var(--color-ink-2);
}

.paper-status.is-published .paper-status__icon {
  color: var(--color-lime-deep);
}

.paper-status.is-draft .paper-status__icon {
  color: #8a6200;
}

.paper-status__body {
  flex: 1;
  min-width: 0;
}

.paper-status__title {
  margin: 0;
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.paper-status__sub {
  margin: 3px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--color-ink-2);
}

.paper-status__badge {
  flex: none;
}

/* ---------- 布局 ---------- */
.paper-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 300px;
  align-items: start;
  gap: 20px;
}

.paper-main {
  min-width: 0;
}

.paper-side {
  position: sticky;
  top: 96px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* ---------- 试卷 ---------- */
.sheet {
  border-radius: 26px;
  background: rgba(255, 255, 255, 0.68);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
  overflow: hidden;
}

.sheet__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  padding: 24px 26px 18px;
}

.sheet__title {
  margin: 6px 0 0;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.025em;
}

.sheet__score {
  display: flex;
  align-items: baseline;
  gap: 5px;
  color: var(--color-ink-3);
  font-size: 10px;
}

.sheet__score b {
  font-size: 22px;
  font-weight: 650;
  color: var(--color-ink);
  letter-spacing: -0.03em;
}

.q-list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.q-item {
  padding: 22px 26px 24px;
  border-top: 1px solid var(--color-line-soft);
}

.q-item__head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.q-item__seq {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
}

.q-item__type {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  font-size: 10px;
  font-weight: 650;
  color: var(--color-lime-deep);
}

.q-item__score {
  font-size: 10px;
  color: var(--color-ink-3);
}

.q-item__tag {
  padding: 2px 8px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.05);
  font-size: 9.5px;
  color: var(--color-ink-2);
}

.q-item__tag--plain {
  background: transparent;
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  color: var(--color-ink-3);
}

.q-item__stem {
  margin: 13px 0 0;
  font-size: 14px;
  line-height: 1.75;
  color: var(--color-ink);
  white-space: pre-wrap;
}

/* ---------- 选项 ---------- */
.q-options {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.q-option {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 9px 12px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.025);
  box-shadow: inset 0 0 0 1px transparent;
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
  padding-top: 2px;
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--color-ink-2);
}

.q-option.is-right .q-option__text {
  color: var(--color-ink);
}

.q-option__mark {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  flex: none;
  border-radius: 50%;
  background: var(--color-lime-deep);
  color: var(--color-paper-2);
}

/* ---------- 答案 / 解析 ---------- */
.q-answer {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed var(--color-line-soft);
}

.q-answer__label {
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.q-answer__value {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-lime-deep);
}

.q-analysis {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-top: 10px;
  padding: 11px 13px;
  border-radius: 11px;
  background: rgba(19, 26, 21, 0.03);
}

.q-analysis__label {
  flex: none;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  padding-top: 3px;
}

.q-analysis__text {
  flex: 1;
  margin: 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-2);
  white-space: pre-wrap;
}

.sheet__empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 40px 20px;
  border-top: 1px solid var(--color-line-soft);
  font-size: 12px;
  color: var(--color-ink-3);
}

/* ---------- 侧栏 ---------- */
.side-card,
.meta-card {
  border-radius: 22px;
  padding: 20px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.side-card__title {
  margin: 10px 0 0;
  font-size: 16px;
  font-weight: 650;
  letter-spacing: -0.02em;
}

.side-card__sub {
  margin: 5px 0 0;
  font-size: 10.5px;
  line-height: 1.65;
  color: var(--color-ink-3);
}

.side-card__cta {
  width: 100%;
  margin-top: 14px;
  justify-content: space-between;
}

.meta-card__title {
  margin: 10px 0 12px;
  font-size: 14px;
  font-weight: 650;
  letter-spacing: -0.02em;
}

.meta-list {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
}

.meta-list > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 0;
  border-top: 1px solid var(--color-line-soft);
}

.meta-list dt {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.meta-list dd {
  margin: 0;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-ink);
  text-align: right;
}

.meta-banks {
  margin-top: 14px;
  padding-top: 13px;
  border-top: 1px solid var(--color-line-soft);
}

.meta-banks__label {
  margin: 0 0 8px;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
}

.meta-banks__list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.meta-bank {
  padding: 4px 9px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  font-size: 10px;
  font-weight: 550;
  color: var(--color-lime-deep);
}

.side-note {
  margin: 0;
  padding: 13px 15px;
  font-size: 10px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.paper-loading {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.state-card__actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

@media (max-width: 980px) {
  .paper-grid {
    grid-template-columns: 1fr;
  }

  .paper-side {
    position: static;
    flex-direction: row;
    flex-wrap: wrap;
  }

  .paper-side > * {
    flex: 1;
    min-width: 240px;
  }

  .side-note {
    flex-basis: 100%;
  }
}

@media (max-width: 640px) {
  .page-head {
    padding-bottom: 18px;
  }

  .paper-status {
    margin-bottom: 16px;
  }

  .sheet {
    border-radius: 20px;
  }

  .sheet__head {
    padding: 20px 18px 14px;
  }

  .q-item {
    padding: 20px 18px 22px;
  }

  .q-item__stem {
    font-size: 13.5px;
  }

  .q-option {
    padding: 8px 10px;
  }

  .paper-side {
    flex-direction: column;
  }
}
</style>
