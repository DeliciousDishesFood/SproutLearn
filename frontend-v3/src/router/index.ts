// 路由：按 meta.role 分流，教师/学生互斥；根路径按会话重定向。
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { ERROR_CODE } from '@/utils/constants'
import { isApiError } from '@/api/client'
import AppShell from '@/layouts/AppShell.vue'

declare module 'vue-router' {
  interface RouteMeta {
    role?: 'teacher' | 'student' | 'public' | 'any'
    title?: string
  }
}

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/auth/LoginView.vue'),
      meta: { role: 'public', title: '登录' },
    },
    {
      path: '/register/teacher',
      name: 'register-teacher',
      component: () => import('@/views/auth/RegisterTeacherView.vue'),
      meta: { role: 'public', title: '教师注册' },
    },
    {
      path: '/register/student',
      name: 'register-student',
      component: () => import('@/views/auth/RegisterStudentView.vue'),
      meta: { role: 'public', title: '学生注册' },
    },
    {
      path: '/join',
      name: 'join',
      component: () => import('@/views/auth/JoinClassView.vue'),
      meta: { role: 'public', title: '加入课程' },
    },
    {
      // 扫码入课落地页：需登录学生，未登录由守卫带回登录并回跳。
      path: '/join/scan',
      name: 'join-scan',
      component: () => import('@/views/student/ScanJoinView.vue'),
      meta: { role: 'any', title: '扫码加入课程' },
    },
    {
      // 强制改密独立于业务外壳，避免从侧栏绕过。
      path: '/account/change-password',
      name: 'account-change-password',
      component: () => import('@/views/auth/ForcePasswordChangeView.vue'),
      meta: { role: 'any', title: '修改密码' },
    },
    {
      // 必绑邮箱拦截页：G2（40306）唯一通道。
      path: '/account/bind-email',
      name: 'account-bind-email',
      component: () => import('@/views/auth/BindEmailView.vue'),
      meta: { role: 'any', title: '绑定邮箱' },
    },
    {
      path: '/',
      name: 'root',
      beforeEnter: () => {
        const auth = useAuthStore()
        if (!auth.isLoggedIn) return { path: '/login' }
        return auth.isTeacher ? { path: '/teacher' } : { path: '/student' }
      },
      component: { template: '<div />' },
      meta: { role: 'public' },
    },
    {
      path: '/teacher',
      component: AppShell,
      meta: { role: 'teacher' },
      children: [
        {
          path: '',
          name: 'teacher-dashboard',
          component: () => import('@/views/teacher/DashboardView.vue'),
          meta: { title: '教师工作台' },
        },
        {
          path: 'classes',
          name: 'teacher-classes',
          component: () => import('@/views/teacher/ClassListView.vue'),
          meta: { title: '班级' },
        },
        {
          path: 'classes/:classId',
          name: 'teacher-class-detail',
          component: () => import('@/views/teacher/ClassDetailView.vue'),
          meta: { title: '班级详情' },
        },
        {
          path: 'classes/:classId/knowledge',
          name: 'teacher-knowledge',
          component: () => import('@/views/teacher/KnowledgeView.vue'),
          meta: { title: '知识库' },
        },
        {
          path: 'classes/:classId/knowledge/:docId',
          name: 'teacher-knowledge-doc',
          component: () => import('@/views/teacher/KnowledgeDocView.vue'),
          meta: { title: '文档详情' },
        },
        {
          path: 'classes/:classId/banks',
          name: 'teacher-banks',
          component: () => import('@/views/teacher/BanksView.vue'),
          meta: { title: '题库' },
        },
        {
          path: 'classes/:classId/questions',
          name: 'teacher-questions',
          component: () => import('@/views/teacher/QuestionsView.vue'),
          meta: { title: '题目' },
        },
        {
          path: 'classes/:classId/papers',
          name: 'teacher-papers',
          component: () => import('@/views/teacher/PapersView.vue'),
          meta: { title: '试卷' },
        },
        {
          path: 'classes/:classId/papers/new',
          name: 'teacher-paper-create',
          component: () => import('@/views/teacher/PaperCreateView.vue'),
          meta: { title: '组卷' },
        },
        {
          path: 'classes/:classId/review',
          name: 'teacher-review-hub',
          component: () => import('@/views/teacher/ReviewHubView.vue'),
          meta: { title: '批改' },
        },
        {
          path: 'papers/:paperId',
          name: 'teacher-paper-detail',
          component: () => import('@/views/teacher/PaperDetailView.vue'),
          meta: { title: '试卷详情' },
        },
        {
          path: 'papers/:paperId/attempts',
          name: 'teacher-paper-attempts',
          component: () => import('@/views/teacher/PaperAttemptsView.vue'),
          meta: { title: '作答列表' },
        },
        {
          path: 'attempts/:attemptId/result',
          name: 'teacher-review',
          component: () => import('@/views/teacher/ReviewView.vue'),
          meta: { title: '批改复核' },
        },
        {
          path: 'notifications',
          name: 'teacher-notifications',
          component: () => import('@/views/teacher/NotificationsView.vue'),
          meta: { title: '通知与公告' },
        },
        {
          // M2：外部 AI 提议的写操作只在此页由教师确认后执行。
          path: 'ai-drafts',
          name: 'teacher-ai-drafts',
          component: () => import('@/views/teacher/AiDraftsView.vue'),
          meta: { title: 'AI 待办' },
        },
        {
          // M3：外部 AI 的 Key、调用留痕与接入指引。
          path: 'ai-workbench',
          name: 'teacher-ai-workbench',
          component: () => import('@/views/teacher/AiWorkbenchView.vue'),
          meta: { title: 'AI 工作台' },
        },
        {
          path: 'docs',
          name: 'teacher-docs',
          component: () => import('@/views/teacher/DocsView.vue'),
          meta: { title: '文档中心' },
        },
        {
          path: 'classes/:classId/settings',
          name: 'teacher-settings',
          component: () => import('@/views/teacher/ClassSettingsView.vue'),
          meta: { title: '班级设置' },
        },
        {
          path: 'settings',
          name: 'teacher-account',
          component: () => import('@/views/teacher/SettingsView.vue'),
          meta: { title: '账号设置' },
        },
      ],
    },
    {
      // 未入班空状态：独立于工作台外壳（班级上下文接口会 40916）。学生端呈现为「课程」。
      path: '/student/no-class',
      name: 'student-no-class',
      component: () => import('@/views/student/StudentNoClassView.vue'),
      meta: { role: 'student', title: '加入课程' },
    },
    {
      // 登录后入课（邀请码 / 扫码指引）：独立于工作台外壳。
      path: '/student/join',
      name: 'student-join',
      component: () => import('@/views/student/JoinByCodeView.vue'),
      meta: { role: 'student', title: '加入课程' },
    },
    {
      // 作答页独立于工作台外壳，进入聚焦模式（隐藏侧栏与导航）。
      path: '/student/attempts/:attemptId(\\d+)',
      name: 'student-attempt',
      component: () => import('@/views/student/AttemptView.vue'),
      meta: { role: 'student', title: '作答' },
    },
    {
      path: '/student',
      component: AppShell,
      meta: { role: 'student' },
      children: [
        {
          path: '',
          name: 'student-home',
          component: () => import('@/views/student/HomeView.vue'),
          meta: { title: '学习台' },
        },
        {
          // 学生端「课程」= 教师端「班级」的呈现层映射，底层仍 class_id。
          path: 'courses',
          name: 'student-courses',
          component: () => import('@/views/student/CoursesView.vue'),
          meta: { title: '我的课程' },
        },
        {
          path: 'courses/:classId(\\d+)',
          name: 'student-course-detail',
          component: () => import('@/views/student/CourseDetailView.vue'),
          meta: { title: '课程详情' },
        },
        {
          path: 'courses/:classId(\\d+)/homework',
          name: 'student-course-homework',
          component: () => import('@/views/student/CourseHomeworkView.vue'),
          meta: { title: '课程作业' },
        },
        {
          path: 'papers',
          name: 'student-papers',
          component: () => import('@/views/student/PapersView.vue'),
          meta: { title: '试卷' },
        },
        {
          path: 'attempts/:attemptId/result',
          name: 'student-result',
          component: () => import('@/views/student/ResultView.vue'),
          meta: { title: '作答结果' },
        },
        {
          path: 'growth',
          name: 'student-growth',
          component: () => import('@/views/student/GrowthView.vue'),
          meta: { title: '成长' },
        },
        {
          path: 'profile',
          name: 'student-profile',
          component: () => import('@/views/student/ProfileView.vue'),
          meta: { title: '我的' },
        },
        {
          path: 'notifications',
          name: 'student-notifications',
          component: () => import('@/views/student/NotificationsView.vue'),
          meta: { title: '通知' },
        },
        {
          path: 'docs',
          name: 'student-docs',
          component: () => import('@/views/student/DocsView.vue'),
          meta: { title: '文档中心' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/shared/NotFoundView.vue'),
      meta: { role: 'public', title: '页面不存在' },
    },
  ],
})

