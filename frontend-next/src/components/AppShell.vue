<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from './Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import TeacherAssistantLauncher from '@/components/TeacherAssistantLauncher.vue'
import { session } from '@/lib/session'
import { uiStore, type ClassOption } from '@/stores/ui'

const route = useRoute()
const router = useRouter()

const user = computed(() => session.user.value)
const isTeacher = computed(() => session.role.value === 'teacher')
const initial = computed(() => user.value?.name?.slice(0, 1) ?? '芽')
const studentNo = computed(() => user.value?.student_no ?? '—')
const classCount = computed(() => uiStore.state.classes.length)

/** 教师助手只认路由 :classId 或当前教师班级；绝不使用学生 activeClassId。 */
const teacherAssistantClassId = computed<number | null>(() => {
  const routeId = Number(route.params.classId)
  if (Number.isInteger(routeId) && routeId > 0) return routeId
  return uiStore.currentClass.value?.id ?? null
})

const currentClassName = computed(() => {
  const current = uiStore.currentClass.value
  if (current) return current.courseName || current.name
  if (isTeacher.value) return '暂无班级'
  return user.value?.class_name ?? '未加入班级'
})

const contextLabel = computed(() => (isTeacher.value ? '当前班级' : '当前学习空间'))
const homePath = computed(() => (isTeacher.value ? '/teacher' : '/student'))
const roleLine = computed(() => {
  if (isTeacher.value) return `教师 · ${classCount.value} 个班级`
  return `学生 · ${studentNo.value}`
})
const identityShort = computed(() => (isTeacher.value ? `${classCount.value} 班` : studentNo.value))
const navLabel = computed(() => (isTeacher.value ? '教学' : '学习'))

interface NavItem {
  label: string
  icon: string
  to: string
  match: string
  /** 教师端用于把同级子页面归到同一个入口。 */
  key?: string
}

/** 题库/知识库依赖班级上下文；班级还没加载出来时先回班级列表。 */
function teacherClassLink(suffix: string): string {
  const id = uiStore.currentClass.value?.id
  return id ? `/teacher/classes/${id}${suffix}` : '/teacher/classes'
}

const nav = computed<NavItem[]>(() =>
  isTeacher.value
    ? [
        { key: 'teacher-home', label: '工作台', icon: 'sun', to: '/teacher', match: '/teacher' },
        { key: 'teacher-classes', label: '我的班级', icon: 'book', to: '/teacher/classes', match: '/teacher/classes' },
        { key: 'teacher-papers', label: '作业与试卷', icon: 'edit', to: '/teacher/papers', match: '/teacher/papers' },
        { key: 'teacher-banks', label: '题库', icon: 'layers', to: teacherClassLink('/banks'), match: '/teacher/banks' },
        {
          key: 'teacher-knowledge',
          label: '知识库',
          icon: 'book',
          to: teacherClassLink('/knowledge'),
          match: '/teacher/knowledge',
        },
        {
          key: 'teacher-notifications',
          label: '通知',
          icon: 'mail',
          to: '/teacher/notifications',
          match: '/teacher/notifications',
        },
      ]
    : [
        { label: '工作台', icon: 'sun', to: '/student', match: '/student' },
        { label: '成长', icon: 'flame', to: '/student/growth', match: '/student/growth' },
        { label: '课程', icon: 'book', to: '/student/courses', match: '/student/courses' },
        { label: '试卷', icon: 'file', to: '/student/papers', match: '/student/papers' },
        { label: '我的', icon: 'user', to: '/student/me', match: '/student/me' },
        { label: '文档', icon: 'file', to: '/student/docs', match: '/student/docs' },
        { label: '通知', icon: 'mail', to: '/student/notifications', match: '/student/notifications' },
      ],
)

/** 教师二级入口：设置/文档等不占用一级 6 项。 */
const moreNav = computed<NavItem[]>(() =>
  isTeacher.value
    ? [
        { key: 'teacher-ai-workbench', label: 'AI 工作台', icon: 'sparkle', to: '/teacher/ai-workbench', match: '/teacher/ai-workbench' },
        { key: 'teacher-ai-drafts', label: 'AI 待办', icon: 'target', to: '/teacher/ai-drafts', match: '/teacher/ai-drafts' },
        { key: 'teacher-docs', label: '文档', icon: 'file', to: '/teacher/docs', match: '/teacher/docs' },
        { key: 'teacher-settings', label: '账号设置', icon: 'user', to: '/teacher/settings', match: '/teacher/settings' },
      ]
    : [],
)

