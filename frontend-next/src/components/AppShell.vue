<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from './Icon.vue'
import { session } from '@/lib/session'

const route = useRoute()
const router = useRouter()

const user = computed(() => session.user.value)
const initial = computed(() => user.value?.name?.slice(0, 1) ?? '芽')
const className = computed(() => user.value?.class_name ?? '计算机网络演示班')
const studentNo = computed(() => user.value?.student_no ?? 'DEMO')

interface NavItem {
  label: string
  icon: string
  to: string
  match: string
  hash?: string
}

const nav: NavItem[] = [
  { label: '工作台', icon: 'sun', to: '/workbench', match: '/workbench', hash: '' },
  {
    label: '今日待办',
    icon: 'calendar',
    to: '/workbench#today',
    match: '/workbench',
    hash: '#today',
  },
  {
    label: '学习节奏',
    icon: 'chart',
    to: '/workbench#momentum',
    match: '/workbench',
    hash: '#momentum',
  },
  { label: '课程', icon: 'book', to: '/course/96', match: '/course' },
  { label: 'AI 助手', icon: 'message', to: '/workbench?assistant=1', match: 'assistant' },
]

function isActive(item: NavItem): boolean {
  if (item.match === 'assistant') return route.query.assistant === '1'
  if (route.query.assistant === '1') return false
  if (item.match === '/course') return route.path.startsWith('/course')
  if (!route.path.startsWith('/workbench')) return false
  return (item.hash ?? '') === (route.hash || '')
}

const currentNav = computed(() => nav.find((item) => isActive(item)) ?? nav[0])

function currentOf(item: NavItem): 'page' | 'location' | undefined {
  if (!isActive(item)) return undefined
  return item.hash ? 'location' : 'page'
}

const menuOpen = ref(false)
const closeButton = ref<HTMLButtonElement | null>(null)
let lastFocused: HTMLElement | null = null

function logout(): void {
  menuOpen.value = false
  session.logout()
  void router.replace('/login')
}

function openAssistant(): void {
  menuOpen.value = false
  void router.push({ path: '/workbench', query: { assistant: '1' } })
}

watch(menuOpen, async (open) => {
  document.documentElement.classList.toggle('menu-open', open)
  if (open) {
    lastFocused = document.activeElement instanceof HTMLElement ? document.activeElement : null
    await nextTick()
    if (menuOpen.value) closeButton.value?.focus()
  } else {
    lastFocused?.focus?.()
    lastFocused = null
  }
})

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && menuOpen.value) {
    event.preventDefault()
    menuOpen.value = false
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))

watch(
  () => route.fullPath,
  () => {
    menuOpen.value = false
  },
)

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  document.documentElement.classList.remove('menu-open')
})
</script>

