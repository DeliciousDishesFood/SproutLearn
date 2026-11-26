<script setup lang="ts">
// 教师端扫码入班卡片：GET /classes/{id}/enroll-token。
// qr_svg 为 null 时降级展示 join_url 可复制链接；令牌有效期按 ISO 8601(UTC) 本地倒计时。
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Copy, QrCode, RefreshCw } from 'lucide-vue-next'
import BaseButton from '@/components/ui/BaseButton.vue'
import { classesApi } from '@/api/classes'
import { toUserMessage } from '@/api/client'
import { sanitizeQrSvg } from '@/utils/sanitizeSvg'
import { useToast } from '@/composables/useToast'
import type { EnrollTokenResult } from '@/api/contract'

const props = withDefaults(
  defineProps<{
    classId: number
    /** 归档班级不可签发，置灰说明。 */
    disabled?: boolean
  }>(),
  { disabled: false },
)

const toast = useToast()

const data = ref<EnrollTokenResult | null>(null)
const loading = ref(false)
const errorText = ref('')
const remain = ref(0)
let timer: number | null = null

const qrHtml = computed(() => sanitizeQrSvg(data.value?.qr_svg))
const expired = computed(() => data.value !== null && remain.value <= 0)

const remainText = computed(() => {
  if (remain.value <= 0) return '已过期'
  const minutes = Math.floor(remain.value / 60)
  const seconds = remain.value % 60
  return `${minutes}:${String(seconds).padStart(2, '0')} 后过期`
})

function stopTimer(): void {
  if (timer !== null) {
    window.clearInterval(timer)
    timer = null
  }
}

function startCountdown(expiresAt: string): void {
  stopTimer()
  const deadline = Date.parse(expiresAt)
  if (!Number.isFinite(deadline)) {
    remain.value = 0
    return
  }
  const tick = (): void => {
    remain.value = Math.max(0, Math.floor((deadline - Date.now()) / 1000))
    if (remain.value <= 0) stopTimer()
  }
  tick()
  if (remain.value > 0) timer = window.setInterval(tick, 1000)
}

async function load(): Promise<void> {
  if (props.disabled || loading.value) return
  loading.value = true
  errorText.value = ''
  try {
    const result = await classesApi.enrollToken(props.classId)
    data.value = result
    startCountdown(result.expires_at)
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

async function copyLink(): Promise<void> {
  const url = data.value?.join_url
  if (!url) return
  try {
    await navigator.clipboard.writeText(url)
    toast.success('入班链接已复制')
  } catch {
    toast.error('复制失败，请手动长按选择链接')
  }
}

watch(
  () => props.classId,
  () => {
    data.value = null
    remain.value = 0
    stopTimer()
    void load()
  },
)

onMounted(() => {
  void load()
})

onBeforeUnmount(stopTimer)
</script>

<template>
  <section class="qr-card">
    <header class="qr-card__head">
      <span class="qr-card__icon" aria-hidden="true"><QrCode :size="16" /></span>
      <div>
        <h3>扫码入班</h3>
        <p>学生用手机相机扫码，确认后即加入本班；链接随邀请码重置而失效。</p>
      </div>
      <BaseButton size="sm" variant="ghost" :loading="loading" :disabled="disabled" @click="load">
        <RefreshCw :size="14" aria-hidden="true" />刷新
      </BaseButton>
    </header>

    <p v-if="errorText" class="notice notice--danger" role="alert">{{ errorText }}</p>
    <p v-else-if="disabled" class="small muted">班级已归档，暂停签发入班二维码。</p>
    <p v-else-if="loading && !data" class="small muted">正在生成二维码…</p>

    <div v-else-if="data" class="qr-card__body" :class="{ 'is-expired': expired }">
      <div v-if="qrHtml" class="qr-card__img" v-html="qrHtml" />
      <div v-else class="qr-card__fallback">
        <p class="notice notice--warn">
          二维码生成失败，请复制邀请链接发送给学生。
        </p>
        <code class="qr-card__url">{{ data.join_url }}</code>
      </div>

      <div class="qr-card__meta">
        <span :class="['qr-card__timer', { 'is-expired': expired }]">
          {{ expired ? '二维码已过期' : remainText }}
        </span>
        <BaseButton v-if="expired" size="sm" variant="primary" :loading="loading" @click="load">
          <RefreshCw :size="14" aria-hidden="true" />重新生成
        </BaseButton>
        <BaseButton v-else size="sm" :disabled="!data.join_url" @click="copyLink">
          <Copy :size="14" aria-hidden="true" />复制入班链接
        </BaseButton>
      </div>
    </div>

    <div v-else-if="!loading" class="qr-card__fallback">
      <p class="small muted">点击右上角刷新生成入班二维码。</p>
    </div>
  </section>
</template>

<style scoped>
.qr-card {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
}

.qr-card__head {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.qr-card__head > div {
  flex: 1;
  min-width: 0;
}

.qr-card__head h3 {
  font-size: 14px;
  font-weight: 600;
}

.qr-card__head p {
  margin-top: 3px;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.5;
}

.qr-card__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--lime-soft);
  color: var(--lime-text);
  flex: 0 0 auto;
}

.qr-card__body {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
}

.qr-card__img {
  flex: 0 0 148px;
  width: 148px;
  height: 148px;
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
}

.qr-card__img :deep(svg) {
  display: block;
  width: 100%;
  height: 100%;
}

/* 到期：二维码置灰不可扫，只保留「重新生成」出口。 */
.qr-card__body.is-expired .qr-card__img {
  filter: grayscale(1);
  opacity: 0.4;
  pointer-events: none;
}

.qr-card__fallback {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 200px;
}

.qr-card__url {
  display: block;
  padding: 8px 10px;
  border: 1px dashed var(--line);
  border-radius: 8px;
  background: var(--surface-alt);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 11px;
  line-height: 1.5;
  word-break: break-all;
}

.qr-card__meta {
  display: flex;
  flex-direction: column;
  gap: 8px;
  align-items: flex-start;
}

.qr-card__timer {
  color: var(--muted);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 11.5px;
}

.qr-card__timer.is-expired {
  color: var(--danger-text, #b42318);
}
</style>
