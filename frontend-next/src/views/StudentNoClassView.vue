<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AuthPanel from '@/components/AuthPanel.vue'
import { authApi, classesApi } from '@/api'
import type { MyClassItem } from '@/api/types'
import { session } from '@/lib/session'
import { toast } from '@/composables/useToast'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const classes = ref<MyClassItem[]>([])
const inviteCode = ref('')
const joining = ref(false)
const activatingId = ref<number | null>(null)
const errorText = ref('')
const loadError = ref('')

const archived = computed(() => route.query.reason === 'archived')
const hasClasses = computed(() => classes.value.length > 0)

function friendlyError(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40902) return '邀请码无效或已失效，请找老师确认'
  if (code === 40915) return '你已经在这个班级里了'
  if (code === 40916) return '还没有加入班级，请先使用邀请码'
  if (code === 40305) return '这个班级已归档，暂时不能加入'
  if (code === 42901) return '操作太频繁，请稍后再试'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return (cause as Error)?.message || fallback
}

async function load(): Promise<void> {
  loading.value = true
  loadError.value = ''
  try {
    const result = await classesApi.mine()
    classes.value = result.list ?? []
  } catch (cause) {
    classes.value = []
    loadError.value = friendlyError(cause, '班级信息加载失败')
  } finally {
    loading.value = false
  }
}

async function refreshMe(): Promise<void> {
  try {
    const me = await authApi.me()
    session.setUser(me)
  } catch {
    // 401 由全局拦截器处理；这里不阻断跳转。
  }
}

async function joinByCode(): Promise<void> {
  if (joining.value) return
  const code = inviteCode.value.trim().toUpperCase()
  errorText.value = ''
  if (!/^[A-Z0-9]{6}$/.test(code)) {
    errorText.value = '邀请码是 6 位字母或数字，请检查后重试'
    return
  }
  joining.value = true
  try {
    const result = await classesApi.enroll({ invite_code: code })
    const name = result.enrollment.class_name || '班级'
    await refreshMe()
    if (result.already) {
      toast.info(`你已经在《${name}》里了`)
      await router.replace('/student/courses')
      return
    }
    if (result.activated) {
      toast.success(`已加入《${name}》，开始学习吧`)
      await router.replace('/student')
    } else {
      toast.success(`已加入《${name}》，可在课程页切换`)
      await router.replace('/student/courses')
    }
  } catch (cause) {
    errorText.value = friendlyError(cause, '加入班级失败，请稍后重试')
    await load()
  } finally {
    joining.value = false
  }
}

async function activate(item: MyClassItem): Promise<void> {
  if (activatingId.value !== null) return
  activatingId.value = item.class_id
  errorText.value = ''
  try {
    await session.ensureActiveClass(item.class_id)
    toast.success(`已切换到《${item.course_name || item.class_name || '班级'}》`)
    await router.replace('/student')
  } catch (cause) {
    errorText.value = friendlyError(cause, '切换班级失败，请稍后重试')
  } finally {
    activatingId.value = null
  }
}

function logout(): void {
  session.logout()
  void router.replace('/login')
}

onMounted(() => {
  void load()
})
</script>