function isActive(item: NavItem): boolean {
  if (isTeacher.value) {
    const path = route.path
    switch (item.key) {
      case 'teacher-home':
        return path === '/teacher'
      case 'teacher-classes':
        return (
          path === '/teacher/classes' ||
          /^\/teacher\/classes\/\d+$/.test(path) ||
          /^\/teacher\/classes\/\d+\/settings$/.test(path)
        )
      case 'teacher-papers':
        return (
          path === '/teacher/papers' ||
          /^\/teacher\/classes\/\d+\/(papers|review)(\/|$)/.test(path) ||
          path.startsWith('/teacher/papers/') ||
          path.startsWith('/teacher/attempts/')
        )
      case 'teacher-banks':
        return /^\/teacher\/classes\/\d+\/(banks|questions)(\/|$)/.test(path)
      case 'teacher-knowledge':
        return /^\/teacher\/classes\/\d+\/knowledge(\/|$)/.test(path)
      case 'teacher-notifications':
        return path.startsWith('/teacher/notifications')
      case 'teacher-ai-workbench':
        return path.startsWith('/teacher/ai-workbench')
      case 'teacher-ai-drafts':
        return path.startsWith('/teacher/ai-drafts')
      case 'teacher-docs':
        return path.startsWith('/teacher/docs')
      case 'teacher-settings':
        return path.startsWith('/teacher/settings')
      default:
        return path === item.match || path.startsWith(`${item.match}/`)
    }
  }

  if (item.match === '/student') {
    return route.path === '/student'
  }
  if (item.match === '/student/courses') {
    return (
      route.path.startsWith('/student/courses') ||
      route.path.startsWith('/student/attempts') ||
      route.path.startsWith('/course/')
    )
  }
  if (item.match === '/student/me') {
    return route.path === '/student/me' || route.path === '/student/profile'
  }
  return route.path === item.match || route.path.startsWith(`${item.match}/`)
}

const currentNav = computed(
  () => [...nav.value, ...moreNav.value].find((item) => isActive(item)) ?? nav.value[0],
)

function currentOf(item: NavItem): 'page' | undefined {
  return isActive(item) ? 'page' : undefined
}

const menuOpen = ref(false)
const pickerOpen = ref(false)
const switchingId = ref<number | null>(null)
const closeButton = ref<HTMLButtonElement | null>(null)
let lastFocused: HTMLElement | null = null

function logout(): void {
  menuOpen.value = false
  pickerOpen.value = false
  session.logout()
  void router.replace('/login')
}

function openAssistant(): void {
  menuOpen.value = false
  if (isTeacher.value) {
    void router.push('/teacher/ai-workbench')
    return
  }
  void router.push({ path: '/student', query: { assistant: '1' } })
}

function openClassPicker(): void {
  menuOpen.value = false
  pickerOpen.value = true
  void uiStore.loadClasses()
}

async function chooseClass(item: ClassOption): Promise<void> {
  if (switchingId.value !== null) return
  if (isTeacher.value) {
    uiStore.setTeacherClass(item.id)
    pickerOpen.value = false
    if (route.path !== `/teacher/classes/${item.id}`) {
      void router.push(`/teacher/classes/${item.id}`)
    }
    return
  }

  switchingId.value = item.id
  const result = await uiStore.activateStudentClass(item.id)
  switchingId.value = null
  if (result) pickerOpen.value = false
}

function classMeta(item: ClassOption): string {
  if (isTeacher.value) return item.courseName || `${item.studentCount ?? 0} 名学生`
  return item.courseName || '课程'
}

onMounted(() => {
  if (session.isLoggedIn.value) void uiStore.loadClasses()
})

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

