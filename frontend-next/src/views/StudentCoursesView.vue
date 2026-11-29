<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { attemptsApi, classesApi } from '@/api'
import type { AttemptListItem, MyClassItem, PaperListItem } from '@/api/types'
import { session } from '@/lib/session'
import { uiStore } from '@/stores/ui'
import { toast } from '@/composables/useToast'
import { dueText, dueUrgent, paperKindLabel } from '@/lib/format'

const router = useRouter()

const loading = ref(true)
const errorText = ref('')
const classes = ref<MyClassItem[]>([])
const papers = ref<PaperListItem[]>([])
const attempts = ref<AttemptListItem[]>([])
const switching = ref<number | null>(null)

const activeClass = computed(
  () =>
    classes.value.find((item) => item.is_active) ??
    classes.value.find((item) => item.class_id === session.activeClassId.value) ??
    null,
)

const otherClasses = computed(() =>
  classes.value.filter((item) => item.class_id !== activeClass.value?.class_id),
)

const pendingPapers = computed(() =>
  papers.value
    .filter((paper) => paper.status === 'published' && !paper.expired)
    .filter((paper) => paper.my_attempt_status !== 'submitted')
    .sort((a, b) => {
      const left = a.due_at_utc ?? a.due_at ?? '9999'
      const right = b.due_at_utc ?? b.due_at ?? '9999'
      return left.localeCompare(right)
    }),
)

const submittedCount = computed(() => {
  const ids = new Set(papers.value.map((paper) => paper.id))
  return attempts.value.filter(
    (item) => item.status === 'submitted' && (!ids.size || ids.has(item.paper_id)),
  ).length
})

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不是当前激活班，请先切换班级'
  if (code === 40305 || code === 40916) return '还没有可用的班级，请先加入班级'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const mine = await classesApi.mine()
    classes.value = mine.list ?? []
    const active =
      classes.value.find((item) => item.is_active) ??
      classes.value.find((item) => item.class_id === session.activeClassId.value) ??
      null

    if (!active) {
      papers.value = []
      attempts.value = []
      return
    }

    const [paperResult, attemptResult] = await Promise.allSettled([
      classesApi.papers(active.class_id, 100),
      attemptsApi.mine({ page: 1, page_size: 50 }),
    ])
    papers.value = paperResult.status === 'fulfilled' ? (paperResult.value.list ?? []) : []
    attempts.value = attemptResult.status === 'fulfilled' ? (attemptResult.value.list ?? []) : []
  } catch (cause) {
    errorText.value = messageOf(cause, '课程加载失败')
  } finally {
    loading.value = false
  }
}

async function switchTo(classId: number): Promise<void> {
  if (switching.value !== null) return
  switching.value = classId
  try {
    await session.ensureActiveClass(classId)
    await uiStore.loadClasses(true)
    toast.success('已切换当前课程')
    await router.push(`/student/courses/${classId}`)
  } catch (cause) {
    const code = (cause as { code?: number })?.code
    if (code === 40305) toast.error('班级已归档，无法切换')
    else if (code === 40916) toast.error('尚未加入这门课程')
    else toast.error(messageOf(cause, '切换失败，请稍后重试'))
  } finally {
    switching.value = null
  }
}

function progressLabel(item: MyClassItem): string {
  return item.is_active ? '正在学习' : '已加入 · 未激活'
}

