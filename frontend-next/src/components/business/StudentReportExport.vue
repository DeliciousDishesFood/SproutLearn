<script setup lang="ts">
// 课程详情内的学情报告导出：时间范围 + PDF 下载与结果提示。
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Icon from '@/components/Icon.vue'
import { reportApi } from '@/api'
import { toast } from '@/composables/useToast'
import {
  REPORT_PRESET_OPTIONS,
  countPdfPages,
  downloadBlob,
  presetRange,
  type ReportPreset,
} from '@/lib/report'

const props = defineProps<{
  classId: number
  courseLabel: string
}>()

const preset = ref<ReportPreset>('30d')
const initial = presetRange('30d')
const from = ref(initial.from)
const to = ref(initial.to)
const loading = ref(false)
const errorText = ref('')
const result = ref<{ pages: number | null; from: string; to: string; fileName: string } | null>(null)
let reportUrl = ''

const activePreset = computed(() => preset.value)

watch(preset, (value) => {
  if (value === 'custom') return
  const range = presetRange(value)
  from.value = range.from
  to.value = range.to
})

function releaseUrl(): void {
  if (reportUrl) {
    URL.revokeObjectURL(reportUrl)
    reportUrl = ''
  }
}

function messageOf(cause: unknown): string {
  const code = (cause as { code?: number })?.code
  if (code === 42901) return '报告生成过于频繁，请稍后再试（每小时最多 5 份）'
  if (code === 40302) return '无权访问该范围，请确认课程仍在读'
  if (code === 40401) return '学生信息不存在，请重新登录后再试'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : '报告生成失败，请稍后重试'
}

function daysBetween(fromValue: string, toValue: string): number {
  const start = Date.parse(`${fromValue}T00:00:00`)
  const end = Date.parse(`${toValue}T00:00:00`)
  return Math.round((end - start) / 86400000)
}

async function generate(): Promise<void> {
  if (loading.value) return
  errorText.value = ''
  if (!from.value || !to.value) {
    errorText.value = '请选择完整的开始与结束日期'
    return
  }
  if (from.value > to.value) {
    errorText.value = '开始日期不能晚于结束日期'
    return
  }
  if (daysBetween(from.value, to.value) > 180) {
    errorText.value = '时间跨度不能超过 180 天'
    return
  }

  const fromValue = from.value
  const toValue = to.value
  loading.value = true
  try {
    const blob = await reportApi.download(fromValue, toValue, props.classId)
    const pages = await countPdfPages(blob)
    const fileName = `学情报告_${props.courseLabel}_${fromValue}_${toValue}.pdf`
    releaseUrl()
    reportUrl = URL.createObjectURL(blob)
    result.value = { pages, from: fromValue, to: toValue, fileName }
    downloadBlob(blob, fileName)
    toast.success('学情报告已开始下载')
  } catch (cause) {
    errorText.value = messageOf(cause)
  } finally {
    loading.value = false
  }
}

function redownload(): void {
  if (!reportUrl || !result.value) return
  const anchor = document.createElement('a')
  anchor.href = reportUrl
  anchor.download = result.value.fileName
  anchor.click()
}

function dismissResult(): void {
  releaseUrl()
  result.value = null
}

onBeforeUnmount(releaseUrl)
</script>

