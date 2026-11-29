<script setup lang="ts">
// 面板头部：学生/教师同一套布局与字号，仅文案与角色标识（头像底色）不同。
// 班级不再用下拉：始终作用于「当前课程」，切换跳课程页（任务包 42 B 段红线）。
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { History, Minus, SquarePen, X } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useAssistantStore } from '@/stores/assistant'
import AssistantCharacter from './AssistantCharacter.vue'

const auth = useAuthStore()
const store = useAssistantStore()
const router = useRouter()

const title = computed(() => (auth.isTeacher ? 'AI 助教 · 班级助手' : '小芽 · 学习助手'))
const panelLabel = computed(() => (auth.isTeacher ? 'AI 助教' : '小芽助手'))
const courseText = computed(() => (store.classId === null ? '先选择课程' : `当前课程：${store.className}`))

function goCourses(): void {
  store.closePanel()
  void router.push(auth.isTeacher ? '/teacher/classes' : '/student/courses')
}
</script>

<template>
  <header class="panel-head">
    <div class="panel-head__id">
      <span class="panel-head__avatar" :class="{ 'is-teacher': auth.isTeacher }" aria-hidden="true">
        <AssistantCharacter :tone="auth.isTeacher ? 'teacher' : 'student'" />
      </span>
      <span class="panel-head__meta">
        <strong class="panel-head__title">{{ title }}</strong>
        <span class="panel-head__sub">
          <span class="panel-head__badge">{{ auth.isTeacher ? '教师' : '学生' }}</span>
          <span
            class="panel-head__class"
            :class="{ 'is-empty': store.classId === null }"
            :title="courseText"
          >
            {{ courseText }}
          </span>
          <button
            v-if="store.classId !== null"
            type="button"
            class="panel-head__link"
            @click="goCourses"
          >
            切换
          </button>
        </span>
      </span>
    </div>

    <div class="panel-head__actions">
      <button type="button" class="head-btn" aria-label="历史会话" title="历史会话" @click="store.view = 'history'">
        <History :size="16" />
      </button>
      <button type="button" class="head-btn" aria-label="新建会话" title="新建会话" @click="store.createSession()">
        <SquarePen :size="16" />
      </button>
      <button type="button" class="head-btn" aria-label="最小化助手" title="最小化" @click="store.closePanel()">
        <Minus :size="16" />
      </button>
      <button
        type="button"
        class="head-btn"
        :aria-label="`关闭${panelLabel}`"
        title="关闭"
        @click="store.closePanel()"
      >
        <X :size="16" />
      </button>
    </div>
  </header>
</template>

<style scoped>
.panel-head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  height: 56px;
  padding: 0 10px 0 14px;
  border-bottom: 1px solid var(--line-soft);
}

.panel-head__id {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.panel-head__avatar {
  display: block;
  flex: 0 0 auto;
  width: 28px;
  height: 28px;
  padding: 3px;
  border-radius: 50%;
  background: linear-gradient(150deg, #c6f55a, #7cce00);
}

.panel-head__avatar.is-teacher {
  background: var(--graphite);
  border: 1px solid var(--lime);
}

.panel-head__meta {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.panel-head__title {
  overflow: hidden;
  font-size: 13.5px;
  font-weight: 650;
  color: var(--text);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.panel-head__sub {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 11px;
  color: var(--text-3);
}

.panel-head__badge {
  flex: 0 0 auto;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--lime-wash);
  color: var(--lime-text);
  font-size: 10.5px;
  line-height: 16px;
}

.panel-head__class {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 150px;
}

.panel-head__class.is-empty {
  color: var(--danger);
}

.panel-head__link {
  flex: 0 0 auto;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--lime-text);
  font: inherit;
  font-size: 11px;
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.panel-head__link:focus-visible {
  outline: var(--focus-ring);
  outline-offset: 2px;
}

.panel-head__actions {
  display: flex;
  align-items: center;
  gap: 2px;
  flex: 0 0 auto;
}

.head-btn {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
  transition: background var(--dur-fast) var(--ease-out), color var(--dur-fast) var(--ease-out);
}

.head-btn:hover {
  background: var(--surface-sunken);
  color: var(--text);
}

.head-btn:focus-visible {
  outline: var(--focus-ring);
  outline-offset: 1px;
}

@media (max-width: 640px) {
  .panel-head {
    height: auto;
    min-height: 56px;
    padding-top: max(8px, env(safe-area-inset-top));
    padding-bottom: 8px;
  }

  .head-btn {
    width: 44px;
    height: 44px;
  }
}
</style>
