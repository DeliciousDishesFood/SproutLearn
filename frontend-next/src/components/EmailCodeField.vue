<script setup lang="ts">
import Icon from '@/components/Icon.vue'

defineProps<{
  cooldown: number
  sending?: boolean
  disabled?: boolean
}>()

const model = defineModel<string>({ default: '' })
const emit = defineEmits<{ send: [] }>()
</script>

<template>
  <div class="code-field">
    <span class="code-field__label">邮箱验证码</span>
    <div class="code-field__row">
      <span class="code-field__box">
        <Icon name="mail" :size="15" />
        <input
          v-model="model"
          type="text"
          inputmode="numeric"
          maxlength="8"
          autocomplete="one-time-code"
          placeholder="邮件里的数字验证码"
          aria-label="邮箱验证码"
        />
      </span>
      <button
        type="button"
        class="code-field__send"
        :disabled="disabled || sending || cooldown > 0"
        @click="emit('send')"
      >
        {{
          sending
            ? '发送中…'
            : cooldown > 0
              ? `${cooldown}s 后重发`
              : '发送验证码'
        }}
      </button>
    </div>
    <span class="code-field__hint">发送验证码会消耗图形验证码；发送后请重新输入一张。</span>
  </div>
</template>

<style scoped>
.code-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.code-field__label {
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.code-field__row {
  display: flex;
  gap: 10px;
}

.code-field__box {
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

.code-field__box:focus-within {
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.code-field__box input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  font-size: var(--text-base);
  color: var(--color-ink);
}

.code-field__send {
  height: 44px;
  flex: none;
  padding: 0 14px;
  border: 0;
  border-radius: var(--radius-md);
  background: var(--color-ink);
  color: var(--color-paper-2);
  font-size: var(--text-xs);
  font-weight: 650;
  white-space: nowrap;
}

.code-field__send:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.code-field__hint {
  font-size: var(--text-2xs);
  line-height: 1.55;
  color: var(--color-ink-3);
}

@media (max-width: 520px) {
  .code-field__row {
    flex-direction: column;
  }

  .code-field__send {
    width: 100%;
  }
}
</style>
