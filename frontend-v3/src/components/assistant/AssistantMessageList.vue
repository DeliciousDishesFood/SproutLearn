<script setup lang="ts">
// 消息列表：空态快捷问题、自动滚底（上滚后不强制拉回）、朗读节流。
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowDown } from 'lucide-vue-next'
import BaseButton from '@/components/ui/BaseButton.vue'
import { useAuthStore } from '@/stores/auth'
import { useAssistantStore } from '@/stores/assistant'
import AssistantMessage from './AssistantMessage.vue'

const auth = useAuthStore()
const store = useAssistantStore()
const router = useRouter()

const listRef = ref<HTMLElement | null>(null)
const atBottom = ref(true)
const showJump = ref(false)
const announce = ref('')
let announceTimer: number | null = null

const messages = computed(() => store.activeSession?.messages ?? [])
const empty = computed(() => messages.value.length === 0)
const noClass = computed(() => store.classId === null)

const quickQuestions = computed(() =>
  auth.isTeacher
    ? [
        '本班最近学情如何？',
        '哪些知识点错得最多？',
        '这次考试班级成绩如何？',
        '怎么创建一门课程？',
        '怎么给学生布置作业？',
        '在知识库里找…',
      ]
    : ['我最近学得怎么样？', '我有哪些错题？', '这周有什么作业？', '帮我讲讲这个知识点'],
)

const emptyText = computed(() =>
  auth.isTeacher
    ? '我可以汇总本班学情、错题、作业、成绩，也能回答平台怎么用；不会修改任何数据。'
    : '我是小芽，可以帮你查自己的学情、错题、作业、成绩，也能从课程资料里找答案。',
)

/** 没有当前课程时只给「去选课」的出口，不在面板里放下拉。 */
const noCourseText = computed(() =>
  auth.isTeacher ? '先选择课程，我才能汇总这个班的情况。' : '先加入课程，我才能看到你的学习数据。',
)

const noCourseAction = computed(() => {
  if (!auth.isTeacher) return '去选课'
  return store.teacherClasses.length ? '去选择课程' : '去创建课程'
})

function goCourses(): void {
  store.closePanel()
  void router.push(auth.isTeacher ? '/teacher/classes' : '/student/courses')
}

function scrollToBottom(): void {
  const el = listRef.value
  if (el) el.scrollTop = el.scrollHeight
}

function onScroll(): void {
  const el = listRef.value
  if (!el) return
  const gap = el.scrollHeight - el.scrollTop - el.clientHeight
  atBottom.value = gap < 24
  showJump.value = gap > 80
}

function sendQuick(text: string): void {
  void store.send(text)
}

watch(
  () => {
    const list = messages.value
    const last = list[list.length - 1]
    return `${list.length}:${last?.content.length ?? 0}:${store.roundStatus}`
  },
  () => {
    if (atBottom.value) void nextTick(scrollToBottom)
  },
)

// 流式追加按段落节流播报，避免逐字朗读（PRD §3.7）。
watch(
  () => {
    const list = messages.value
    const last = list[list.length - 1]
    return last?.role === 'assistant' ? last.content : ''
  },
  (content) => {
    if (!store.busy || announceTimer !== null) return
    announceTimer = window.setTimeout(() => {
      announceTimer = null
      const paragraphs = content.split(/\n{2,}/).map((item) => item.trim()).filter(Boolean)
      announce.value = (paragraphs[paragraphs.length - 1] ?? '').slice(0, 200)
    }, 800)
  },
)

onBeforeUnmount(() => {
  if (announceTimer !== null) window.clearTimeout(announceTimer)
})
</script>

<template>
  <div class="list-wrap">
    <div ref="listRef" class="list" role="log" aria-live="off" @scroll.passive="onScroll">
      <div v-if="empty" class="empty">
        <template v-if="noClass">
          <p class="empty__text">{{ noCourseText }}</p>
          <BaseButton variant="primary" size="sm" @click="goCourses">{{ noCourseAction }}</BaseButton>
        </template>
        <template v-else>
          <p class="empty__text">{{ emptyText }}</p>
          <div class="empty__chips">
            <button
              v-for="question in quickQuestions"
              :key="question"
              type="button"
              class="quick"
              @click="sendQuick(question)"
            >
              {{ question }}
            </button>
          </div>
        </template>
      </div>

      <template v-else>
        <AssistantMessage
          v-for="(message, index) in messages"
          :key="`${index}-${message.createdAt}`"
          :message="message"
          :index="index"
          :is-last="index === messages.length - 1"
        />
      </template>
    </div>

    <button v-if="showJump" type="button" class="jump" @click="scrollToBottom">
      <ArrowDown :size="13" aria-hidden="true" />
      回到底部
    </button>

    <p class="sr-only" aria-live="polite">{{ announce }}</p>
  </div>
</template>

<style scoped>
.list-wrap {
  position: relative;
  display: flex;
  flex: 1 1 auto;
  min-height: 0;
}

.list {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 10px;
  min-height: 0;
  padding: 12px 16px 14px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 14px;
  margin: auto 0;
  padding: 8px 0;
}

.empty__text {
  align-self: stretch;
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.7;
}

.empty__chips {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  align-self: stretch;
}

.quick {
  min-height: 44px;
  padding: 8px 10px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-alt);
  color: var(--text);
  font: inherit;
  font-size: 12px;
  line-height: 1.45;
  text-align: left;
  cursor: pointer;
}

.quick:hover {
  border-color: var(--lime-line);
  background: var(--lime-wash);
}

.jump {
  position: absolute;
  left: 50%;
  bottom: 8px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 32px;
  padding: 0 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  box-shadow: var(--card-shadow);
  color: var(--muted);
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
  transform: translateX(-50%);
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  margin: -1px;
  padding: 0;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
  border: 0;
}
</style>
