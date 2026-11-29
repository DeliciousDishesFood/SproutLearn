<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import Icon from './Icon.vue'
import AssistantDock from './AssistantDock.vue'

const props = withDefaults(
  defineProps<{
    classId?: number | null
    /** 只在教师工作台展示一次引导气泡。 */
    showGuide?: boolean
  }>(),
  { classId: null, showGuide: false },
)

const GUIDE_KEY = 'sproutlearn.next.teacherAssistantGuideSeen'

const open = ref(false)
const guideOpen = ref(false)
const canUse = computed(() => Boolean(props.classId))

function guideSeen(): boolean {
  try {
    return localStorage.getItem(GUIDE_KEY) === '1'
  } catch {
    return true
  }
}

function markGuideSeen(): void {
  try {
    localStorage.setItem(GUIDE_KEY, '1')
  } catch {
    // localStorage 不可用时宁可不显示引导，也不打断助手。
  }
  guideOpen.value = false
}

function maybeShowGuide(): void {
  if (!props.showGuide || !canUse.value || guideSeen()) {
    guideOpen.value = false
    return
  }
  guideOpen.value = true
}

function openPanel(): void {
  if (!canUse.value) return
  markGuideSeen()
  open.value = true
  void nextTick(() => {
    document.querySelector<HTMLInputElement>('.ta-panel input')?.focus()
  })
}

function closePanel(): void {
  open.value = false
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && open.value) {
    event.preventDefault()
    closePanel()
  }
}

watch(
  () => [props.showGuide, props.classId] as const,
  () => maybeShowGuide(),
)

onMounted(() => {
  maybeShowGuide()
  window.addEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <button
    v-if="canUse"
    class="ta-fab"
    type="button"
    aria-label="打开小芽教学助手"
    title="问小芽"
    @click="openPanel"
  >
    <Icon name="message" :size="21" />
    <span class="ta-fab__dot" aria-hidden="true" />
  </button>

  <div v-if="guideOpen && canUse" class="ta-guide" role="status">
    <span class="ta-guide__orb"><Icon name="sparkle" :size="14" /></span>
    <div class="ta-guide__main">
      <b>问问我这个班</b>
      <p>学情、薄弱点、作业情况，我都能查。</p>
    </div>
    <div class="ta-guide__actions">
      <button type="button" class="ta-guide__ask" @click="openPanel">问问小芽</button>
      <button
        type="button"
        class="ta-guide__close"
        aria-label="不再提示"
        title="不再提示"
        @click="markGuideSeen"
      >
        <Icon name="close" :size="13" />
      </button>
    </div>
  </div>

  <Teleport to="body">
    <Transition name="ta">
      <div v-if="open && canUse" class="ta-layer">
        <div class="ta-backdrop" @click="closePanel" />
        <section class="ta-panel" role="dialog" aria-modal="true" aria-label="小芽教学助手">
          <AssistantDock
            role="teacher"
            :class-id="classId"
            context="班级学情"
            @close="closePanel"
          />
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.ta-fab {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 46;
  display: grid;
  place-items: center;
  width: 56px;
  height: 56px;
  border: 0;
  border-radius: 50%;
  background: var(--color-ink);
  color: var(--color-paper-2);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.08),
    0 14px 32px -14px rgba(16, 19, 15, 0.62);
  transition:
    transform var(--dur) var(--ease-out),
    background var(--dur);
}

.ta-fab:hover {
  transform: translateY(-2px);
  background: #1f2b20;
}

.ta-fab__dot {
  position: absolute;
  top: 13px;
  right: 13px;
  width: 7px;
  height: 7px;
  border: 1.5px solid var(--color-ink);
  border-radius: 50%;
  background: var(--color-lime);
}

.ta-guide {
  position: fixed;
  right: 92px;
  bottom: 26px;
  z-index: 45;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  width: min(320px, calc(100vw - 40px));
  padding: 13px 14px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.94);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    0 22px 48px -28px rgba(24, 36, 27, 0.5);
  animation: ta-guide-in 420ms var(--ease-out) both;
}

@keyframes ta-guide-in {
  from {
    opacity: 0;
    transform: translateY(8px) scale(0.98);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.ta-guide__orb {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border-radius: 9px;
  background: var(--color-lime);
  color: #1a2500;
}

.ta-guide__main {
  min-width: 0;
}

.ta-guide__main b {
  font-size: 12px;
  font-weight: 650;
  color: var(--color-ink);
}

.ta-guide__main p {
  margin: 3px 0 0;
  font-size: 10.5px;
  line-height: 1.5;
  color: var(--color-ink-3);
}

.ta-guide__actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-left: auto;
}

.ta-guide__ask {
  height: 26px;
  padding: 0 10px;
  border: 0;
  border-radius: 999px;
  background: var(--color-ink);
  color: #f2f8f3;
  font-size: 10px;
  font-weight: 600;
  white-space: nowrap;
}

.ta-guide__close {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--color-ink-3);
}

.ta-guide__close:hover {
  background: rgba(19, 26, 21, 0.06);
}

.ta-layer {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: flex;
  justify-content: flex-end;
  padding: 24px;
}

.ta-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(22, 32, 42, 0.24);
  backdrop-filter: blur(3px) saturate(0.98);
  -webkit-backdrop-filter: blur(3px) saturate(0.98);
}

.ta-panel {
  position: relative;
  width: min(404px, 100%);
  height: 100%;
  display: flex;
  flex-direction: column;
  pointer-events: auto;
}

.ta-panel :deep(.dock) {
  height: 100%;
  min-height: 0;
  /* 面板浮在页面之上，用不透明底色保证聊天正文可读，不被背景内容干扰。 */
  background: linear-gradient(165deg, #ffffff, #f7faf8);
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
}

.ta-panel :deep(.dock__close) {
  display: grid;
}

.ta-enter-active,
.ta-leave-active {
  transition: opacity 240ms var(--ease-out);
}

.ta-enter-active .ta-panel,
.ta-leave-active .ta-panel {
  transition: transform 300ms var(--ease-out);
}

.ta-enter-from,
.ta-leave-to {
  opacity: 0;
}

.ta-enter-from .ta-panel,
.ta-leave-to .ta-panel {
  transform: translateX(24px) scale(0.99);
}

@media (max-width: 900px) {
  .ta-fab {
    right: 16px;
    bottom: calc(82px + env(safe-area-inset-bottom));
    width: 52px;
    height: 52px;
  }

  .ta-guide {
    right: 16px;
    bottom: calc(146px + env(safe-area-inset-bottom));
  }

  .ta-layer {
    align-items: flex-end;
    padding: 0;
  }

  .ta-panel {
    width: 100%;
    height: min(88dvh, 760px);
  }

  .ta-panel :deep(.dock) {
    border-radius: 28px 28px 0 0;
  }

  .ta-enter-from .ta-panel,
  .ta-leave-to .ta-panel {
    transform: translateY(34px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ta-guide,
  .ta-enter-active,
  .ta-leave-active,
  .ta-enter-active .ta-panel,
  .ta-leave-active .ta-panel {
    animation: none;
    transition: none;
  }
}
</style>
