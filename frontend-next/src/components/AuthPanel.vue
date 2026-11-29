<script setup lang="ts">
import Icon from '@/components/Icon.vue'

withDefaults(
  defineProps<{
    eyebrow: string
    title: string
    subtitle?: string
    width?: 'sm' | 'md'
  }>(),
  { width: 'sm' },
)
</script>

<template>
  <main class="auth-page">
    <header class="auth-page__brand">
      <RouterLink to="/" class="auth-page__mark" aria-label="回到首页">
        <span class="auth-page__logo"><Icon name="leaf" :size="16" :stroke="2" /></span>
        <span class="auth-page__wordmark">青芽<em>SproutLearn</em></span>
      </RouterLink>
      <slot name="aside" />
    </header>

    <section class="auth-panel" :class="`auth-panel--${width}`">
      <header class="auth-panel__head">
        <p class="eyebrow">{{ eyebrow }}</p>
        <h1 class="auth-panel__title">{{ title }}</h1>
        <p v-if="subtitle" class="auth-panel__sub">{{ subtitle }}</p>
      </header>
      <slot />
      <footer v-if="$slots.foot" class="auth-panel__foot">
        <slot name="foot" />
      </footer>
    </section>

    <p class="auth-page__foot">青芽 SproutLearn · 学习看得见</p>
  </main>
</template>

<style scoped>
.auth-page {
  display: flex;
  min-height: 100dvh;
  flex-direction: column;
  align-items: center;
  padding: 26px 20px 34px;
  background:
    radial-gradient(48% 42% at 88% -6%, rgba(154, 230, 0, 0.14), transparent 62%),
    radial-gradient(40% 34% at 4% 100%, rgba(126, 176, 255, 0.18), transparent 66%);
}

.auth-page__brand {
  display: flex;
  width: 100%;
  max-width: 860px;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.auth-page__mark {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.auth-page__logo {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  background: var(--color-graphite);
  color: var(--color-lime);
}

.auth-page__wordmark {
  display: flex;
  align-items: baseline;
  gap: 7px;
  font-size: var(--text-md);
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.auth-page__wordmark em {
  font-size: 9px;
  font-style: normal;
  font-weight: 600;
  letter-spacing: 0.18em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.auth-panel {
  width: 100%;
  margin-top: 7vh;
  border-radius: var(--radius-lg);
  padding: 32px;
  background:
    radial-gradient(120% 80% at 100% 0%, rgba(154, 230, 0, 0.06), transparent 52%),
    rgba(255, 255, 255, 0.78);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.85),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-pop);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
}

.auth-panel--sm {
  max-width: 480px;
}

.auth-panel--md {
  max-width: 620px;
}

.auth-panel__head {
  margin-bottom: 24px;
}

.auth-panel__title {
  margin: 8px 0 0;
  font-size: var(--text-2xl);
  font-weight: 650;
  letter-spacing: -0.04em;
  line-height: 1.15;
  color: var(--color-ink);
}

.auth-panel__sub {
  margin: 10px 0 0;
  font-size: var(--text-sm);
  line-height: 1.7;
  color: var(--color-ink-3);
}

.auth-panel__foot {
  margin-top: 22px;
  border-top: 1px solid var(--color-line-soft);
  padding-top: 16px;
  font-size: var(--text-2xs);
  line-height: 1.7;
  color: var(--color-ink-3);
}

.auth-page__foot {
  margin: auto 0 0;
  padding-top: 26px;
  font-size: var(--text-2xs);
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
}

@media (max-width: 640px) {
  .auth-page {
    padding: 18px 14px 26px;
  }

  .auth-panel {
    margin-top: 4vh;
    border-radius: 24px;
    padding: 22px 18px;
  }

  .auth-panel__title {
    font-size: var(--text-xl);
  }
}
</style>
