<script setup lang="ts">
// 课程作业列表：数据源 GET /classes/{classId}/papers + GET /attempts/mine（不新增接口）。
// 分组：待完成 / 已提交 / 已批改；?paper= 命中时高亮并滚动定位到目标作业。
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import { papersApi } from '@/api/papers'
import { attemptsApi } from '@/api/attempts'
import { isApiError, toUserMessage } from '@/api/client'
import type { MyAttemptItem, PaperItem } from '@/api/contract'
import { ATTEMPT_STATUS_LABEL, formatDateTime } from '@/utils/format'
import { useToast } from '@/composables/useToast'

const props = withDefaults(
  defineProps<{
    classId: number
    /** 从通知跳转带入的作业 id，命中后高亮。 */
    highlightPaperId?: number | null
  }>(),
  { highlightPaperId: null },
)

const router = useRouter()
const toast = useToast()

const papers = ref<PaperItem[]>([])
const mine = ref<MyAttemptItem[]>([])
const loading = ref(true)
const errorText = ref('')
const startingId = ref<number | null>(null)
const itemEls = new Map<number, HTMLElement>()

function attemptFor(paperId: number): MyAttemptItem | undefined {
  return mine.value.find((item) => item.paper_id === paperId)
}

const homeworks = computed(() => papers.value.filter((paper) => paper.kind === 'homework'))

function bucketOf(paper: PaperItem): 'pending' | 'submitted' | 'graded' {
  const status = paper.my_attempt_status
  if (status === 'graded') return 'graded'
  if (status === 'submitted') return 'submitted'
  return 'pending'
}

const groups = computed(() => [
  { key: 'pending', title: '待完成', items: homeworks.value.filter((item) => bucketOf(item) === 'pending') },
  { key: 'submitted', title: '已提交', items: homeworks.value.filter((item) => bucketOf(item) === 'submitted') },
  { key: 'graded', title: '已批改', items: homeworks.value.filter((item) => bucketOf(item) === 'graded') },
])

function actionLabel(paper: PaperItem): string {
  if (startingId.value === paper.id) return '进入中…'
  const status = paper.my_attempt_status
  if (status === 'doing') return '继续作答'
  if (status === 'submitted' || status === 'graded') return '查看结果'
  return '开始作答'
}

/** 不依赖列表是否包含该 paper，直接按 id 发起或恢复作答。 */
async function openPaper(paper: PaperItem): Promise<void> {
  if (startingId.value !== null) return
  startingId.value = paper.id
  try {
    const attempt = await papersApi.startAttempt(paper.id)
    if (attempt.status === 'doing') {
      await router.push(`/student/attempts/${attempt.id}`)
    } else {
      await router.push(`/student/attempts/${attempt.id}/result`)
    }
  } catch (error) {
    if (isApiError(error) && error.code === 40910) {
      const attempt = attemptFor(paper.id)
      if (attempt) await router.push(`/student/attempts/${attempt.attempt_id}/result`)
      else toast.error(error.friendlyMessage)
    } else {
      toast.error(toUserMessage(error))
    }
  } finally {
    startingId.value = null
  }
}

function bindItem(el: unknown, paperId: number): void {
  if (el) itemEls.set(paperId, el as HTMLElement)
  else itemEls.delete(paperId)
}

function focusHighlight(): void {
  const id = props.highlightPaperId
  if (!id) return
  void nextTick(() => {
    const el = itemEls.get(id)
    if (!el) return
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
    el.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' })
  })
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const [paperResult, mineResult] = await Promise.all([
      papersApi.list(props.classId, { page: 1, page_size: 100 }),
      attemptsApi.mine({ page: 1, page_size: 100 }),
    ])
    papers.value = paperResult.list
    mine.value = mineResult.list
    focusHighlight()
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

watch(
  () => props.classId,
  () => void load(),
)

watch(
  () => props.highlightPaperId,
  () => focusHighlight(),
)

onMounted(load)

defineExpose({ reload: load })
</script>

<template>
  <div class="hw">
    <div v-if="errorText" class="notice notice--danger notice--with-action">
      <span>{{ errorText }}</span>
      <button class="btn btn--sm" type="button" @click="load">重试</button>
    </div>

    <div v-if="loading" class="hw__groups" aria-hidden="true">
      <div v-for="index in 3" :key="index" class="skeleton row-skeleton" />
      <div v-for="index in 3" :key="`b-${index}`" class="skeleton row-skeleton" />
    </div>

    <template v-else-if="!errorText">
      <EmptyState
        v-if="homeworks.length === 0"
        title="这门课程还没有作业"
        description="老师发布作业后会出现在这里，并同步到消息中心。"
      />
      <div v-else class="hw__groups">
        <section v-for="group in groups" :key="group.key" class="hw__group">
          <header class="hw__group-head">
            <h3>{{ group.title }}</h3>
            <span class="card__meta">{{ group.items.length }} 份</span>
          </header>
          <p v-if="group.items.length === 0" class="small muted hw__group-empty">暂无作业</p>
          <ul v-else class="hw__list">
            <li
              v-for="paper in group.items"
              :key="paper.id"
              :ref="(el) => bindItem(el, paper.id)"
              class="hw__item"
              :class="{ 'is-highlight': paper.id === highlightPaperId }"
            >
              <div class="hw__main">
                <strong>{{ paper.title }}</strong>
                <span class="hw__meta">
                  <span>截止 {{ paper.due_at ? formatDateTime(paper.due_at) : '未设置' }}</span>
                  <span>{{ paper.question_count }} 题</span>
                  <BaseBadge v-if="paper.my_attempt_status" :tone="paper.my_attempt_status === 'graded' ? 'lime' : 'amber'">
                    {{ ATTEMPT_STATUS_LABEL[paper.my_attempt_status] }}
                  </BaseBadge>
                  <BaseBadge v-else tone="plain">未开始</BaseBadge>
                </span>
              </div>
              <button
                class="btn btn--sm"
                type="button"
                :disabled="startingId === paper.id"
                @click="openPaper(paper)"
              >
                {{ actionLabel(paper) }}
              </button>
            </li>
          </ul>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.hw__groups {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.hw__group {
  display: flex;
  flex-direction: column;
  gap: 8px;
  /* 切换分组/加载完成时保持高度，避免整页跳动。 */
  min-height: 64px;
}

.hw__group-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.hw__group-head h3 {
  font-size: 13px;
  font-weight: 600;
}

.hw__group-empty {
  padding: 6px 2px;
}

.hw__list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.hw__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  transition:
    border-color var(--dur-fast) var(--ease-out),
    background var(--dur-fast) var(--ease-out);
}

.hw__item:hover {
  border-color: var(--line-strong);
  background: var(--surface-alt);
}

.hw__item.is-highlight {
  border-color: var(--lime);
  background: var(--lime-wash);
  box-shadow: inset 3px 0 0 var(--lime);
}

.hw__main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.hw__main strong {
  font-size: 13.5px;
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hw__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px 12px;
  color: var(--text-3);
  font-size: 12px;
}

@media (max-width: 640px) {
  .hw__item {
    flex-direction: column;
    align-items: stretch;
  }

  .hw__main strong {
    white-space: normal;
  }
}
</style>
