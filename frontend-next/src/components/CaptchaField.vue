<script setup lang="ts">
import Icon from '@/components/Icon.vue'
import type { CaptchaResult } from '@/api/types'

defineProps<{
  captcha: CaptchaResult | null
  loading?: boolean
}>()

const model = defineModel<string>({ default: '' })
const emit = defineEmits<{ refresh: [] }>()
</script>

<template>
  <div class="captcha-field">
    <span class="captcha-field__label">
      图形验证码
      <button type="button" class="captcha-field__refresh" :disabled="loading" @click="emit('refresh')">
        <Icon name="refresh" :size="12" />
        换一张
      </button>
    </span>
    <div class="captcha-field__row">
      <span class="captcha-field__box">
        <Icon name="lock" :size="15" />
        <input
          v-model="model"
          type="text"
          inputmode="text"
          maxlength="6"
          autocomplete="off"
          placeholder="输入右侧字符"
          aria-label="图形验证码"
        />
      </span>
      <button
        type="button"
        class="captcha-field__image"
        :aria-label="loading ? '验证码加载中' : '点击刷新验证码'"
        @click="emit('refresh')"
      >
        <span v-if="captcha" v-html="captcha.svg" />
        <span v-else class="captcha-field__empty">{{ loading ? '加载中' : '刷新' }}</span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.captcha-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.captcha-field__label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.captcha-field__refresh {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0;
  border: 0;
  background: transparent;
  font-size: var(--text-2xs);
  font-weight: 600;
  letter-spacing: 0;
  color: var(--color-lime-deep);
  text-transform: none;
}

.captcha-field__row {
  display: flex;
  gap: 10px;
}

.captcha-field__box {
  display: flex;
  flex: 1;
  align-items: center;
  gap: 8px;
  height: 44px;
  padding: 0 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  color: var(--color-ink-3);
}

.captcha-field__box:focus-within {
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.captcha-field__box input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  font-size: var(--text-base);
  color: var(--color-ink);
}

.captcha-field__image {
  display: grid;
  width: 120px;
  height: 44px;
  flex: none;
  place-items: center;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: #fff;
  overflow: hidden;
}

.captcha-field__image :deep(svg) {
  display: block;
  width: 120px;
  height: 40px;
}

.captcha-field__empty {
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}
</style>
