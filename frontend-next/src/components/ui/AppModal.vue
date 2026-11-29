<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'
import Icon from '@/components/Icon.vue'

const props = withDefaults(
  defineProps<{
    title?: string
    description?: string
    size?: 'sm' | 'md' | 'lg'
    persistent?: boolean
    closeLabel?: string
  }>(),
  { size: 'md', persistent: false, closeLabel: '关闭' },
)

const open = defineModel<boolean>({ default: false })
const emit = defineEmits<{ close: [] }>()

const uid = useId()
const titleId = `${uid}-title`
const descId = `${uid}-desc`
const panel = ref<HTMLElement | null>(null)
const body = ref<HTMLElement | null>(null)
let previousFocus: HTMLElement | null = null
let previousOverflow = ''

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

function focusFirst(): void {
  const node = panel.value
  if (!node) return
  const target = node.querySelector<HTMLElement>(FOCUSABLE) ?? node
  target.focus()
}

function close(): void {
  open.value = false
  emit('close')
}

function onBackdrop(event: MouseEvent): void {
  if (props.persistent) return
  if (event.target === event.currentTarget) close()
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key !== 'Tab') return
  const node = panel.value
  if (!node) return
  const nodes = Array.from(node.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
    (element) => element.offsetParent !== null,
  )
  if (!nodes.length) {
    event.preventDefault()
    node.focus()
    return
  }
  const first = nodes[0]
  const last = nodes[nodes.length - 1]
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}

function lockScroll(): void {
  previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null
  previousOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
}

function unlockScroll(): void {
  document.body.style.overflow = previousOverflow
  previousFocus?.focus?.()
  previousFocus = null
}

function onDocumentKeydown(event: KeyboardEvent): void {
  if (!open.value || props.persistent) return
  if (event.key === 'Escape') {
    event.preventDefault()
    close()
  }
}

watch(open, async (value) => {
  if (value) {
    document.addEventListener('keydown', onDocumentKeydown)
    lockScroll()
    await nextTick()
    if (body.value) body.value.scrollTop = 0
    focusFirst()
  } else {
    document.removeEventListener('keydown', onDocumentKeydown)
    unlockScroll()
  }
})

onBeforeUnmount(() => {
  document.removeEventListener('keydown', onDocumentKeydown)
  if (open.value) unlockScroll()
})
</script>

<template>
  <Teleport to="body">
    <Transition name="ui-modal">
      <div v-if="open" class="ui-modal" @mousedown="onBackdrop">
        <section
          ref="panel"
          class="ui-modal__panel"
          :class="`ui-modal__panel--${size}`"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="title ? titleId : undefined"
          :aria-describedby="description ? descId : undefined"
          tabindex="-1"
          @keydown="onKeydown"
        >
          <header class="ui-modal__head">
            <div class="ui-modal__heading">
              <h2 v-if="title" :id="titleId" class="ui-modal__title">{{ title }}</h2>
              <p v-if="description" :id="descId" class="ui-modal__desc">{{ description }}</p>
            </div>
            <button
              class="ui-modal__close"
              type="button"
              :aria-label="closeLabel"
              @click="close"
            >
              <Icon name="close" :size="17" />
            </button>
          </header>

          <div ref="body" class="ui-modal__body">
            <slot />
          </div>

          <footer v-if="$slots.footer" class="ui-modal__foot">
            <slot name="footer" />
          </footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.ui-modal {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(16, 25, 20, 0.38);
  backdrop-filter: blur(10px) saturate(0.96);
  -webkit-backdrop-filter: blur(10px) saturate(0.96);
}

.ui-modal__panel {
  display: flex;
  flex-direction: column;
  width: 100%;
  max-height: min(84dvh, 760px);
  border-radius: var(--radius-lg);
  background:
    radial-gradient(120% 80% at 100% 0%, rgba(154, 230, 0, 0.08), transparent 52%),
    linear-gradient(165deg, rgba(255, 255, 255, 0.98), rgba(248, 251, 254, 0.96));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.8),
    var(--shadow-pop);
  overflow: hidden;
}

.ui-modal__panel--sm {
  max-width: 400px;
}

.ui-modal__panel--md {
  max-width: 560px;
}

.ui-modal__panel--lg {
  max-width: 760px;
}

.ui-modal__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 24px 24px 0;
}

.ui-modal__heading {
  min-width: 0;
}

.ui-modal__title {
  margin: 0;
  font-size: var(--text-lg);
  font-weight: 650;
  letter-spacing: -0.03em;
  line-height: 1.3;
}

.ui-modal__desc {
  margin: 7px 0 0;
  font-size: var(--text-sm);
  line-height: 1.65;
  color: var(--color-ink-2);
}

.ui-modal__close {
  display: grid;
  place-items: center;
  flex: none;
  width: 34px;
  height: 34px;
  border: 1px solid var(--color-line);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.6);
  color: var(--color-ink-2);
  transition:
    background var(--dur),
    border-color var(--dur),
    color var(--dur);
}

.ui-modal__close:hover {
  border-color: rgba(19, 26, 21, 0.24);
  background: #fff;
  color: var(--color-ink);
}

.ui-modal__body {
  flex: 1;
  min-height: 0;
  padding: 20px 24px;
  overflow-y: auto;
  scrollbar-gutter: stable;
}

.ui-modal__foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--space-2);
  padding: 0 24px 24px;
}

.ui-modal-enter-active,
.ui-modal-leave-active {
  transition: opacity 200ms ease;
}

.ui-modal-enter-active .ui-modal__panel,
.ui-modal-leave-active .ui-modal__panel {
  transition: transform 220ms var(--ease-out);
}

.ui-modal-enter-from,
.ui-modal-leave-to {
  opacity: 0;
}

.ui-modal-enter-from .ui-modal__panel,
.ui-modal-leave-to .ui-modal__panel {
  transform: translateY(10px) scale(0.985);
}

@media (max-width: 560px) {
  .ui-modal {
    align-items: end;
    padding: 0;
  }

  .ui-modal__panel,
  .ui-modal__panel--sm,
  .ui-modal__panel--md,
  .ui-modal__panel--lg {
    max-width: none;
    max-height: 90dvh;
    border-radius: var(--radius-lg) var(--radius-lg) 0 0;
  }

  .ui-modal__head {
    padding: 20px 18px 0;
  }

  .ui-modal__body {
    padding: 16px 18px;
  }

  .ui-modal__foot {
    padding: 0 18px max(18px, env(safe-area-inset-bottom));
  }

  .ui-modal-enter-from .ui-modal__panel,
  .ui-modal-leave-to .ui-modal__panel {
    transform: translateY(100%);
  }
}

@media (prefers-reduced-motion: reduce) {
  .ui-modal-enter-active,
  .ui-modal-leave-active,
  .ui-modal-enter-active .ui-modal__panel,
  .ui-modal-leave-active .ui-modal__panel {
    transition: none;
  }
}
</style>
