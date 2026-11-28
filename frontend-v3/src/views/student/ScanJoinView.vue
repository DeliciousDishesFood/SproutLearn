<script setup lang="ts">
// 扫码加入课程落地页：/join/scan?token=...；必须用户二次确认后才 POST confirm=true。
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AlertTriangle, CheckCircle2, ScanLine, Sprout } from 'lucide-vue-next'
import PublicLayout from '@/layouts/PublicLayout.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { courseNameOf, enrollmentsApi } from '@/api/enrollments'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { toUserMessage } from '@/api/client'
import { useToast } from '@/composables/useToast'

const auth = useAuthStore()
const ui = useUiStore()
const route = useRoute()
const router = useRouter()
const toast = useToast()

const token = computed(() => {
  const raw = route.query.token
  return typeof raw === 'string' ? raw.trim() : ''
})
const confirming = ref(false)
const loading = ref(false)
const errorText = ref('')
const doneText = ref('')

async function confirm(): Promise<void> {
  if (loading.value || !token.value) return
  loading.value = true
  errorText.value = ''
  try {
    const result = await enrollmentsApi.enrollByQr({ token: token.value, confirm: true })
    // 学生端只展示课程名，不暴露教学班名。
    const name = (await courseNameOf(result.enrollment.class_id)) || '该课程'
    const no = result.enrollment.roster_no ? `，学号 ${result.enrollment.roster_no}` : ''
    doneText.value = result.already
      ? `你已在该课程：${name}${no}`
      : `已加入 ${name}${no}`
    toast.success(doneText.value)
    try {
      await auth.fetchMe()
    } catch {
      // 拉取失败不阻断，路由守卫会兜底
    }
    if (auth.student?.class_id) ui.setCurrentClassId(auth.student.class_id)
    await router.replace('/student')
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

function backHome(): void {
  void router.replace(auth.isTeacher ? '/teacher' : '/student')
}

function goLogin(): void {
  void router.replace({ path: '/login', query: { redirect: route.fullPath } })
}

onMounted(() => {
  // 登录后回跳（token 仍在 URL 上）直接进入确认层，不要求用户重新扫码。
  if (token.value && auth.isLoggedIn) confirming.value = true
})
</script>

<template>
  <PublicLayout>
    <main class="scan-page">
      <section class="scan-page__card">
        <RouterLink class="scan-page__brand" to="/">
          <span class="scan-page__mark" aria-hidden="true"><Sprout :size="15" /></span>
          <span>青芽 <em>SproutLearn</em></span>
        </RouterLink>

        <span class="scan-page__icon" aria-hidden="true"><ScanLine :size="22" /></span>
        <h1>扫码加入课程</h1>

        <template v-if="!token">
          <p class="scan-page__lede">链接里没有加入凭证，可能已被截断。</p>
          <p class="notice notice--danger" role="alert">
            <AlertTriangle :size="14" aria-hidden="true" />请重新扫描老师提供的二维码，或改用课程邀请码。
          </p>
          <div class="scan-page__actions">
            <BaseButton variant="primary" type="button" @click="backHome">返回学习台</BaseButton>
            <BaseButton type="button" @click="router.push('/student/join')">输入邀请码</BaseButton>
          </div>
        </template>

        <template v-else-if="!auth.isLoggedIn">
          <p class="scan-page__lede">加入课程需要先登录学生账号。</p>
          <div class="scan-page__actions">
            <BaseButton variant="primary" type="button" @click="goLogin">去登录</BaseButton>
          </div>
        </template>

        <template v-else>
          <p class="scan-page__lede">
            你正在通过老师的二维码加入课程。确认后会立即切换到这个课程，并回到学习台。
          </p>

          <div v-if="!confirming && !doneText" class="scan-page__actions">
            <BaseButton variant="primary" type="button" @click="confirming = true">
              <ScanLine :size="15" aria-hidden="true" />确认加入
            </BaseButton>
            <BaseButton type="button" @click="backHome">先不加入</BaseButton>
          </div>

          <div v-else class="scan-page__confirm">
            <p class="scan-page__confirm-title"><CheckCircle2 :size="15" aria-hidden="true" />确认加入该课程？</p>
            <p class="small muted">此操作会把当前课程切换为二维码对应课程，可随时退出或切回原课程。</p>
            <p v-if="errorText" class="form-error" role="alert">{{ errorText }}</p>
            <div class="scan-page__actions">
              <BaseButton variant="primary" type="button" :loading="loading" @click="confirm">
                确认加入
              </BaseButton>
              <BaseButton type="button" :disabled="loading" @click="confirming = false">取消</BaseButton>
            </div>
          </div>

          <p v-if="doneText" class="scan-page__done" role="status">{{ doneText }}</p>
        </template>

        <p class="scan-page__foot">
          遇到「二维码已失效」？请让老师在「邀请码」页签点击刷新后再扫。
        </p>
      </section>
    </main>
  </PublicLayout>
</template>

<style scoped>
.scan-page {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 100dvh;
  padding: 24px 20px calc(24px + env(safe-area-inset-bottom));
  background: var(--stage-cool);
}

.scan-page__card {
  width: 100%;
  max-width: 430px;
  padding: 26px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: var(--surface);
  box-shadow: 0 2px 4px rgba(11, 20, 15, 0.04), 0 24px 56px rgba(11, 20, 15, 0.08);
}

.scan-page__brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--text);
  font-size: 13.5px;
  font-weight: 700;
}

.scan-page__brand em {
  color: var(--text-3);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10px;
  font-style: normal;
  font-weight: 500;
  letter-spacing: 0.06em;
}

.scan-page__mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: var(--lime-soft);
  color: var(--lime-text);
}

.scan-page__icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  margin-top: 22px;
  border-radius: 12px;
  background: var(--lime-soft);
  color: var(--lime-text);
}

.scan-page h1 {
  margin: 10px 0 0;
  font-size: 22px;
  font-weight: 700;
}

.scan-page__lede {
  margin: 6px 0 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
}

.scan-page__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 18px;
}

.scan-page__confirm {
  margin-top: 16px;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-alt);
}

.scan-page__confirm-title {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0 0 4px;
  font-size: 13px;
  font-weight: 600;
}

.scan-page__done {
  margin-top: 16px;
  color: var(--lime-text);
  font-size: 13px;
  font-weight: 600;
}

.scan-page__foot {
  margin: 18px 0 0;
  padding-top: 14px;
  border-top: 1px dashed var(--line);
  color: var(--muted);
  font-size: 11.5px;
  line-height: 1.6;
}
</style>
