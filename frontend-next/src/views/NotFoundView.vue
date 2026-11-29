<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { session } from '@/lib/session'

const route = useRoute()
const home = computed(() => (session.isLoggedIn.value ? session.roleHome() : '/login'))
const homeLabel = computed(() => (session.isLoggedIn.value ? '回到首页' : '去登录'))
</script>

<template>
  <main class="nf">
    <div class="nf__card">
      <span class="nf__code">404</span>
      <p class="nf__eyebrow">PAGE NOT FOUND · 页面不存在</p>
      <h1 class="nf__title">这株芽还没长出来。</h1>
      <p class="nf__lede">
        地址 <code>{{ route.fullPath }}</code> 没有对应的页面。可能是链接写错了，也可能这一页还在后续阶段里。
      </p>
      <div class="nf__actions">
        <RouterLink :to="home" class="nf__primary">
          {{ homeLabel }}
          <Icon name="arrowRight" :size="16" />
        </RouterLink>
        <RouterLink to="/login" class="nf__ghost">登录页</RouterLink>
      </div>
    </div>
  </main>
</template>

<style scoped>
.nf {
  display: grid;
  place-items: center;
  min-height: 100dvh;
  padding: 24px;
  background:
    radial-gradient(70% 60% at 50% 0%, rgba(154, 230, 0, 0.14), transparent 62%),
    var(--color-paper);
}

.nf__card {
  width: min(560px, 100%);
  padding: clamp(30px, 6vw, 54px);
  border-radius: 32px;
  background: linear-gradient(165deg, rgba(255, 255, 255, 0.9), rgba(248, 251, 254, 0.72));
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.8),
    0 40px 90px -70px rgba(25, 40, 32, 0.5);
  text-align: left;
}

.nf__code {
  display: inline-block;
  font-family: var(--font-serif);
  font-size: clamp(52px, 12vw, 84px);
  font-weight: 650;
  line-height: 1;
  letter-spacing: -0.06em;
  color: var(--color-lime-deep);
  opacity: 0.45;
}

.nf__eyebrow {
  margin: 16px 0 0;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  color: var(--color-ink-3);
}

.nf__title {
  margin: 10px 0 0;
  font-size: clamp(26px, 5vw, 36px);
  font-weight: 650;
  line-height: 1.18;
  letter-spacing: -0.04em;
}

.nf__lede {
  margin: 14px 0 0;
  font-size: 13px;
  line-height: 1.8;
  color: var(--color-ink-2);
}

.nf__lede code {
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(19, 26, 21, 0.055);
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, monospace);
  font-size: 0.94em;
  color: var(--color-ink);
  word-break: break-all;
}

.nf__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 28px;
}

.nf__primary {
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
  transition: background var(--dur);
}

.nf__primary:hover {
  background: var(--color-lime-hi);
}

.nf__ghost {
  display: inline-flex;
  align-items: center;
  height: 44px;
  padding: 0 18px;
  border: 1px solid var(--color-line);
  border-radius: 999px;
  color: var(--color-ink-2);
  font-size: 12.5px;
  font-weight: 550;
  transition:
    background var(--dur),
    color var(--dur);
}

.nf__ghost:hover {
  background: #fff;
  color: var(--color-ink);
}
</style>
