import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { setAuthRedirect } from './api/client'
import { session } from './lib/session'
import './styles.css'

async function bootstrap(): Promise<void> {
  // 拦截器不直接引 router，避免循环依赖；这里注入导航实现。
  setAuthRedirect((path) => {
    void router.replace(path)
  })

  // 先恢复用户，避免守卫在 user 尚未就绪时把已登录用户送回登录页。
  await session.restore()

  createApp(App).use(router).mount('#app')
}

void bootstrap()
