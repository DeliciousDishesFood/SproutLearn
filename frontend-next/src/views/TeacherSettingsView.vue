<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { authApi, classesApi } from '@/api'
import type { AuthUser, ClassListItem } from '@/api/types'
import { session } from '@/lib/session'
import { toast } from '@/composables/useToast'

const router = useRouter()

const loading = ref(true)
const errorText = ref('')
const me = ref<AuthUser | null>(null)
const classes = ref<ClassListItem[]>([])
const classesError = ref('')

const initial = computed(() => me.value?.name?.slice(0, 1) ?? '师')
const emailBound = computed(() => me.value?.email_verified === true)
const emailText = computed(() => me.value?.email || '未绑定邮箱')
const totalStudents = computed(() =>
  classes.value.reduce((sum, item) => sum + (item.student_count || 0), 0),
)

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40301) return '当前账号不是教师'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  classesError.value = ''
  const [meResult, classResult] = await Promise.allSettled([
    authApi.me(),
    classesApi.list({ page: 1, page_size: 50 }),
  ])
  if (meResult.status === 'fulfilled') {
    me.value = meResult.value
    session.setUser(meResult.value)
  } else {
    errorText.value = messageOf(meResult.reason, '账号信息加载失败')
  }
  if (classResult.status === 'fulfilled') {
    classes.value = classResult.value.list ?? []
  } else {
    classesError.value = messageOf(classResult.reason, '班级列表加载失败')
  }
  loading.value = false
}

