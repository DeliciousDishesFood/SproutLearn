<script setup lang="ts">
// 学生登录后加入课程：邀请码 POST /me/enrollments；扫码入口指引到 /join/scan。
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, KeyRound, ScanLine, Sprout } from 'lucide-vue-next'
import PublicLayout from '@/layouts/PublicLayout.vue'
import BaseField from '@/components/ui/BaseField.vue'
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

const mode = computed<'code' | 'scan'>(() => (route.query.mode === 'scan' ? 'scan' : 'code'))
const inviteCode = ref('')
const rosterNo = ref('')
const loading = ref(false)
const errorText = ref('')

function onCodeInput(event: Event): void {
  const value = (event.target as HTMLInputElement).value
    .replace(/[^A-Za-z0-9]/g, '')
    .toUpperCase()
    .slice(0, 6)
  inviteCode.value = value
  errorText.value = ''
}

async function submit(): Promise<void> {
  if (loading.value) return
  errorText.value = ''
  if (inviteCode.value.length !== 6) {
    errorText.value = '请输入 6 位邀请码'
    return
  }
  loading.value = true
  try {
    const result = await enrollmentsApi.enrollByInvite({
      invite_code: inviteCode.value,
      roster_no: rosterNo.value.trim() || undefined,
    })
    // 学生端只展示课程名，不暴露教学班名。
    const name = (await courseNameOf(result.enrollment.class_id)) || '该课程'
    const no = result.enrollment.roster_no ? ` · 学号 ${result.enrollment.roster_no}` : ''
    if (result.already) {
      toast.info(`你已在该课程：${name}`)
    } else {
      toast.success(`已加入 ${name}${no}`)
    }
    // 课程权威值统一以 /auth/me 为准；守卫会兜住未加入课程的异常分支。
    try {
      await auth.fetchMe()
    } catch {
      // ignore
    }
    if (auth.student?.class_id) ui.setCurrentClassId(auth.student.class_id)
    await router.replace('/student')
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

function toScan(): void {
  void router.replace('/student/join?mode=scan')
}

function toCode(): void {
  void router.replace('/student/join')
}
</script>

<template>
  <PublicLayout>
    <main class="login">
      <section class="login-story">
        <RouterLink class="brand" to="/">
          <span class="brand__mark" aria-hidden="true"><Sprout :size="19" /></span>
          <span class="brand__text">青芽 <em>SproutLearn</em></span>
        </RouterLink>
        <div class="story">
          <p class="eyebrow">JOIN COURSE</p>
          <h1>加入课程，<br />开始今天的练习。</h1>
          <p class="story__lede">加入后可同时属于多门课程，并在学习台随时切换；历史学习数据随账号保留。</p>
          <ul class="story__list">
            <li><i></i>加入后立即可见课程作业与待办</li>
            <li><i></i>退出课程不会删除历史成绩与经验</li>
            <li><i></i>重复输入同一邀请码不会报错</li>
          </ul>
        </div>
      </section>

      <section class="login-form-wrap">
        <form v-if="mode === 'code'" class="login-card" novalidate @submit.prevent="submit">
          <header class="login-card__head">
            <h2>输入邀请码</h2>
            <p>6 位大写字母或数字，向课程老师索取。</p>
          </header>

          <BaseField label="邀请码">
            <input
              :value="inviteCode"
              type="text"
              inputmode="text"
              maxlength="6"
              autocomplete="off"
              autocapitalize="characters"
              spellcheck="false"
              placeholder="例如 A1B2C3"
              @input="onCodeInput"
            />
          </BaseField>

          <BaseField label="课程内序号（选填）" hint="老师要求填写时再填，用于课程内识别">
            <input v-model="rosterNo" type="text" maxlength="32" autocomplete="off" placeholder="如 20260107" />
          </BaseField>

          <p v-if="errorText" class="form-error" role="alert">{{ errorText }}</p>

          <BaseButton variant="primary" type="submit" :loading="loading">
            <KeyRound :size="15" aria-hidden="true" />加入课程
          </BaseButton>

          <div class="login-links">
            <button class="login-link" type="button" @click="toScan">
              <ScanLine :size="13" aria-hidden="true" />改用扫码加入课程
            </button>
            <RouterLink class="login-link" to="/student">返回学习台</RouterLink>
          </div>
        </form>

        <div v-else class="login-card">
          <header class="login-card__head">
            <h2>扫码加入课程</h2>
            <p>二维码由老师在「邀请码」页签生成。</p>
          </header>

          <div class="scan-hint">
            <span class="scan-hint__icon" aria-hidden="true"><ScanLine :size="22" /></span>
            <ol class="scan-hint__steps">
              <li>用手机相机或微信扫描老师提供的二维码</li>
              <li>确认课程名称与学号后点击「确认加入」</li>
              <li>加入成功后自动回到学习台</li>
            </ol>
          </div>

          <p class="small muted">
            已经用相机打开加入链接？直接完成确认即可；若二维码提示失效，请让老师刷新后重新扫码。
          </p>

          <BaseButton variant="primary" type="button" @click="toCode">
            <ArrowLeft :size="15" aria-hidden="true" />返回输入邀请码
          </BaseButton>
        </div>
      </section>
    </main>
  </PublicLayout>
</template>

<style scoped>
.scan-hint {
  display: flex;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-alt);
}

.scan-hint__icon {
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

.scan-hint__steps {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding-left: 16px;
  color: var(--text);
  font-size: 12.5px;
  line-height: 1.55;
}
</style>
