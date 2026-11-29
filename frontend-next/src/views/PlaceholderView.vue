<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { session } from '@/lib/session'

const route = useRoute()
const router = useRouter()

const title = computed(() => (route.meta.title as string | undefined) ?? '页面建设中')
const role = computed(() => route.meta.role)
const roleLabel = computed(() => (role.value === 'teacher' ? '教师端' : role.value === 'student' ? '学生端' : '账号'))

const paramsText = computed(() =>
  Object.entries(route.params)
    .filter(([, value]) => value !== undefined && value !== '')
    .map(([key, value]) => `${key}=${String(value)}`)
    .join(' · '),
)

const queryText = computed(() => {
  const entries = Object.entries(route.query)
  if (!entries.length) return ''
  return entries.map(([key, value]) => `${key}=${Array.isArray(value) ? value.join(',') : String(value ?? '')}`).join(' · ')
})

const paperId = computed(() => {
  const value = route.query.paper
  return Array.isArray(value) ? value[0] : value
})

const home = computed(() => (session.isLoggedIn.value ? session.roleHome() : '/login'))
const homeLabel = computed(() => (session.isLoggedIn.value ? (role.value === 'teacher' ? '教师首页' : '学生首页') : '登录页'))
/** 业务壳内只保留内容卡，避免与 AppShell 出现两套品牌头。 */
const embedded = computed(() => route.meta.bare !== true)
</script>

<template>
  <main class="ph" :class="{ 'ph--embedded': embedded }">
    <header v-if="!embedded" class="ph__top">
      <RouterLink to="/" class="ph__brand" aria-label="青芽首页">
        <span class="ph__mark"><Icon name="leaf" :size="17" :stroke="2" /></span>
        <span class="ph__wordmark">青芽<em>SproutLearn</em></span>
      </RouterLink>
      <span class="ph__stage">阶段 0 · 路由骨架</span>
    </header>

    <section class="ph__card">
      <p class="ph__eyebrow">
        <span class="ph__dot" aria-hidden="true" />
        {{ roleLabel }} · {{ route.path }}
      </p>

      <h1 class="ph__title">{{ title }}</h1>
      <p class="ph__lede">
        路由、角色守卫与接口域已经接通。这个页面会在后续阶段按设计稿实现，现在先确认地址可以直接打开。
      </p>

      <aside v-if="paperId" class="ph__notice">
        <Icon name="info" :size="15" />
        <p>
          已收到 <code>paper={{ paperId }}</code>。阶段 3 的作业页会用它定位并高亮这一份作业。
        </p>
      </aside>

      <dl class="ph__facts">
        <div class="ph__fact">
          <dt>路径</dt>
          <dd><code>{{ route.path }}</code></dd>
        </div>
        <div v-if="paramsText" class="ph__fact">
          <dt>路由参数</dt>
          <dd><code>{{ paramsText }}</code></dd>
        </div>
        <div v-if="queryText" class="ph__fact">
          <dt>查询参数</dt>
          <dd><code>{{ queryText }}</code></dd>
        </div>
        <div class="ph__fact">
          <dt>当前身份</dt>
          <dd>{{ session.user.value?.name ?? '未登录' }}<span v-if="session.user.value"> · {{ roleLabel }}</span></dd>
        </div>
      </dl>

      <div class="ph__actions">
        <RouterLink :to="home" class="ph__primary">
          回到{{ homeLabel }}
          <Icon name="arrowRight" :size="16" />
        </RouterLink>
        <button class="ph__ghost" type="button" @click="router.back()">
          <Icon name="arrowLeft" :size="15" />
          返回上一页
        </button>
      </div>
    </section>

    <footer v-if="!embedded" class="ph__foot">
      <span>青芽 · frontend-next</span>
      <span>5274 · 独立前端，不接主站路由</span>
    </footer>
  </main>
</template>

<style scoped>
.ph {
  display: flex;
  flex-direction: column;
  min-height: 100dvh;
  padding: 22px clamp(18px, 4vw, 46px) 24px;
  background:
    radial-gradient(80% 60% at 100% 0%, rgba(154, 230, 0, 0.12), transparent 60%),
    radial-gradient(70% 60% at 0% 100%, rgba(70, 160, 140, 0.09), transparent 60%),
    var(--color-paper);
}

/* 已套 AppShell 时不再重复整屏背景、品牌头与页脚。 */
.ph--embedded {
  min-height: 0;
  padding: 0;
  background: transparent;
}

