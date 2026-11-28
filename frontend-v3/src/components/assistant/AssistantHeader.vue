<script setup lang="ts">
// 面板头部：标题、角色徽标、班级（学生只读/教师下拉）、历史/新建/最小化/关闭。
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

function onTeacherClass(event: Event): void {
  const value = Number((event.target as HTMLSelectElement).value)
  if (Number.isFinite(value) && value > 0) store.setTeacherClass(value)
}

function goCourses(): void {
  store.closePanel()
  void router.push('/student/courses')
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
          <template v-if="auth.isTeacher">
            <select
              class="panel-head__select"
              aria-label="选择班级"
              :value="store.teacherClassId ?? ''"
              :disabled="store.teacherClasses.length === 0"
              @change="onTeacherClass"
            >
              <option v-if="store.teacherClasses.length === 0" value="">暂无可用班级</option>
              <option v-for="item in store.teacherClasses" :key="item.id" :value="item.id">
                {{ item.name }}
              </option>
            </select>
          </template>
          <template v-else>
            <span class="panel-head__class">{{ store.className }}</span>
            <button type="button" class="panel-head__link" @click="goCourses">切换课程</button>
          </template>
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
  font-size: 13.5px;
  font-weight: 650;
  color: var(--text);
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
  max-width: 140px;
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

.panel-head__select {
  max-width: 150px;
  height: 22px;
  padding: 0 4px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--surface);
  color: var(--text);
  font: inherit;
  font-size: 11px;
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
