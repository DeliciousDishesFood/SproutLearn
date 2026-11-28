<script setup lang="ts">
// 会话列表：桌面为面板内弹出层，移动端为面板内全屏子页（PRD §3.5）。
import { computed } from 'vue'
import { Plus, Trash2, X } from 'lucide-vue-next'
import { useAssistantStore } from '@/stores/assistant'

const emit = defineEmits<{ (event: 'request-clear-all'): void }>()

const store = useAssistantStore()
const sessions = computed(() => store.sortedSessions)

function formatTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ''
  const diff = Date.now() - date.getTime()
  if (diff < 60_000) return '刚刚'
  if (diff < 3_600_000) return `${Math.floor(diff / 60_000)} 分钟前`
  if (diff < 86_400_000) return `${Math.floor(diff / 3_600_000)} 小时前`
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日`
}

function titleOf(title: string): string {
  return title || '新会话'
}

function startNew(): void {
  store.createSession()
  store.view = 'chat'
}
</script>

<template>
  <section class="drawer" aria-label="历史会话">
    <header class="drawer__head">
      <strong>历史会话</strong>
      <button type="button" class="drawer__close" aria-label="关闭历史会话" @click="store.view = 'chat'">
        <X :size="16" />
      </button>
    </header>

    <div class="drawer__list">
      <p v-if="sessions.length === 0" class="drawer__empty">还没有会话，问小芽一个问题开始吧。</p>
      <div
        v-for="session in sessions"
        :key="session.id"
        class="session"
        :class="{ 'is-active': session.id === store.activeId }"
      >
        <button type="button" class="session__main" @click="store.switchSession(session.id)">
          <span class="session__title">{{ titleOf(session.title) }}</span>
          <span class="session__meta">
            <span>{{ session.className || (session.role === 'teacher' ? '未记录班级' : '未记录课程') }}</span>
            <span aria-hidden="true">·</span>
            <span>{{ session.messages.length }} 条</span>
            <span aria-hidden="true">·</span>
            <span>{{ formatTime(session.updatedAt) }}</span>
          </span>
        </button>
        <button
          type="button"
          class="session__del"
          aria-label="删除该会话"
          @click="store.deleteSession(session.id)"
        >
          <Trash2 :size="14" />
        </button>
      </div>
    </div>

    <footer class="drawer__foot">
      <button type="button" class="btn btn--sm" @click="startNew">
        <Plus :size="14" aria-hidden="true" />
        新建会话
      </button>
      <button type="button" class="btn btn--sm btn--ghost" @click="emit('request-clear-all')">清空全部</button>
    </footer>
  </section>
</template>

<style scoped>
.drawer {
  position: absolute;
  inset: 56px 0 0;
  z-index: 2;
  display: flex;
  flex-direction: column;
  background: var(--surface);
}

.drawer__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px 6px 16px;
  font-size: 13px;
  color: var(--text);
}

.drawer__close {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}

.drawer__close:hover {
  background: var(--surface-sunken);
}

.drawer__list {
  flex: 1 1 auto;
  min-height: 0;
  padding: 4px 10px 8px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.drawer__empty {
  margin: 24px 8px;
  color: var(--text-3);
  font-size: 12px;
  text-align: center;
}

.session {
  display: flex;
  align-items: center;
  gap: 4px;
  border: 1px solid transparent;
  border-radius: 12px;
}

.session + .session {
  margin-top: 2px;
}

.session.is-active {
  border-color: var(--lime-line);
  background: var(--lime-wash);
}

.session__main {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
  min-height: 48px;
  padding: 7px 10px;
  border: none;
  background: transparent;
  color: var(--text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.session__title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12.5px;
  font-weight: 600;
}

.session__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  color: var(--text-3);
  font-size: 10.5px;
}

.session__del {
  display: grid;
  place-items: center;
  flex: 0 0 auto;
  width: 36px;
  height: 36px;
  margin-right: 4px;
  padding: 0;
  border: none;
  border-radius: 9px;
  background: transparent;
  color: var(--tertiary);
  cursor: pointer;
}

.session__del:hover {
  background: var(--danger-soft);
  color: var(--danger);
}

.drawer__foot {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  padding: 8px 12px max(10px, env(safe-area-inset-bottom));
  border-top: 1px solid var(--line-soft);
}

@media (max-width: 640px) {
  .drawer {
    inset: 0;
    padding-top: max(8px, env(safe-area-inset-top));
    z-index: 3;
  }
}
</style>