function logout(): void {
  session.logout()
  toast.info('已退出登录')
  void router.replace('/login')
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page page-narrow tsettings">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">ACCOUNT · 账号设置</p>
        <h1 class="page-title">你的教师账号与安全。</h1>
        <p class="page-sub">邮箱用于登录找回与重要通知；修改密码后所有设备都需要重新登录。</p>
      </div>
      <div class="page-actions">
        <RouterLink to="/teacher/docs" class="btn btn--ghost btn--sm">
          文档中心
          <Icon name="arrowUpRight" :size="13" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="tsettings__loading" aria-label="账号信息加载中">
      <span class="tsettings__sk" />
      <span class="tsettings__sk" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">账号信息没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <template v-else-if="me">
      <section class="panel identity reveal" style="--i: 1">
        <span class="identity__avatar">{{ initial }}</span>
        <div class="identity__main">
          <h2 class="identity__name">{{ me.name }}</h2>
          <p class="identity__meta">
            <span class="tone tone--lime">教师</span>
            <span class="mono">账号 #{{ me.id }}</span>
          </p>
        </div>
        <div class="identity__stats">
          <div>
            <span class="identity__value mono">{{ classes.length }}</span>
            <span class="identity__label">班级</span>
          </div>
          <div>
            <span class="identity__value mono">{{ totalStudents }}</span>
            <span class="identity__label">学生</span>
          </div>
        </div>
      </section>

      <section class="panel reveal" style="--i: 2" aria-labelledby="security-title">
        <div class="panel__head">
          <h2 id="security-title" class="panel__title">账号安全</h2>
        </div>

        <ul class="rows">
          <li class="row">
            <span class="row__icon"><Icon name="mail" :size="16" /></span>
            <span class="row__main">
              <span class="row__title">登录邮箱</span>
              <span class="row__sub">{{ emailText }}</span>
            </span>
            <span class="tone" :class="emailBound ? 'tone--lime' : 'tone--warn'">
              {{ emailBound ? '已验证' : '未验证' }}
            </span>
            <RouterLink
              :to="emailBound ? '/account/bind-email?mode=rebind' : '/account/bind-email'"
              class="btn btn--ghost btn--sm"
            >
              {{ emailBound ? '换绑' : '绑定邮箱' }}
            </RouterLink>
          </li>

          <li class="row">
            <span class="row__icon"><Icon name="lock" :size="16" /></span>
            <span class="row__main">
              <span class="row__title">登录密码</span>
              <span class="row__sub">8–32 位，字母 + 数字；修改后旧密码立即失效</span>
            </span>
            <RouterLink to="/account/change-password" class="btn btn--ghost btn--sm">
              修改密码
            </RouterLink>
          </li>

          <li class="row">
            <span class="row__icon"><Icon name="logout" :size="16" /></span>
            <span class="row__main">
              <span class="row__title">退出登录</span>
              <span class="row__sub">清除本机登录状态；不会影响其他设备</span>
            </span>
            <button type="button" class="btn btn--ghost btn--sm row__danger" @click="logout">
              退出
            </button>
          </li>
        </ul>
      </section>

      <section class="panel reveal" style="--i: 3" aria-labelledby="classes-title">
        <div class="panel__head">
          <div>
            <h2 id="classes-title" class="panel__title">我的班级</h2>
            <p class="panel__sub">班级设置里管理邀请码、机器人与成长经验。</p>
          </div>
          <RouterLink to="/teacher/classes" class="card-link">
            全部班级
            <Icon name="arrowRight" :size="13" />
          </RouterLink>
        </div>

        <p v-if="classesError" class="panel__error" role="alert">{{ classesError }}</p>
        <p v-else-if="!classes.length" class="panel__note">还没有班级，先到「我的班级」创建一个。</p>
        <ul v-else class="classes">
          <li v-for="item in classes" :key="item.id" class="class-row">
            <span class="class-row__main">
              <span class="class-row__name">{{ item.course_name || item.class_name }}</span>
              <span class="class-row__meta">
                {{ item.class_name }} · {{ item.student_count }} 名学生 · 班级码
                <span class="mono">{{ item.class_code }}</span>
              </span>
            </span>
            <span class="tone" :class="item.status === 1 ? 'tone--lime' : 'tone--plain'">
              {{ item.status === 1 ? '进行中' : '已归档' }}
            </span>
            <RouterLink :to="`/teacher/classes/${item.id}`" class="btn btn--ghost btn--sm">
              进入
            </RouterLink>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>

<style scoped>
.tsettings__loading {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tsettings__sk {
  height: 160px;
  border-radius: 20px;
  background: var(--color-mist);
}

.panel {
  margin-bottom: 16px;
  border-radius: 22px;
  padding: 20px 22px;
  background: rgba(255, 255, 255, 0.58);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.panel__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 14px;
}

.panel__title {
  margin: 0;
  font-size: 16px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.panel__sub {
  margin: 5px 0 0;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--color-ink-3);
}

.panel__note {
  margin: 0;
  border-radius: 10px;
  padding: 12px;
  background: rgba(19, 26, 21, 0.03);
  font-size: 12px;
  color: var(--color-ink-3);
}

.panel__error {
  margin: 0 0 10px;
  border-radius: 10px;
  padding: 9px 11px;
  background: #fdf0ee;
  font-size: 11.5px;
  color: var(--color-danger);
}

.identity {
  display: flex;
  align-items: center;
  gap: 16px;
}

.identity__avatar {
  display: grid;
  place-items: center;
  width: 58px;
  height: 58px;
  flex: none;
  border-radius: 18px;
  background: var(--color-graphite);
  font-size: 22px;
  font-weight: 650;
  color: var(--color-lime);
}

.identity__main {
  min-width: 0;
  flex: 1;
}

.identity__name {
  margin: 0;
  font-size: 20px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.identity__meta {
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 6px 0 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

.identity__stats {
  display: flex;
  flex: none;
  gap: 18px;
}

.identity__stats div {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.identity__value {
  font-size: 22px;
  font-weight: 650;
  color: var(--color-ink);
}

.identity__label {
  font-size: 10px;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.rows,
.classes {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.row,
.class-row {
  display: flex;
  align-items: center;
  gap: 12px;
  border-radius: 12px;
  padding: 11px 13px;
  background: rgba(19, 26, 21, 0.028);
}

.row__icon {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  flex: none;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.05);
  color: var(--color-ink-2);
}

.row__main,
.class-row__main {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 2px;
}

.row__title,
.class-row__name {
  overflow: hidden;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row__sub,
.class-row__meta {
  overflow: hidden;
  font-size: 10.5px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.row__danger:hover {
  color: var(--color-danger);
}

.card-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-2);
}

.card-link:hover {
  color: var(--color-ink);
}

@media (max-width: 620px) {
  .panel {
    border-radius: 18px;
    padding: 16px;
  }

  .identity {
    flex-wrap: wrap;
  }

  .identity__stats {
    width: 100%;
    justify-content: flex-start;
  }

  .identity__stats div {
    align-items: flex-start;
  }

  .row {
    flex-wrap: wrap;
  }

  .row__main {
    flex-basis: calc(100% - 44px);
  }

  .row .btn {
    margin-left: 44px;
  }

  .class-row {
    flex-wrap: wrap;
  }

  .class-row__main {
    flex-basis: calc(100% - 60px);
  }
}
</style>