<template>
  <section class="report reveal" style="--i: 3" aria-labelledby="report-title">
    <div class="report__head">
      <div class="report__intro">
        <p class="eyebrow">REPORT · 学情报告</p>
        <h2 id="report-title" class="report__title">把这段时间的成绩趋势带走。</h2>
        <p class="report__sub">
          PDF 含成绩趋势与薄弱点；单次区间不超过 180 天，每小时最多生成 5 份。
        </p>
      </div>

      <div class="report__preset" role="group" aria-label="报告时间范围">
        <button
          v-for="item in REPORT_PRESET_OPTIONS"
          :key="item.value"
          type="button"
          class="report__preset-btn"
          :class="{ 'is-on': activePreset === item.value }"
          :aria-pressed="activePreset === item.value"
          @click="preset = item.value"
        >
          {{ item.label }}
        </button>
      </div>
    </div>

    <div class="report__controls">
      <label class="report__field">
        <span class="report__label">开始</span>
        <input v-model="from" type="date" class="report__date" :max="to" @input="preset = 'custom'" />
      </label>
      <span class="report__dash">至</span>
      <label class="report__field">
        <span class="report__label">结束</span>
        <input v-model="to" type="date" class="report__date" :min="from" @input="preset = 'custom'" />
      </label>
      <button type="button" class="btn btn--ink btn--sm report__go" :disabled="loading" @click="generate">
        <Icon v-if="!loading" name="download" :size="14" />
        <span v-else class="report__spinner" aria-hidden="true" />
        {{ loading ? '生成中…' : '生成学情报告' }}
      </button>
    </div>

    <p v-if="errorText" class="report__error" role="alert">
      <Icon name="alert" :size="14" />
      {{ errorText }}
    </p>

    <div v-if="result" class="report__result" role="status">
      <div class="report__result-main">
        <strong>已生成 {{ result.pages ? `${result.pages} 页` : '报告' }}，含成绩趋势与薄弱点</strong>
        <span class="report__result-meta">
          {{ courseLabel }} · {{ result.from }} 至 {{ result.to }} · {{ result.fileName }}
        </span>
      </div>
      <div class="report__result-actions">
        <button type="button" class="btn btn--ghost btn--sm" @click="redownload">再次下载</button>
        <button type="button" class="btn btn--ghost btn--sm" @click="dismissResult">关闭</button>
      </div>
    </div>
  </section>
</template>

<style scoped>
.report {
  margin-top: 32px;
  border-radius: 24px;
  padding: 22px 24px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.report__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
}

.report__intro {
  min-width: 0;
}

.report__title {
  margin: 8px 0 0;
  font-size: 20px;
  font-weight: 650;
  letter-spacing: -0.03em;
  color: var(--color-ink);
}

.report__sub {
  margin: 7px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.report__preset {
  display: inline-flex;
  flex: none;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
}

.report__preset-btn {
  height: 30px;
  border: 0;
  border-radius: 999px;
  padding: 0 12px;
  background: transparent;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition:
    background var(--dur),
    color var(--dur);
}

.report__preset-btn:hover {
  color: var(--color-ink);
}

.report__preset-btn.is-on {
  background: var(--color-paper-2);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(13, 23, 18, 0.08);
}

.report__controls {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 10px;
  margin-top: 16px;
}

.report__field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.report__label {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.report__date {
  height: 36px;
  border: 0;
  border-radius: 10px;
  padding: 0 10px;
  background: var(--color-paper-2);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--color-ink);
  outline: none;
}

.report__date:focus-visible {
  box-shadow: inset 0 0 0 1px var(--color-ink);
}

.report__dash {
  padding-bottom: 10px;
  font-size: 11px;
  color: var(--color-ink-3);
}

.report__go {
  margin-left: auto;
  gap: 6px;
}

.report__spinner {
  width: 12px;
  height: 12px;
  border: 1.5px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: report-spin 0.7s linear infinite;
}

@keyframes report-spin {
  to {
    transform: rotate(360deg);
  }
}

.report__error {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 12px 0 0;
  border-radius: 10px;
  padding: 9px 11px;
  background: #fdf0ee;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-danger);
}

.report__result {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
  border-radius: 14px;
  padding: 12px 14px;
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px rgba(92, 133, 0, 0.18);
}

.report__result-main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
}

.report__result-main strong {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.report__result-meta {
  overflow-wrap: anywhere;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.report__result-actions {
  display: flex;
  flex: none;
  gap: 6px;
}

@media (max-width: 760px) {
  .report {
    padding: 18px;
  }

  .report__head {
    flex-direction: column;
    align-items: flex-start;
    gap: 12px;
  }

  .report__preset {
    width: 100%;
    overflow-x: auto;
  }

  .report__preset-btn {
    flex: none;
  }

  .report__controls {
    align-items: stretch;
  }

  .report__field {
    flex: 1;
    min-width: 132px;
  }

  .report__date {
    width: 100%;
  }

  .report__go {
    width: 100%;
    margin-left: 0;
    justify-content: center;
  }
}
</style>