watch(pickerOpen, (open) => {
  if (open) menuOpen.value = false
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
      <RouterLink :to="homePath" class="rail__brand" aria-label="青芽首页">
        <span class="rail__orb">
          <Icon name="leaf" :size="19" :stroke="2" />
        </span>
        <span class="rail__brand-text">
          <b>青芽</b>
          <small>SproutLearn</small>
        </span>
      </RouterLink>

      <button
        class="rail__context rail__context--button"
        type="button"
        aria-haspopup="dialog"
        :aria-expanded="pickerOpen"
        @click="openClassPicker"
      >
        <span class="rail__context-icon"><Icon name="book" :size="16" /></span>
        <span class="rail__context-main">
          <small>{{ contextLabel }}</small>
          <b>{{ currentClassName }}</b>
        </span>
        <Icon name="chevronRight" :size="13" class="rail__context-chev" />
      </button>

      <nav class="rail__nav" aria-label="页面导航">
        <p class="rail__nav-label">{{ navLabel }}</p>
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

        <template v-if="moreNav.length">
          <p class="rail__nav-label rail__nav-label--more">更多</p>
          <RouterLink
            v-for="item in moreNav"
            :key="item.label"
            :to="item.to"
            class="rail__link rail__link--more"
            :class="{ 'is-active': isActive(item) }"
            :aria-current="currentOf(item)"
          >
            <Icon :name="item.icon" :size="17" />
            <span class="rail__label">{{ item.label }}</span>
            <span v-if="isActive(item)" class="rail__active-dot" aria-hidden="true" />
          </RouterLink>
        </template>
      </nav>

      <span class="rail__spacer" />

      <button v-if="isTeacher" class="rail__ask" type="button" @click="openAssistant">
        <span class="rail__ask-orb"><Icon name="sparkle" :size="15" /></span>
        <span class="rail__ask-text">
          <b>{{ isTeacher ? 'AI 工作台' : '问小芽' }}</b>
          <small>{{ isTeacher ? '草稿、批改与出题建议' : '今天的顺序怎么排？' }}</small>
        </span>
        <Icon name="arrowUpRight" :size="13" class="rail__ask-arrow" />
      </button>

      <div class="rail__user">
        <span class="rail__avatar">{{ initial }}</span>
        <span class="rail__user-main">
          <b>{{ user?.name ?? (isTeacher ? '老师' : '同学') }}</b>
          <small>{{ roleLine }}</small>
        </span>
        <button class="rail__logout" type="button" aria-label="退出登录" title="退出登录" @click="logout">
          <Icon name="logout" :size="17" />
        </button>
      </div>
    </aside>

    <div class="main">
      <div class="mobile-bar">
        <RouterLink :to="homePath" class="flex items-center gap-2">
          <span class="mobile-brand">
            <Icon name="leaf" :size="15" :stroke="2" />
          </span>
          <span class="text-[15px] font-[650] tracking-[-0.03em]">青芽</span>
        </RouterLink>
        <div class="flex items-center gap-2">
          <span class="text-[10px] font-semibold tracking-[0.14em] text-ink-3">
            {{ identityShort }}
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

    <!-- 学生：AI 助手常驻悬浮入口；工作台与作答结果页由页面自身的 dock/FAB 承担 -->
    <button
      v-if="!isTeacher && route.path !== '/student' && !/^\/student\/attempts\/\d+\/result$/.test(route.path)"
      class="student-ai-fab"
      type="button"
      aria-label="打开小芽 AI 助手"
      title="问小芽"
      @click="openAssistant"
    >
      <Icon name="message" :size="21" />
      <span class="student-ai-fab__dot" aria-hidden="true" />
    </button>

    <!-- 教师：常驻教学助手，class_id 来自路由或当前教师班级 -->
    <TeacherAssistantLauncher
      v-if="isTeacher"
      :class-id="teacherAssistantClassId"
      :show-guide="route.path === '/teacher'"
    />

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

            <button class="menu-context menu-context--button" type="button" @click="openClassPicker">
              <span class="menu-context__icon"><Icon name="book" :size="16" /></span>
              <span class="menu-context__main">
                <small>{{ contextLabel }}</small>
                <b>{{ currentClassName }}</b>
              </span>
              <Icon name="chevronRight" :size="14" />
            </button>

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

              <template v-if="moreNav.length">
                <p class="menu-nav__label">更多</p>
                <RouterLink
                  v-for="item in moreNav"
                  :key="item.label"
                  :to="item.to"
                  class="menu-link menu-link--more"
                  :class="{ 'is-active': isActive(item) }"
                  :aria-current="currentOf(item)"
                  @click="menuOpen = false"
                >
                  <span class="menu-link__icon"><Icon :name="item.icon" :size="18" /></span>
                  <span class="menu-link__label">{{ item.label }}</span>
                  <span v-if="isActive(item)" class="menu-link__check">
                    <Icon name="check" :size="14" :stroke="2.2" />
                  </span>
                </RouterLink>
              </template>
            </nav>

            <footer class="menu-sheet__foot">
              <p class="menu-sheet__note"><span class="dot" />青芽 · frontend-next</p>
              <button class="menu-logout" type="button" @click="logout">
                <Icon name="logout" :size="16" />
                退出登录
              </button>
            </footer>
          </div>
        </div>
      </Transition>
    </Teleport>

    <AppModal
      v-model="pickerOpen"
      :title="isTeacher ? '选择班级' : '切换班级'"
      :description="
        isTeacher
          ? '选择后进入该班级的班级空间。'
          : '切换后，工作台与作业会按新班级重新加载。'
      "
      size="sm"
    >
      <p v-if="uiStore.state.loading && !uiStore.state.classes.length" class="picker-state">
        正在加载班级…
      </p>
      <p v-else-if="!uiStore.state.classes.length" class="picker-state">
        {{ isTeacher ? '还没有班级，先去创建一个吧。' : '还没有加入班级，请使用邀请码加入。' }}
      </p>
      <ul v-else class="class-picker">
        <li v-for="item in uiStore.state.classes" :key="item.id">
          <button
            class="class-picker__item"
            type="button"
            :class="{ 'is-active': item.active }"
            :disabled="switchingId !== null"
            @click="chooseClass(item)"
          >
            <span class="class-picker__mark">
              <Icon :name="item.active ? 'check' : 'book'" :size="15" :stroke="2" />
            </span>
            <span class="class-picker__main">
              <b>{{ item.name }}</b>
              <small>{{ classMeta(item) }}</small>
            </span>
            <span v-if="switchingId === item.id" class="class-picker__tag">切换中</span>
            <span v-else-if="item.active" class="class-picker__tag is-current">当前</span>
          </button>
        </li>
      </ul>
      <p v-if="uiStore.state.error" class="picker-error">{{ uiStore.state.error }}</p>
    </AppModal>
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

/* ---------- 教师二级入口 ---------- */
.rail__nav-label--more {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid rgba(235, 245, 237, 0.08);
}

.rail__link--more {
  height: 38px;
}

.rail__link--more .rail__label {
  font-size: 12px;
}

.menu-nav__label {
  margin: 12px 0 3px;
  padding: 12px 12px 0;
  border-top: 1px solid var(--color-line-soft);
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.menu-link--more {
  min-height: 44px;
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
  scrollbar-gutter: stable;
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

/* ---------- 切班：复用原卡片视觉，只补按钮语义 ---------- */
.rail__context--button,
.menu-context--button {
  width: auto;
  border: 0;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.rail__context--button {
  align-self: stretch;
}

.menu-context--button {
  width: 100%;
  color: inherit;
}

.picker-state {
  margin: 0;
  padding: 14px 2px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--color-ink-2);
}

.picker-error {
  margin: 12px 0 0;
  font-size: 11.5px;
  color: var(--color-danger);
}

.class-picker {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.class-picker__item {
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  padding: 11px 12px;
  border: 1px solid transparent;
  border-radius: 14px;
  background: rgba(19, 26, 21, 0.028);
  text-align: left;
  color: var(--color-ink);
  transition:
    background var(--dur),
    border-color var(--dur);
}

.class-picker__item:hover:not(:disabled) {
  border-color: var(--color-line);
  background: rgba(255, 255, 255, 0.8);
}

.class-picker__item.is-active {
  border-color: var(--color-lime-line);
  background: var(--color-lime-wash);
}

.class-picker__item:disabled {
  cursor: progress;
  opacity: 0.72;
}

.class-picker__mark {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.72);
  color: var(--color-lime-deep);
  box-shadow: inset 0 0 0 1px rgba(19, 26, 21, 0.06);
}

.class-picker__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.class-picker__main b {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12.5px;
  font-weight: 650;
}

.class-picker__main small {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.class-picker__tag {
  flex: none;
  padding: 3px 8px;
  border-radius: var(--radius-full);
  background: rgba(19, 26, 21, 0.06);
  font-size: 9.5px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.class-picker__tag.is-current {
  background: var(--color-lime);
  color: #1b2708;
}

/* ---------- 学生 AI 助手悬浮入口 ---------- */
.student-ai-fab {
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

.student-ai-fab:hover {
  transform: translateY(-2px);
  background: #1f2b20;
}

.student-ai-fab__dot {
  position: absolute;
  top: 13px;
  right: 13px;
  width: 7px;
  height: 7px;
  border: 1.5px solid var(--color-ink);
  border-radius: 50%;
  background: var(--color-lime);
}

@media (max-width: 900px) {
  .student-ai-fab {
    right: 16px;
    bottom: calc(82px + env(safe-area-inset-bottom));
    width: 52px;
    height: 52px;
  }
}
</style>