function pendingMeta(paper: PaperListItem): string {
  return `${paperKindLabel(paper.kind)} · ${paper.question_count} 题 · ${paper.total_score} 分`
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page courses">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">ACADEMIC · 我的课程</p>
        <h1 class="page-title">
          <template v-if="loading">正在整理你的课程…</template>
          <template v-else-if="errorText">课程暂时没有加载出来。</template>
          <template v-else-if="classes.length">你在 {{ classes.length }} 门课里学习。</template>
          <template v-else>还没有课程，先从入班开始。</template>
        </h1>
        <p class="page-sub">
          当前激活的课程决定作业、成绩和助手上下文。切换课程后，工作台与作业会一起更新。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink to="/student/join" class="btn btn--ghost">
          <Icon name="plus" :size="15" />
          加入班级
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="courses__skeleton" aria-label="课程加载中">
      <div v-for="index in 2" :key="index" class="courses__sk-card">
        <span class="sk-line" style="width: 34%" />
        <span class="sk-line" style="width: 62%; height: 22px" />
        <span class="sk-line" style="width: 48%" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">课程没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <div v-else-if="!classes.length" class="state-card">
      <span class="state-card__icon"><Icon name="book" :size="19" /></span>
      <p class="state-card__title">还没有加入任何课程</p>
      <p class="state-card__sub">用老师给的 6 位邀请码入班，入班后作业和课程资料会出现在这里。</p>
      <RouterLink to="/student/join" class="btn btn--ink btn--sm">
        加入班级
        <Icon name="arrowRight" :size="14" />
      </RouterLink>
    </div>

    <template v-else>
      <section v-if="activeClass" class="current reveal" style="--i: 1" aria-labelledby="current-title">
        <div class="current__head">
          <p class="current__badge">
            <span class="dot" />
            CURRENT · 当前学习
          </p>
          <span class="current__roster mono">学号 {{ activeClass.roster_no || '—' }}</span>
        </div>

        <div class="current__body">
          <div class="current__main">
            <p class="current__class">{{ activeClass.class_name || '未命名班级' }}</p>
            <h2 id="current-title" class="current__course">
              {{ activeClass.course_name || activeClass.class_name || '课程' }}
            </h2>
            <p class="current__teacher">
              <Icon name="user" :size="13" />
              {{ activeClass.teacher_name || '任课教师' }}
            </p>

            <div class="current__stats">
              <div class="current__stat">
                <span class="current__stat-value mono">{{ pendingPapers.length }}</span>
                <span class="current__stat-label">待完成</span>
              </div>
              <div class="current__stat">
                <span class="current__stat-value mono">{{ submittedCount }}</span>
                <span class="current__stat-label">已提交</span>
              </div>
              <div class="current__stat">
                <span class="current__stat-value mono">{{ papers.length }}</span>
                <span class="current__stat-label">全部作业</span>
              </div>
            </div>

            <RouterLink :to="`/student/courses/${activeClass.class_id}`" class="btn current__cta">
              进入课程
              <Icon name="arrowRight" :size="15" />
            </RouterLink>
          </div>

          <div class="current__side">
            <p class="current__side-label">接下来要交</p>
            <ol v-if="pendingPapers.length" class="current__list">
              <li v-for="paper in pendingPapers.slice(0, 3)" :key="paper.id">
                <RouterLink
                  :to="`/student/courses/${activeClass.class_id}/homework?paper=${paper.id}`"
                  class="current__row"
                >
                  <span class="current__row-main">
                    <span class="current__row-title">{{ paper.title }}</span>
                    <span class="current__row-meta">{{ pendingMeta(paper) }}</span>
                  </span>
                  <span class="current__row-due" :class="{ 'is-urgent': dueUrgent(paper.due_at_utc) }">
                    {{ dueText(paper.due_at_utc) }}
                  </span>
                </RouterLink>
              </li>
            </ol>
            <p v-else class="current__empty">
              {{ papers.length ? '这门课的作业都交了，去课程里看看复盘。' : '这门课还没有发布作业。' }}
            </p>
          </div>
        </div>
        <span class="current__index" aria-hidden="true">01</span>
      </section>

      <section v-if="otherClasses.length" class="others reveal" style="--i: 2">
        <div class="others__head">
          <p class="eyebrow">ALSO ENROLLED · 其他课程</p>
          <p class="others__hint">切换后才会加载这门课的作业与成绩。</p>
        </div>

        <div class="others__grid">
          <article v-for="item in otherClasses" :key="item.class_id" class="other">
            <div class="other__top">
              <span class="tone tone--plain">{{ progressLabel(item) }}</span>
              <span class="other__no mono">{{ item.roster_no || '—' }}</span>
            </div>
            <h3 class="other__course">{{ item.course_name || item.class_name || '课程' }}</h3>
            <p class="other__class">{{ item.class_name || '未命名班级' }}</p>
            <p class="other__teacher">
              <Icon name="user" :size="12" />
              {{ item.teacher_name || '任课教师' }}
            </p>
            <button
              type="button"
              class="btn btn--ghost btn--sm other__btn"
              :disabled="switching !== null"
              :aria-busy="switching === item.class_id || undefined"
              @click="switchTo(item.class_id)"
            >
              {{ switching === item.class_id ? '正在切换…' : '切换到此课程' }}
              <Icon name="arrowRight" :size="13" />
            </button>
          </article>
        </div>
      </section>

      <p class="courses__note reveal" style="--i: 3">
        <span class="dot" />
        课程来自 /me/classes 的真实入班记录；作业与提交数只统计当前激活班。切换课程会调用一次 activate，刷新后即为新班数据。
      </p>
    </template>
  </div>
</template>

<style scoped>
.courses {
  padding-bottom: 96px;
}

/* ---------- 当前课程 ---------- */
.current {
  position: relative;
  overflow: hidden;
  border-radius: 30px;
  padding: 28px 30px 30px;
  color: #eef5f0;
  background:
    radial-gradient(120% 140% at 100% 0%, rgba(154, 230, 0, 0.2), transparent 52%),
    linear-gradient(150deg, #111a14 0%, #18241c 55%, #131c16 100%);
  box-shadow: 0 34px 70px -50px rgba(10, 22, 14, 0.7);
}

.current__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.current__badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.18em;
  color: rgba(238, 245, 240, 0.55);
}

.current__badge .dot {
  background: var(--color-lime);
  box-shadow: 0 0 0 4px rgba(154, 230, 0, 0.16);
}

.current__roster {
  font-size: 11.5px;
  color: rgba(238, 245, 240, 0.42);
}

.current__body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 0.92fr);
  gap: 40px;
  padding-top: 26px;
}