<template>
  <div class="shell">
    <!-- 大屏：宽侧栏，左右都留出距离 -->
    <aside class="rail" aria-label="主导航">
      <RouterLink to="/workbench" class="rail__brand" aria-label="青芽首页">
        <span class="rail__orb">
          <Icon name="leaf" :size="19" :stroke="2" />
        </span>
        <span class="rail__brand-text">
          <b>青芽</b>
          <small>SproutLearn</small>
        </span>
      </RouterLink>

      <RouterLink to="/course/96" class="rail__context">
        <span class="rail__context-icon"><Icon name="book" :size="16" /></span>
        <span class="rail__context-main">
          <small>当前学习空间</small>
          <b>{{ className }}</b>
        </span>
        <Icon name="chevronRight" :size="13" class="rail__context-chev" />
      </RouterLink>

      <nav class="rail__nav" aria-label="页面导航">
        <p class="rail__nav-label">学习</p>
        <RouterLink
          v-for="item in nav"
          :key="item.label"
          :to="item.to"
          class="rail__link"
          :class="{ 'is-active': isActive(item) }"
          :aria-current="currentOf(item)"
        >
          <Icon :name="item.icon" :size="18" />
          <span class="rail__label">{{ item.label }}</span>
          <span v-if="isActive(item)" class="rail__active-dot" aria-hidden="true" />
        </RouterLink>
      </nav>

      <span class="rail__spacer" />

      <button class="rail__ask" type="button" @click="openAssistant">
        <span class="rail__ask-orb"><Icon name="sparkle" :size="15" /></span>
        <span class="rail__ask-text">
          <b>问小芽</b>
          <small>今天的顺序怎么排？</small>
        </span>
        <Icon name="arrowUpRight" :size="13" class="rail__ask-arrow" />
      </button>

      <div class="rail__user">
        <span class="rail__avatar">{{ initial }}</span>
        <span class="rail__user-main">
          <b>{{ user?.name ?? '同学' }}</b>
          <small>学生 · {{ studentNo }}</small>
        </span>
        <button class="rail__logout" type="button" aria-label="退出登录" title="退出登录" @click="logout">
          <Icon name="logout" :size="17" />
        </button>
      </div>
    </aside>

    <div class="main">
      <div class="mobile-bar">
        <RouterLink to="/workbench" class="flex items-center gap-2">
          <span class="mobile-brand">
            <Icon name="leaf" :size="15" :stroke="2" />
          </span>
          <span class="text-[15px] font-[650] tracking-[-0.03em]">青芽</span>
        </RouterLink>
        <div class="flex items-center gap-2">
          <span class="text-[10px] font-semibold tracking-[0.14em] text-ink-3">
            {{ studentNo }}
          </span>
          <button
            class="mobile-avatar"
            type="button"
            aria-label="打开导航菜单"
            :aria-expanded="menuOpen"
            aria-controls="mobile-menu"
            @click="menuOpen = true"
          >
            {{ initial }}
          </button>
        </div>
      </div>

      <RouterView v-slot="{ Component }">
        <Transition name="page" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </div>

    <!-- 手机：底部导航触发条，点开是底部抽屉菜单 -->
    <button
      class="mobile-nav"
      type="button"
      aria-label="打开导航菜单"
      :aria-expanded="menuOpen"
      aria-controls="mobile-menu"
      @click="menuOpen = true"
    >
      <span class="mobile-nav__current">
        <span class="mobile-nav__orb"><Icon :name="currentNav.icon" :size="16" /></span>
        <span class="mobile-nav__text">
          <small>当前位置</small>
          <b>{{ currentNav.label }}</b>
        </span>
      </span>
      <span class="mobile-nav__action">
        <Icon name="menu" :size="16" />
        <span>导航</span>
      </span>
    </button>

    <Teleport to="body">
      <Transition name="menu">
        <div v-if="menuOpen" id="mobile-menu" class="menu-layer">
          <div class="menu-backdrop" @click="menuOpen = false" />
          <div class="menu-sheet" role="dialog" aria-modal="true" aria-label="导航菜单">
            <span class="menu-sheet__handle" aria-hidden="true" />

            <header class="menu-sheet__head">
              <div class="menu-brand">
                <span class="menu-brand__orb"><Icon name="leaf" :size="19" :stroke="2" /></span>
                <span class="menu-brand__text">
                  <b>青芽</b>
                  <small>SproutLearn</small>
                </span>
              </div>
              <button
                ref="closeButton"
                class="menu-close"
                type="button"
                aria-label="关闭菜单"
                @click="menuOpen = false"
              >
                <Icon name="close" :size="18" />
              </button>
            </header>

            <RouterLink to="/course/96" class="menu-context" @click="menuOpen = false">
              <span class="menu-context__icon"><Icon name="book" :size="16" /></span>
              <span class="menu-context__main">
                <small>当前学习空间</small>
                <b>{{ className }}</b>
              </span>
              <Icon name="chevronRight" :size="14" />
            </RouterLink>

            <nav class="menu-nav" aria-label="移动端主导航">
              <RouterLink
                v-for="item in nav"
                :key="item.label"
                :to="item.to"
                class="menu-link"
                :class="{ 'is-active': isActive(item) }"
                :aria-current="currentOf(item)"
                @click="menuOpen = false"
              >
                <span class="menu-link__icon"><Icon :name="item.icon" :size="19" /></span>
                <span class="menu-link__label">{{ item.label }}</span>
                <span v-if="isActive(item)" class="menu-link__check">
                  <Icon name="check" :size="14" :stroke="2.2" />
                </span>
              </RouterLink>
            </nav>

            <footer class="menu-sheet__foot">
              <p class="menu-sheet__note"><span class="dot" />青芽 · 设计 Demo</p>
              <button class="menu-logout" type="button" @click="logout">
                <Icon name="logout" :size="16" />
                退出登录
              </button>
            </footer>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<style scoped>
.mobile-brand {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: linear-gradient(145deg, #c9f86c, #9ae600 52%, #b9f046);
  color: #14210a;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 6px 14px -8px rgba(110, 170, 0, 0.8);
}

.mobile-avatar {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 50%;
  background: var(--color-paper-2);
  color: var(--color-ink);
  font-size: 11px;
  font-weight: 600;
  transition:
    border-color var(--dur),
    background var(--dur);
}

.mobile-avatar:hover {
  border-color: rgba(19, 26, 21, 0.24);
  background: #fff;
}

/* ---------- 底部抽屉菜单 ---------- */
.menu-layer {
  position: fixed;
  inset: 0;
  z-index: 70;
}

.menu-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(20, 30, 24, 0.34);
  backdrop-filter: blur(10px) saturate(0.95);
  -webkit-backdrop-filter: blur(10px) saturate(0.95);
}