.ph--embedded .ph__card {
  margin: 24px auto;
}

.ph__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.ph__brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
}

.ph__mark {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: linear-gradient(145deg, #c9f86c, #9ae600 52%, #b9f046);
  color: #14210a;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 6px 14px -9px rgba(110, 170, 0, 0.8);
}

.ph__wordmark {
  font-size: 15px;
  font-weight: 650;
  letter-spacing: -0.03em;
}

.ph__wordmark em {
  margin-left: 7px;
  font-style: normal;
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.18em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.ph__stage {
  padding: 6px 11px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.55);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--color-ink-3);
}

.ph__card {
  width: min(720px, 100%);
  margin: auto;
  padding: clamp(28px, 5vw, 52px);
  border-radius: 32px;
  background:
    radial-gradient(120% 90% at 100% 0%, rgba(154, 230, 0, 0.09), transparent 52%),
    linear-gradient(165deg, rgba(255, 255, 255, 0.88), rgba(248, 251, 254, 0.7));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.8),
    0 40px 90px -70px rgba(25, 40, 32, 0.5);
  backdrop-filter: blur(18px) saturate(1.05);
  -webkit-backdrop-filter: blur(18px) saturate(1.05);
  animation: ph-in 320ms var(--ease-out) both;
}

.ph__eyebrow {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 16px;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.ph__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-lime);
  box-shadow: 0 0 0 3px var(--color-lime-wash);
}

.ph__title {
  margin: 0;
  font-size: clamp(30px, 4.6vw, 44px);
  font-weight: 650;
  line-height: 1.12;
  letter-spacing: -0.05em;
}

.ph__lede {
  max-width: 52ch;
  margin: 16px 0 0;
  font-size: 13.5px;
  line-height: 1.85;
  color: var(--color-ink-2);
}

.ph__notice {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin: 24px 0 0;
  padding: 12px 14px;
  border-radius: 14px;
  background: var(--color-lime-wash);
  color: var(--color-ink);
}

.ph__notice svg {
  flex: none;
  margin-top: 1px;
  color: var(--color-lime-deep);
}

.ph__notice p {
  margin: 0;
  font-size: 12px;
  line-height: 1.65;
}

.ph__notice code,
.ph__fact code {
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(19, 26, 21, 0.055);
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  font-size: 0.94em;
  color: var(--color-ink);
}

.ph__facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 1px;
  margin: 26px 0 0;
  border: 1px solid var(--color-line-soft);
  border-radius: 16px;
  overflow: hidden;
  background: var(--color-line-soft);
}

.ph__fact {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 13px 15px;
  background: rgba(255, 255, 255, 0.72);
}

.ph__fact dt {
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.13em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.ph__fact dd {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.55;
  color: var(--color-ink);
  word-break: break-all;
}

.ph__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-top: 30px;
}

.ph__primary {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 44px;
  padding: 0 20px;
  border-radius: 999px;
  background: var(--color-lime);
  color: #16200a;
  font-size: 13px;
  font-weight: 650;
  box-shadow: inset 0 0 0 1px rgba(20, 22, 15, 0.08);
  transition:
    background var(--dur),
    transform var(--dur) var(--ease-out);
}

.ph__primary:hover {
  background: var(--color-lime-hi);
  transform: translateY(-1px);
}

.ph__ghost {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 44px;
  padding: 0 17px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.45);
  color: var(--color-ink-2);
  font-size: 12.5px;
  font-weight: 550;
  transition:
    background var(--dur),
    border-color var(--dur),
    color var(--dur);
}

.ph__ghost:hover {
  border-color: rgba(19, 26, 21, 0.24);
  background: #fff;
  color: var(--color-ink);
}

.ph__foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 6px 18px;
  padding-top: 18px;
  font-size: 9.5px;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
}

@keyframes ph-in {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
}

@media (max-width: 560px) {
  .ph {
    padding: 16px 14px 18px;
  }

  .ph--embedded {
    padding: 0;
  }

  .ph--embedded .ph__card {
    margin: 16px auto;
  }

  .ph__stage {
    display: none;
  }

  .ph__card {
    margin-top: 18px;
    padding: 24px 20px;
    border-radius: 24px;
  }

  .ph__facts {
    grid-template-columns: 1fr;
  }

  .ph__primary,
  .ph__ghost {
    flex: 1;
    justify-content: center;
    padding: 0 14px;
  }
}
</style>
