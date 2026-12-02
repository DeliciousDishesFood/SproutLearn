import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { session } from '@/lib/session'
import { installGuards } from '@/router/guards'

/** 学生页：默认套 AppShell；作答类整屏页单独标 bare。 */
function student(title: string, extra: Record<string, unknown> = {}): RouteRecordRaw['meta'] {
  return { title, role: 'student', requiresClass: true, ...extra }
}

/** 教师页：阶段 1 起复用同一个 AppShell，导航由角色驱动。 */
function teacher(title: string): RouteRecordRaw['meta'] {
  return { title, role: 'teacher' }
}

const routes: RouteRecordRaw[] = [
  /* ---------- 公共 / 账号 ---------- */
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { title: '登录', public: true, guestOnly: true, bare: true },
  },
  {
    path: '/forgot-password',
    name: 'forgot-password',
    component: () => import('@/views/ForgotPasswordView.vue'),
    meta: { title: '找回密码', public: true, guestOnly: true, bare: true },
  },
  {
    path: '/register/teacher',
    name: 'register-teacher',
    component: () => import('@/views/RegisterView.vue'),
    meta: { title: '教师注册', public: true, guestOnly: true, bare: true },
  },
  {
    path: '/register/student',
    name: 'register-student',
    component: () => import('@/views/RegisterView.vue'),
    meta: { title: '学生注册', public: true, guestOnly: true, bare: true },
  },
  {
    path: '/join',
    name: 'join',
    redirect: (to) => ({ path: '/join/scan', query: to.query, hash: to.hash }),
    meta: { title: '加入班级', public: true, bare: true },
  },
  {
    path: '/join/scan',
    name: 'join-scan',
    component: () => import('@/views/JoinScanView.vue'),
    meta: { title: '扫码加入', public: true, bare: true },
  },
  {
    path: '/account/change-password',
    name: 'change-password',
    component: () => import('@/views/ChangePasswordView.vue'),
    meta: { title: '修改密码', bare: true },
  },
  {
    path: '/account/bind-email',
    name: 'bind-email',
    component: () => import('@/views/BindEmailView.vue'),
    meta: { title: '绑定邮箱', bare: true },
  },
  {
    path: '/account/rebind-email',
    name: 'rebind-email',
    component: () => import('@/views/BindEmailView.vue'),
    meta: { title: '换绑邮箱', bare: true },
  },
  {
    path: '/kitchen-sink',
    name: 'kitchen-sink',
    component: () => import('@/views/KitchenSinkView.vue'),
    meta: { title: '设计系统', public: true, bare: true },
  },

  /* ---------- 学生 ---------- */
  {
    path: '/student',
    name: 'student-home',
    component: () => import('@/views/WorkbenchView.vue'),
    meta: student('工作台'),
  },
  {
    path: '/student/courses',
    name: 'student-courses',
    component: () => import('@/views/StudentCoursesView.vue'),
    meta: student('我的课程'),
  },
  {
    path: '/student/courses/:classId',
    name: 'student-course',
    component: () => import('@/views/StudentCourseDetailView.vue'),
    meta: student('课程详情'),
  },
  {
    path: '/student/courses/:classId/homework',
    name: 'student-course-homework',
    component: () => import('@/views/StudentHomeworkView.vue'),
    meta: student('课程作业'),
  },
  {
    path: '/student/papers',
    name: 'student-papers',
    component: () => import('@/views/StudentPapersView.vue'),
    meta: student('试卷'),
  },
  {
    // 兼容旧通知深链 /student/papers/{id}，统一收敛到列表并用 ?paper= 自动打开。
    path: '/student/papers/:paperId(\\d+)',
    redirect: (to) => ({
      path: '/student/papers',
      query: { paper: String(to.params.paperId) },
    }),
    meta: student('试卷'),
  },
  {
    path: '/student/attempts/:attemptId',
    name: 'student-attempt',
    component: () => import('@/views/StudentAttemptView.vue'),
    meta: student('作答', { bare: true }),
  },
  {
    path: '/student/attempts/:attemptId/result',
    name: 'student-attempt-result',
    component: () => import('@/views/StudentResultView.vue'),
    meta: student('作答结果'),
  },
  {
    path: '/student/growth',
    name: 'student-growth',
    component: () => import('@/views/StudentGrowthView.vue'),
    meta: student('成长'),
  },
  {
    path: '/student/me',
    alias: ['/student/profile'],
    name: 'student-me',
    component: () => import('@/views/StudentProfileView.vue'),
    meta: { title: '我的', role: 'student' },
  },
  {
    path: '/student/notifications',
    name: 'student-notifications',
    component: () => import('@/views/StudentNotificationsView.vue'),
    meta: { title: '通知', role: 'student' },
  },
  {
    path: '/student/docs',
    name: 'student-docs',
    component: () => import('@/views/StudentDocsView.vue'),
    meta: { title: '文档中心', role: 'student' },
  },
  {
    path: '/student/docs/:slug',
    name: 'student-doc',
    component: () => import('@/views/StudentDocView.vue'),
    meta: { title: '文档', role: 'student' },
  },
  {
    path: '/student/no-class',
    name: 'student-no-class',
    component: () => import('@/views/StudentNoClassView.vue'),
    meta: { title: '未入班', role: 'student', bare: true },
  },
  {
    path: '/student/join',
    name: 'student-join',
    redirect: (to) => ({ path: '/join/scan', query: to.query, hash: to.hash }),
    meta: { title: '加入班级', role: 'student', bare: true },
  },

  /* ---------- 教师 ---------- */
  {
    path: '/teacher',
    name: 'teacher-home',
    component: () => import('@/views/TeacherDashboardView.vue'),
    meta: teacher('教师工作台'),
  },
  {
    path: '/teacher/classes',
    name: 'teacher-classes',
    component: () => import('@/views/TeacherClassesView.vue'),
    meta: teacher('我的班级'),
  },
  {
    path: '/teacher/classes/:classId',
    name: 'teacher-class',
    component: () => import('@/views/TeacherClassDetailView.vue'),
    meta: teacher('班级详情'),
  },
  {
    path: '/teacher/classes/:classId/knowledge',
    name: 'teacher-knowledge',
    component: () => import('@/views/TeacherKnowledgeView.vue'),
    meta: teacher('知识库'),
  },
  {
    path: '/teacher/classes/:classId/knowledge/:docId',
    name: 'teacher-knowledge-doc',
    component: () => import('@/views/TeacherKnowledgeDocView.vue'),
    meta: teacher('文档详情'),
  },
  {
    path: '/teacher/classes/:classId/banks',
    name: 'teacher-banks',
    component: () => import('@/views/TeacherBanksView.vue'),
    meta: teacher('题库'),
  },
  {
    path: '/teacher/classes/:classId/questions',
    name: 'teacher-questions',
    component: () => import('@/views/TeacherQuestionsView.vue'),
    meta: teacher('题目'),
  },
  {
    path: '/teacher/classes/:classId/papers',
    name: 'teacher-papers',
    component: () => import('@/views/TeacherPapersView.vue'),
    meta: teacher('试卷'),
  },
  {
    path: '/teacher/classes/:classId/papers/new',
    name: 'teacher-paper-new',
    component: () => import('@/views/TeacherPaperNewView.vue'),
    meta: teacher('组卷'),
  },
  {
    path: '/teacher/classes/:classId/review',
    name: 'teacher-review',
    redirect: (to) => ({ path: `/teacher/classes/${to.params.classId}/papers` }),
    meta: teacher('批改中心'),
  },
  {
    path: '/teacher/classes/:classId/settings',
    name: 'teacher-class-settings',
    component: () => import('@/views/TeacherClassSettingsView.vue'),
    meta: teacher('班级设置'),
  },
  {
    path: '/teacher/papers',
    name: 'teacher-papers-home',
    component: () => import('@/views/TeacherPapersEntryView.vue'),
    meta: teacher('作业与试卷'),
  },
  {
    path: '/teacher/papers/:paperId',
    name: 'teacher-paper',
    component: () => import('@/views/TeacherPaperDetailView.vue'),
    meta: teacher('试卷详情'),
  },
  {
    path: '/teacher/papers/:paperId/attempts',
    name: 'teacher-paper-attempts',
    component: () => import('@/views/TeacherPaperAttemptsView.vue'),
    meta: teacher('作答列表'),
  },
  {
    path: '/teacher/attempts/:attemptId/result',
    name: 'teacher-attempt-result',
    component: () => import('@/views/TeacherGradingView.vue'),
    meta: teacher('批改复核'),
  },
  {
    path: '/teacher/notifications',
    name: 'teacher-notifications',
    component: () => import('@/views/TeacherNotificationsView.vue'),
    meta: teacher('通知与公告'),
  },
  {
    path: '/teacher/ai-drafts',
    name: 'teacher-ai-drafts',
    component: () => import('@/views/AiDraftsView.vue'),
    meta: teacher('AI 待办'),
  },
  {
    path: '/teacher/ai-workbench',
    name: 'teacher-ai-workbench',
    component: () => import('@/views/AiWorkbenchView.vue'),
    meta: teacher('AI 工作台'),
  },
  {
    path: '/teacher/docs',
    name: 'teacher-docs',
    component: () => import('@/views/TeacherDocsView.vue'),
    meta: teacher('文档中心'),
  },
  {
    path: '/teacher/settings',
    name: 'teacher-settings',
    component: () => import('@/views/TeacherSettingsView.vue'),
    meta: teacher('账号设置'),
  },

  /* ---------- 兼容旧地址（Demo 期链接不失效） ---------- */
  {
    path: '/workbench',
    redirect: (to) => ({ path: '/student', query: to.query, hash: to.hash }),
  },
  {
    path: '/course/:id?',
    name: 'legacy-course',
    component: () => import('@/views/CourseView.vue'),
    meta: { title: '课程', role: 'student', requiresClass: true },
  },

  /* ---------- 根与兜底 ---------- */
  {
    path: '/',
    redirect: () => (session.isLoggedIn.value ? session.roleHome() : '/login'),
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: { title: '页面不存在', public: true, bare: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (to) => {
    if (to.hash) return { el: to.hash, behavior: 'smooth' }
    // AppShell 内部以 .main 为页面滚动容器；裸页仍由 window/root 滚动。
    const scroller = document.querySelector<HTMLElement>('.main')
    if (scroller) {
      scroller.scrollTo({ top: 0 })
      return false
    }
    return { top: 0 }
  },
  routes,
})

installGuards(router)

export default router