.menu-sheet {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  max-height: 86dvh;
  padding: 10px 18px max(16px, env(safe-area-inset-bottom));
  border-radius: 32px 32px 0 0;
  background:
    radial-gradient(120% 100% at 100% 0%, rgba(154, 230, 0, 0.1), transparent 52%),
    linear-gradient(165deg, rgba(255, 255, 255, 0.96), rgba(248, 251, 254, 0.9));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.72),
    0 -18px 50px rgba(13, 23, 18, 0.2);
  backdrop-filter: blur(24px) saturate(1.1);
  -webkit-backdrop-filter: blur(24px) saturate(1.1);
  overflow-y: auto;
}

.menu-sheet__handle {
  display: block;
  width: 34px;
  height: 4px;
  margin: 0 auto 12px;
  border-radius: 4px;
  background: var(--color-line);
}

.menu-sheet__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
}

.menu-brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.menu-brand__orb {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: linear-gradient(145deg, #c9f86c, #9ae600 52%, #b9f046);
  color: #14210a;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 8px 16px -10px rgba(110, 170, 0, 0.8);
}

.menu-brand__text {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.menu-brand__text b {
  font-size: 16px;
  font-weight: 650;
  letter-spacing: -0.03em;
  line-height: 1.2;
}

.menu-brand__text small {
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.menu-close {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 1px solid var(--color-line);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.6);
  color: var(--color-ink-2);
  transition:
    background var(--dur),
    color var(--dur),
    border-color var(--dur);
}

.menu-close:hover {
  border-color: rgba(19, 26, 21, 0.2);
  background: #fff;
  color: var(--color-ink);
}

.menu-context {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 14px;
  padding: 10px 11px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.48);
  box-shadow: inset 0 0 0 1px rgba(19, 26, 21, 0.06);
}

.menu-context__icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border-radius: 9px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.menu-context__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.menu-context__main small {
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: var(--color-ink-3);
}

.menu-context__main b {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink);
}

.menu-context > svg {
  flex: none;
  color: var(--color-ink-3);
}

.menu-nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.menu-link {
  position: relative;
  display: flex;
  align-items: center;
  gap: 13px;
  min-height: 48px;
  padding: 0 12px;
  border-radius: 14px;
  color: var(--color-ink-2);
  transition:
    color var(--dur),
    background var(--dur);
}

.menu-link:hover {
  background: rgba(19, 26, 21, 0.035);
  color: var(--color-ink);
}

.menu-link.is-active {
  background: var(--color-lime-wash);
  color: var(--color-ink);
}

.menu-link.is-active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 13px;
  bottom: 13px;
  width: 3px;
  border-radius: 3px;
  background: var(--color-lime);
}

.menu-link__icon {
  display: grid;
  place-items: center;
  flex: none;
  color: var(--color-ink-3);
}

.menu-link.is-active .menu-link__icon {
  color: var(--color-lime-deep);
}

.menu-link__label {
  flex: 1;
  font-size: 13.5px;
  font-weight: 550;
  letter-spacing: 0.01em;
}

.menu-link.is-active .menu-link__label {
  font-weight: 650;
}

.menu-link__check {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--color-lime);
  color: #1b2708;
}

.menu-sheet__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--color-line-soft);
}

.menu-sheet__note {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.menu-sheet__note .dot {
  background: var(--color-lime);
}

.menu-logout {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 14px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.5);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-2);
  transition:
    background var(--dur),
    border-color var(--dur),
    color var(--dur);
}

.menu-logout:hover {
  border-color: rgba(19, 26, 21, 0.24);
  background: #fff;
  color: var(--color-ink);
}

.menu-enter-active .menu-sheet,
.menu-leave-active .menu-sheet {
  transition: transform 260ms var(--ease-out);
}

.menu-enter-from .menu-sheet,
.menu-leave-to .menu-sheet {
  transform: translateY(100%);
}

.menu-enter-active .menu-backdrop,
.menu-leave-active .menu-backdrop {
  transition: opacity 240ms ease;
}

.menu-enter-from .menu-backdrop,
.menu-leave-to .menu-backdrop {
  opacity: 0;
}

.page-enter-active,
.page-leave-active {
  transition:
    opacity 180ms ease,
    transform 180ms ease;
}

.page-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.page-leave-to {
  opacity: 0;
}
</style>