<template>
  <AuthPanel
    eyebrow="NO CLASS · 还没有加入班级"
    title="先加入一个班级，再开始学习。"
    :subtitle="
      archived
        ? '你原来的班级已经归档。可以切换到其他班级，或输入老师给的新邀请码。'
        : '作业、课程和成长记录都挂在班级下。加入后，工作台才会出现你的学习内容。'
    "
    width="md"
  >
    <template #aside>
      <button type="button" class="auth-link" @click="logout">
        <Icon name="logout" :size="13" />
        退出登录
      </button>
    </template>

    <div v-if="loading" class="nc-skeleton" aria-label="班级信息加载中">
      <span class="sk-line" style="width: 40%" />
      <span class="sk-line" style="width: 100%; height: 64px" />
    </div>

    <div v-else-if="loadError" class="auth-state" role="alert">
      <Icon name="alert" :size="18" />
      <p>{{ loadError }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="13" />
        重试
      </button>
    </div>

    <template v-else>
      <section v-if="hasClasses" class="nc-section">
        <div class="nc-section__head">
          <h2 class="nc-section__title">你已经在这些班级里</h2>
          <p class="nc-section__sub">选一个作为当前学习空间，课程和作业会按它加载。</p>
        </div>
        <ul class="nc-classes">
          <li v-for="item in classes" :key="item.class_id" class="nc-class">
            <div class="nc-class__body">
              <p class="nc-class__name">{{ item.course_name || item.class_name }}</p>
              <p class="nc-class__meta">
                {{ item.class_name }} · {{ item.teacher_name || '任课老师' }}
                <template v-if="item.roster_no"> · 学号 {{ item.roster_no }}</template>
              </p>
            </div>
            <button
              type="button"
              class="btn btn--ink btn--sm"
              :disabled="activatingId !== null"
              @click="activate(item)"
            >
              {{ activatingId === item.class_id ? '切换中…' : '进入班级' }}
            </button>
          </li>
        </ul>
      </section>

      <section class="nc-section" :class="{ 'nc-section--divided': hasClasses }">
        <div class="nc-section__head">
          <h2 class="nc-section__title">
            {{ hasClasses ? '或者输入新的邀请码' : '输入老师给的邀请码' }}
          </h2>
          <p class="nc-section__sub">邀请码是 6 位字母或数字，入班后自动设为当前班级。</p>
        </div>
        <form class="nc-form" novalidate @submit.prevent="joinByCode">
          <label class="nc-field">
            <span class="nc-field__label">邀请码</span>
            <span class="nc-field__box">
              <Icon name="target" :size="15" />
              <input
                v-model="inviteCode"
                type="text"
                inputmode="text"
                maxlength="6"
                autocomplete="off"
                placeholder="例如 KWRSKE"
                aria-label="班级邀请码"
                @input="inviteCode = inviteCode.toUpperCase(); errorText = ''"
              />
            </span>
          </label>
          <button
            type="submit"
            class="btn btn--primary nc-submit"
            :disabled="joining || inviteCode.trim().length !== 6"
          >
            <span v-if="joining" class="nc-spinner" aria-hidden="true" />
            <span>{{ joining ? '正在加入…' : '加入班级' }}</span>
            <Icon v-if="!joining" name="arrowRight" :size="15" />
          </button>
        </form>
        <p v-if="errorText" class="auth-error" role="alert">
          <Icon name="info" :size="14" />
          {{ errorText }}
        </p>
      </section>

      <section class="nc-help">
        <p class="nc-help__title"><Icon name="info" :size="13" />找不到邀请码？</p>
        <p class="nc-help__text">
          找任课老师要 6 位邀请码，或让老师把班级二维码发给你。扫码入班会先确认登录账号，再写入班级关系。
        </p>
      </section>
    </template>

    <template #foot>
      <p>入班不会改变你的账号密码；如果账号不对，先退出再用正确的学生账号登录。</p>
    </template>
  </AuthPanel>
</template>

<style scoped>
.auth-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 6px 10px;
  border: 0;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: var(--text-2xs);
  font-weight: 600;
  color: var(--color-ink-2);
}

.auth-link:hover {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.nc-skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.nc-section + .nc-section {
  margin-top: 18px;
}

.nc-section--divided {
  border-top: 1px solid var(--color-line-soft);
  padding-top: 20px;
}

.nc-section__head {
  margin-bottom: 12px;
}

.nc-section__title {
  margin: 0;
  font-size: var(--text-md);
  font-weight: 650;
  letter-spacing: -0.01em;
  color: var(--color-ink);
}

.nc-section__sub {
  margin: 4px 0 0;
  font-size: var(--text-2xs);
  line-height: 1.65;
  color: var(--color-ink-3);
}

.nc-classes {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.nc-class {
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 14px;
  padding: 12px 14px;
  background: rgba(19, 26, 21, 0.035);
}

.nc-class__body {
  min-width: 0;
  flex: 1;
}

.nc-class__name {
  overflow: hidden;
  margin: 0;
  font-size: var(--text-base);
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nc-class__meta {
  overflow: hidden;
  margin: 3px 0 0;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nc-form {
  display: flex;
  align-items: flex-end;
  gap: 10px;
}

.nc-field {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 6px;
}

.nc-field__label {
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.nc-field__box {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 44px;
  padding: 0 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  color: var(--color-ink-3);
}

.nc-field__box:focus-within {
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.nc-field__box input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  font-size: var(--text-md);
  font-weight: 650;
  letter-spacing: 0.18em;
  color: var(--color-ink);
  text-transform: uppercase;
}

.nc-submit {
  flex: none;
}

.nc-submit:disabled {
  cursor: not-allowed;
  opacity: 0.42;
  transform: none;
  box-shadow: none;
}

.nc-spinner {
  width: 13px;
  height: 13px;
  border: 1.5px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: nc-spin 0.7s linear infinite;
}

@keyframes nc-spin {
  to {
    transform: rotate(360deg);
  }
}

.auth-error {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 12px 0 0;
  border-radius: 10px;
  padding: 9px 12px;
  background: #fdf0ee;
  color: var(--color-danger);
  font-size: var(--text-xs);
  line-height: 1.55;
}

.auth-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 20px 0;
  text-align: center;
  color: var(--color-ink-2);
}

.auth-state p {
  margin: 0;
  font-size: var(--text-sm);
}

.nc-help {
  margin-top: 20px;
  border-radius: 14px;
  padding: 14px 16px;
  background: rgba(19, 26, 21, 0.03);
}

.nc-help__title {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  font-size: var(--text-xs);
  font-weight: 650;
  color: var(--color-ink-2);
}

.nc-help__text {
  margin: 5px 0 0;
  font-size: var(--text-2xs);
  line-height: 1.7;
  color: var(--color-ink-3);
}

@media (max-width: 560px) {
  .nc-form {
    flex-direction: column;
    align-items: stretch;
  }

  .nc-submit {
    width: 100%;
  }
}
</style>