router.beforeEach(async (to) => {
  if (to.meta.role === 'public') return true
  const auth = useAuthStore()
  if (!auth.isLoggedIn) {
    return { path: '/login', query: to.fullPath === '/' ? undefined : { redirect: to.fullPath } }
  }
  // 每次页面生命周期至少校验一次 /auth/me：换后端后不能继续演旧账号。
  if (!auth.sessionVerified) {
    try {
      await auth.fetchMe()
    } catch (error) {
      const authExpired =
        isApiError(error) &&
        (error.code === ERROR_CODE.UNAUTHORIZED || error.code === ERROR_CODE.SESSION_EXPIRED)
      if (authExpired) {
        auth.clear()
        return { path: '/login', query: { redirect: to.fullPath } }
      }
      // 网络或后端异常不清会话，交给页面展示错误与重试。
    }
  }
  // 后端要求改密时只允许进入强制改密页；不能用前端 flag 自行解除。
  if (auth.user?.must_change_password && to.name !== 'account-change-password') {
    return { path: '/account/change-password', query: { forced: '1' } }
  }
  // 后端要求绑定邮箱时（40306）只放行绑定页；绑定页自身不再拦截。
  if (auth.user?.must_bind_email && to.name !== 'account-bind-email') {
    const redirect =
      to.fullPath && to.fullPath !== '/' && !to.fullPath.startsWith('/account/bind-email')
        ? to.fullPath
        : undefined
    return redirect ? { path: '/account/bind-email', query: { redirect } } : { path: '/account/bind-email' }
  }
  if (to.meta.role === 'teacher' && !auth.isTeacher) return { path: '/student' }
  if (to.meta.role === 'student' && !auth.isStudent) return { path: '/teacher' }

  // 学生未入班：班级上下文接口统一 40916，只放行入班相关页面。
  const classFreeRoutes = ['student-no-class', 'student-join']
  if (
    auth.isStudent &&
    !auth.student?.class_id &&
    to.meta.role === 'student' &&
    !classFreeRoutes.includes(String(to.name))
  ) {
    return { path: '/student/no-class' }
  }
  return true
})

router.afterEach((to) => {
  const title = to.meta.title
  document.title = title ? `${title} · 青芽 SproutLearn` : '青芽 SproutLearn'
})

export default router
