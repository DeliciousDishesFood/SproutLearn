<script setup lang="ts">
// 悬浮球入口：学生「小芽」56px / 教师 52px，移动端 48px；首次登录显示一次气泡。
import { computed, onMounted, ref } from 'vue'
import { X } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useAssistantStore } from '@/stores/assistant'
import AssistantCharacter from './AssistantCharacter.vue'

const auth = useAuthStore()
const store = useAssistantStore()
const showHint = ref(false)
const hintText = computed(() =>
  auth.isTeacher ? '查看本班学情 / 错题 / 成绩' : '有学习问题，问小芽',
)

onMounted(() => {
  showHint.value = !store.hintSeen
})

function open(): void {
  store.markHintSeen()
  showHint.value = false
  store.openPanel()
}

function dismissHint(): void {
  store.markHintSeen()
  showHint.value = false
}
</script>

<template>
  <div class="fab-wrap">
    <Transition name="fab-hint">
      <div v-if="showHint" class="fab-hint" role="status">
        <button type="button" class="fab-hint__text" @click="open">{{ hintText }}</button>
        <button type="button" class="fab-hint__close" aria-label="关闭提示" @click="dismissHint">
          <X :size="12" />
        </button>
      </div>
    </Transition>
    <button
      type="button"
      class="fab"
      :class="{ 'fab--teacher': auth.isTeacher }"
      :aria-label="auth.isTeacher ? '打开 AI 助教' : '打开小芽助手'"
      @click="open"
    >
      <span class="fab__halo" aria-hidden="true">
        <AssistantCharacter :tone="auth.isTeacher ? 'teacher' : 'student'" />
      </span>
    </button>
  </div>
</template>

<style scoped>
.fab-wrap {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: calc(var(--z-drawer) - 10);
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 8px;
}

.fab {
  position: relative;
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  cursor: pointer;
  filter: drop-shadow(0 10px 20px rgba(16, 24, 40, 0.18));
  transition: transform var(--dur-fast) var(--ease-out);
}

.fab--teacher {
  width: 52px;
  height: 52px;
}

.fab:hover {
  transform: translateY(-1px) scale(1.03);
}

.fab:active {
  transform: scale(0.96);
}

.fab:focus-visible {
  outline: var(--focus-ring);
  outline-offset: 3px;
}

/* 青柠渐变底：学生亮、教师深底 + 青柠描边（PRD §3.2）。 */
.fab__halo {
  display: block;
  width: 100%;
  height: 100%;
  padding: 7px;
  border-radius: 50%;
  background: linear-gradient(150deg, #c6f55a 0%, #9ae600 55%, #7cce00 100%);
}

.fab--teacher .fab__halo {
  background: var(--graphite);
  border: 1.5px solid var(--lime);
}

/* 脉冲只在静止态播放，reduced-motion 下关闭（PRD §3.1 / AC-58）。 */
.fab::after {
  content: '';
  position: absolute;
  inset: -2px;
  border-radius: 50%;
  box-shadow: 0 0 0 0 rgba(154, 230, 0, 0.4);
  animation: fab-pulse 2.8s ease-out infinite;
  pointer-events: none;
}

.fab-hint {
  display: flex;
  align-items: center;
  gap: 4px;
  max-width: 240px;
  padding: 6px 6px 6px 12px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  box-shadow: var(--card-shadow);
}

.fab-hint__text {
  padding: 0;
  border: none;
  background: transparent;
  color: var(--text);
  font: inherit;
  font-size: 12.5px;
  cursor: pointer;
  text-align: left;
}

.fab-hint__close {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--muted);
  cursor: pointer;
}

.fab-hint__close:hover {
  background: var(--surface-sunken);
}

.fab-hint-enter-active,
.fab-hint-leave-active {
  transition:
    opacity var(--dur-fast) var(--ease-out),
    transform var(--dur-fast) var(--ease-out);
}

.fab-hint-enter-from,
.fab-hint-leave-to {
  opacity: 0;
  transform: translateY(6px);
}

@keyframes fab-pulse {
  0% {
    box-shadow: 0 0 0 0 rgba(154, 230, 0, 0.42);
  }
  70% {
    box-shadow: 0 0 0 16px rgba(154, 230, 0, 0);
  }
  100% {
    box-shadow: 0 0 0 0 rgba(154, 230, 0, 0);
  }
}

@media (max-width: 980px) {
  .fab-wrap {
    right: 20px;
    bottom: 20px;
  }
}

@media (max-width: 640px) {
  .fab-wrap {
    right: 12px;
    bottom: calc(76px + env(safe-area-inset-bottom) + var(--assistant-fab-lift, 0px));
  }

  .fab,
  .fab--teacher {
    width: 48px;
    height: 48px;
  }

  .fab__halo {
    padding: 6px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .fab::after {
    animation: none;
  }

  .fab:hover,
  .fab:active {
    transform: none;
  }

  .fab-hint-enter-active,
  .fab-hint-leave-active {
    transition: none;
  }
}
</style>
