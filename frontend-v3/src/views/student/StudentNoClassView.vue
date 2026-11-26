<script setup lang="ts">
// 学生未加入课程空状态：引导扫码或输入课程邀请码；此页不依赖任何课程上下文接口。
import { useRouter } from 'vue-router'
import { KeyRound, LogOut, ScanLine, Sprout } from 'lucide-vue-next'
import PublicLayout from '@/layouts/PublicLayout.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const auth = useAuthStore()
const ui = useUiStore()
const router = useRouter()

function go(mode: 'code' | 'scan'): void {
  void router.push(mode === 'scan' ? '/student/join?mode=scan' : '/student/join')
}

async function logout(): Promise<void> {
  await auth.logout()
  ui.setCurrentClassId(null)
  await router.replace('/login')
}
</script>

<template>
  <PublicLayout>
    <main class="join-empty">
      <section class="join-empty__card">
        <RouterLink class="join-empty__brand" to="/">
          <span class="join-empty__mark" aria-hidden="true"><Sprout :size="15" /></span>
          <span>青芽 <em>SproutLearn</em></span>
        </RouterLink>

        <p class="join-empty__eyebrow">WELCOME · 还差一步</p>
        <h1>你好，{{ auth.displayName }}</h1>
        <p class="join-empty__lede">
          你还没有加入任何课程。扫描老师提供的课程二维码，或输入 6 位课程邀请码，即可开始练习。
        </p>

        <div class="join-empty__actions">
          <button class="join-entry" type="button" @click="go('scan')">
            <span class="join-entry__icon" aria-hidden="true"><ScanLine :size="18" /></span>
            <span class="join-entry__text">
              <strong>扫码加入课程</strong>
              <em>用手机相机扫描老师的二维码</em>
            </span>
          </button>
          <button class="join-entry" type="button" @click="go('code')">
            <span class="join-entry__icon" aria-hidden="true"><KeyRound :size="18" /></span>
            <span class="join-entry__text">
              <strong>输入邀请码</strong>
              <em>6 位大写字母或数字</em>
            </span>
          </button>
        </div>

        <div class="join-empty__foot">
          <span class="join-empty__account">{{ auth.user?.email || auth.displayName }}</span>
          <button class="login-link" type="button" @click="logout">
            <LogOut :size="13" aria-hidden="true" />退出登录
          </button>
        </div>
      </section>
    </main>
  </PublicLayout>
</template>

<style scoped>
.join-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100dvh;
  padding: 24px 20px calc(24px + env(safe-area-inset-bottom));
  background: var(--stage-cool);
}

.join-empty__card {
  width: 100%;
  max-width: 440px;
  padding: 28px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: var(--surface);
  box-shadow: 0 2px 4px rgba(11, 20, 15, 0.04), 0 24px 56px rgba(11, 20, 15, 0.08);
}

.join-empty__brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--text);
  font-size: 13.5px;
  font-weight: 700;
}

.join-empty__brand em {
  color: var(--text-3);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10px;
  font-style: normal;
  font-weight: 500;
  letter-spacing: 0.06em;
}

.join-empty__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: var(--lime-soft);
  color: var(--lime-text);
}

.join-empty__eyebrow {
  margin: 22px 0 0;
  color: var(--text-3);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
}

.join-empty h1 {
  margin: 8px 0 0;
  font-size: 23px;
  font-weight: 700;
  line-height: 1.25;
}

.join-empty__lede {
  margin: 6px 0 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

.join-empty__actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin-top: 20px;
}

.join-entry {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface);
  text-align: left;
  cursor: pointer;
}

.join-entry:hover {
  border-color: var(--lime);
  background: var(--lime-soft);
}

.join-entry:focus-visible {
  outline: none;
  box-shadow: var(--focus-halo);
}

.join-entry__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: var(--lime-soft);
  color: var(--lime-text);
  flex: 0 0 auto;
}

.join-entry__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.join-entry__text strong {
  font-size: 13.5px;
  font-weight: 600;
}

.join-entry__text em {
  color: var(--muted);
  font-size: 11.5px;
  font-style: normal;
}

.join-empty__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px dashed var(--line);
  font-size: 12px;
}

.join-empty__account {
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
