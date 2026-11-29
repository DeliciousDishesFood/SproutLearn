import { createRouter, createWebHistory } from 'vue-router'
import { session } from '@/lib/session'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (to) =>
    to.hash ? { el: to.hash, behavior: 'smooth' } : { top: 0 },
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { bare: true },
    },
    {
      path: '/',
      redirect: () => (session.isLoggedIn.value ? '/workbench' : '/login'),
    },
    {
      path: '/workbench',
      name: 'workbench',
      component: () => import('@/views/WorkbenchView.vue'),
    },
    {
      path: '/course/:id?',
      name: 'course',
      component: () => import('@/views/CourseView.vue'),
    },
    { path: '/:pathMatch(.*)*', redirect: '/workbench' },
  ],
})

router.beforeEach((to) => {
  if (to.name === 'login') {
    if (session.isLoggedIn.value) return { path: '/workbench' }
    return true
  }
  if (!session.isLoggedIn.value) return { path: '/login' }
  return true
})

export default router