.current__class {
  margin: 0;
  font-size: 12px;
  font-weight: 550;
  letter-spacing: 0.04em;
  color: rgba(238, 245, 240, 0.5);
}

.current__course {
  margin: 8px 0 0;
  font-size: clamp(28px, 3.2vw, 40px);
  font-weight: 650;
  line-height: 1.12;
  letter-spacing: -0.045em;
}

.current__teacher {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 12px 0 0;
  font-size: 12.5px;
  color: rgba(238, 245, 240, 0.55);
}

.current__stats {
  display: flex;
  gap: 34px;
  margin-top: 26px;
}

.current__stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.current__stat-value {
  font-size: 26px;
  font-weight: 600;
  line-height: 1;
  color: var(--color-lime);
}

.current__stat-label {
  font-size: 11px;
  color: rgba(238, 245, 240, 0.45);
}

.current__cta {
  margin-top: 26px;
  background: var(--color-lime);
  color: #16200a;
}

.current__cta:hover {
  background: var(--color-lime-hi);
  transform: translateY(-1px);
}

.current__side {
  border-left: 1px solid rgba(238, 245, 240, 0.1);
  padding-left: 34px;
}

.current__side-label {
  margin: 0 0 14px;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: rgba(238, 245, 240, 0.42);
}

.current__list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.current__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 0;
  border-bottom: 1px solid rgba(238, 245, 240, 0.08);
  transition: opacity var(--dur);
}

.current__row:hover {
  opacity: 0.82;
}

.current__row-main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.current__row-title {
  overflow: hidden;
  font-size: 13.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.current__row-meta {
  font-size: 11px;
  color: rgba(238, 245, 240, 0.42);
}

.current__row-due {
  flex: none;
  font-size: 11.5px;
  font-weight: 550;
  color: rgba(238, 245, 240, 0.55);
}

.current__row-due.is-urgent {
  color: #e6c35a;
}

.current__empty {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: rgba(238, 245, 240, 0.45);
}

.current__index {
  position: absolute;
  right: 26px;
  bottom: 6px;
  font-size: 84px;
  font-weight: 650;
  letter-spacing: -0.06em;
  color: rgba(238, 245, 240, 0.04);
  pointer-events: none;
}

/* ---------- 其他课程 ---------- */
.others {
  margin-top: 42px;
}

.others__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 20px;
  margin-bottom: 16px;
}

.others__hint {
  margin: 0;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.others__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 16px;
}

.other {
  display: flex;
  flex-direction: column;
  border-radius: 22px;
  padding: 20px 22px 22px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
  transition:
    transform var(--dur) var(--ease-out),
    box-shadow var(--dur);
}

.other:hover {
  transform: translateY(-2px);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line),
    var(--shadow-card);
}

.other__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.other__no {
  font-size: 11px;
  color: var(--color-ink-3);
}

.other__course {
  margin: 18px 0 0;
  font-size: 18px;
  font-weight: 650;
  letter-spacing: -0.025em;
  line-height: 1.3;
}

.other__class {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--color-ink-2);
}

.other__teacher {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 8px 0 0;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.other__btn {
  margin-top: 20px;
  align-self: flex-start;
}

/* ---------- 骨架 / 说明 ---------- */
.courses__skeleton {
  display: grid;
  gap: 16px;
}

.courses__sk-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
  border-radius: 26px;
  padding: 30px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.courses__note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin: 34px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.courses__note .dot {
  margin-top: 7px;
  color: var(--color-lime-deep);
}

@media (max-width: 900px) {
  .current__body {
    grid-template-columns: 1fr;
    gap: 26px;
  }

  .current__side {
    border-left: 0;
    border-top: 1px solid rgba(238, 245, 240, 0.1);
    padding: 24px 0 0;
  }
}

@media (max-width: 720px) {
  .current {
    border-radius: 24px;
    padding: 22px 20px 24px;
  }

  .current__stats {
    gap: 26px;
  }

  .current__index {
    display: none;
  }

  .others__head {
    flex-direction: column;
    gap: 6px;
  }

  .others__grid {
    grid-template-columns: 1fr;
  }
}
</style>
