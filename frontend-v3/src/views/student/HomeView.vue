<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Sprout } from 'lucide-vue-next'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import HeatDots from '@/components/ui/HeatDots.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseRadioGroup from '@/components/ui/BaseRadioGroup.vue'
import BaseSelect from '@/components/ui/BaseSelect.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'
import { workbenchApi } from '@/api/workbench'
import { notificationsApi } from '@/api/notifications'
import { reportApi, type ReportFile } from '@/api/report'
import { enrollmentsApi } from '@/api/enrollments'
import { toUserMessage } from '@/api/client'
import type { ActivityDay, MyClassItem, StudentWorkbench } from '@/api/contract'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { useToast } from '@/composables/useToast'
import {
  REPORT_PRESET_OPTIONS,
  downloadBlob,
  presetRange,
  type ReportPreset,
} from '@/utils/report'
import {
  ATTEMPT_STATUS_LABEL,
  formatDateTime,
  formatScore,
  greeting,
  todayLabel,
} from '@/utils/format'

const auth = useAuthStore()
const ui = useUiStore()
const toast = useToast()

const workbench = ref<StudentWorkbench | null>(null)
const activity = ref<ActivityDay[]>([])
const loading = ref(true)
const errorText = ref('')

// ── 学情报告导出：快捷时间范围 + 多课程选择 + 生成结果提示 ─────────
const reportPreset = ref<ReportPreset>('30d')
const reportFrom = ref(presetRange('30d').from)
const reportTo = ref(presetRange('30d').to)
const reportLoading = ref(false)
const myClasses = ref<MyClassItem[]>([])
const reportClassId = ref<number | null>(null)
const reportResult = ref<{ pages: number | null; from: string; to: string; course: string } | null>(null)
const reportUrl = ref('')
const reportFileName = ref('')

watch(reportPreset, (preset) => {
  if (preset === 'custom') return
  const range = presetRange(preset)
  reportFrom.value = range.from
  reportTo.value = range.to
})

const courseOptions = computed(() =>
  myClasses.value.map((item) => ({
    value: item.class_id,
    label: item.course_name
      ? `${item.course_name}${item.class_name ? ` · ${item.class_name}` : ''}`
      : item.class_name ?? `课程 ${item.class_id}`,
  })),
)
const reportCourseLabel = computed(
  () => courseOptions.value.find((item) => item.value === reportClassId.value)?.label ?? '',
)
const switchHint = computed(() =>
  myClasses.value.length > 1 &&
  reportClassId.value !== null &&
  reportClassId.value !== auth.student?.class_id
    ? '所选课程不是当前课程：生成时会先切换课程，页面刷新后自动继续导出。'
    : '',
)

/** 切换课程会让页面按 class_id 重载，待导出参数临时存 sessionStorage 以便续作。 */
const PENDING_EXPORT_KEY = 'sproutlearn.v3.report.pending'

async function loadReportClasses(): Promise<void> {
  try {
    const result = await enrollmentsApi.listMine()
    myClasses.value = result.list.filter((item) => item.status === 1)
    reportClassId.value = auth.student?.class_id ?? myClasses.value[0]?.class_id ?? null
  } catch {
    myClasses.value = []
  }
}

function storeReport(file: ReportFile, from: string, to: string): void {
  if (reportUrl.value) URL.revokeObjectURL(reportUrl.value)
  reportUrl.value = URL.createObjectURL(file.blob)
  reportFileName.value = `学情报告_${from}_${to}.pdf`
  reportResult.value = { pages: file.pages, from, to, course: reportCourseLabel.value }
  downloadBlob(file.blob, reportFileName.value)
}

async function downloadReport(): Promise<void> {
  if (reportLoading.value) return
  if (reportFrom.value > reportTo.value) {
    toast.error('开始日期不能晚于结束日期')
    return
  }
  const from = reportFrom.value
  const to = reportTo.value
  const targetClass = myClasses.value.length > 1 ? reportClassId.value : null
  // 学生报告只针对当前激活课程：选了其他课程时先切换，待重载后自动续作导出。
  if (targetClass !== null && targetClass !== auth.student?.class_id) {
    sessionStorage.setItem(
      PENDING_EXPORT_KEY,
      JSON.stringify({ from, to, class_id: targetClass }),
    )
    toast.info(`正在切换到「${reportCourseLabel.value}」…`)
    await auth.switchClass(targetClass)
    return
  }
  reportLoading.value = true
  errorText.value = ''
  try {
    const file = await reportApi.generate(
      from,
      to,
      targetClass !== null ? { class_id: targetClass } : {},
    )
    storeReport(file, from, to)
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    reportLoading.value = false
  }
}

/** 课程切换重载后继续上次未完成的导出（同一课程才继续）。 */
async function resumePendingExport(): Promise<void> {
  const raw = sessionStorage.getItem(PENDING_EXPORT_KEY)
  if (!raw) return
  sessionStorage.removeItem(PENDING_EXPORT_KEY)
  try {
    const pendingExport = JSON.parse(raw) as { from: string; to: string; class_id: number }
    if (pendingExport.class_id !== auth.student?.class_id) return
    reportFrom.value = pendingExport.from
    reportTo.value = pendingExport.to
    reportPreset.value = 'custom'
    await downloadReport()
  } catch {
    // 续作参数损坏时忽略，不影响正常导出
  }
}

function redownloadReport(): void {
  if (!reportUrl.value) return
  const anchor = document.createElement('a')
  anchor.href = reportUrl.value
  anchor.download = reportFileName.value
  anchor.click()
}

function dismissReport(): void {
  reportResult.value = null
}

onBeforeUnmount(() => {
  if (reportUrl.value) URL.revokeObjectURL(reportUrl.value)
})

const pending = computed(() => workbench.value?.pending_papers ?? workbench.value?.pending ?? [])
const recent = computed(() => workbench.value?.recent_scores ?? workbench.value?.recent ?? [])
const level = computed(() => workbench.value?.level ?? null)
const today = computed(() => workbench.value?.today ?? null)
const capPercent = computed(() => {
  if (!today.value || today.value.cap <= 0) return 0
  return Math.min(100, Math.round((today.value.total_xp / today.value.cap) * 100))
})
const levelPercent = computed(() =>
  Math.min(100, Math.max(0, Math.round(level.value?.progress_pct ?? 0))),
)

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const [summary, activityResult] = await Promise.all([
      workbenchApi.student(),
      workbenchApi.studentActivity(52),
    ])
    workbench.value = summary
    activity.value = activityResult.items ?? activityResult.activity ?? []
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
  try {
    const unread = await notificationsApi.unreadCount()
    ui.setUnreadCount(unread.count)
  } catch {
    // 未读数失败不影响首页
  }
}

onMounted(async () => {
  void load()
  await loadReportClasses()
  await resumePendingExport()
})
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <p class="page-head__crumb">{{ todayLabel() }}<template v-if="auth.student?.class_name"> · {{ auth.student.class_name }}</template></p>
      <h1>{{ greeting() }}，{{ auth.displayName }}</h1>
    </div>
    <div class="page-head__actions">
      <RouterLink class="btn" to="/student/growth">我的成长</RouterLink>
      <RouterLink class="btn btn--primary" to="/student/papers">去练习</RouterLink>
    </div>
  </header>

  <section class="card report-export">
    <header class="card__head">
      <h2>学情报告</h2>
      <span class="card__meta">PDF · 含成绩趋势、薄弱点与改进建议</span>
    </header>
    <div class="report-export__row">
      <BaseRadioGroup
        v-model="reportPreset"
        :options="REPORT_PRESET_OPTIONS"
        size="sm"
        aria-label="报告时间范围"
      />
      <BaseSelect
        v-if="courseOptions.length > 1"
        v-model="reportClassId"
        :options="courseOptions"
        size="sm"
        aria-label="选择要导出的课程"
      />
      <div class="report-export__dates">
        <input
          v-model="reportFrom"
          class="input"
          type="date"
          aria-label="报告开始日期"
          @input="reportPreset = 'custom'"
        />
        <span class="small muted">至</span>
        <input
          v-model="reportTo"
          class="input"
          type="date"
          aria-label="报告结束日期"
          @input="reportPreset = 'custom'"
        />
      </div>
      <BaseButton variant="primary" :loading="reportLoading" @click="downloadReport">
        {{ reportLoading ? '生成中…' : '生成学情报告' }}
      </BaseButton>
    </div>
    <p v-if="switchHint" class="small muted report-export__hint">{{ switchHint }}</p>
    <div v-if="reportResult" class="report-export__result" role="status">
      <div class="report-export__result-main">
        <strong>
          已生成 {{ reportResult.pages ? `${reportResult.pages} 页` : '报告' }}，含成绩趋势与薄弱点
        </strong>
        <span class="small muted">
          <template v-if="reportResult.course">{{ reportResult.course }} · </template>
          {{ reportResult.from }} 至 {{ reportResult.to }} · {{ reportFileName }}
        </span>
      </div>
      <div class="row">
        <BaseButton size="sm" @click="redownloadReport">再次下载</BaseButton>
        <BaseButton size="sm" variant="ghost" @click="dismissReport">关闭</BaseButton>
      </div>
    </div>
  </section>

  <div v-if="errorText" class="notice notice--danger notice--with-action">
    <span>{{ errorText }}</span>
    <BaseButton size="sm" @click="load">重试</BaseButton>
  </div>
  <template v-if="loading">
    <div class="stats">
      <div v-for="index in 4" :key="index" class="skeleton stat-skeleton" />
    </div>
    <BaseSkeleton :count="5" height="18px" />
  </template>

  <template v-else-if="workbench">
    <section class="stats">
      <article class="stat stat--focus">
        <div class="stat__label">
          <span class="stat__icon stat__icon--focus" aria-hidden="true"><Sprout :size="15" /></span>当前等级
        </div>
        <div class="stat__row">
          <span class="stat__value">Lv.{{ level?.level ?? 1 }}</span>
          <span class="stat__delta stat__delta--focus">{{ level?.title ?? '青芽' }}</span>
        </div>
        <div class="stat__focus-progress">
          <span class="progress__bar"><i :style="{ transform: `scaleX(${levelPercent / 100})` }" /></span>
          <span class="stat__focus-note">
            {{ level?.next_min_xp ? `距下一级还需 ${level?.xp_to_next ?? 0} XP` : '已达最高等级' }}
          </span>
        </div>
      </article>
      <article class="stat">
        <div class="stat__label">累计经验</div>
        <div class="stat__row">
          <span class="stat__value">{{ workbench.xp_total }}</span>
          <span class="stat__delta stat__delta--soft">XP</span>
        </div>
      </article>
      <article class="stat">
        <div class="stat__label">连续学习</div>
        <div class="stat__row">
          <span class="stat__value">{{ workbench.streak_days }}</span>
          <span class="stat__delta stat__delta--soft">天</span>
        </div>
      </article>
      <article class="stat">
        <div class="stat__label">今日 XP</div>
        <div class="stat__row">
          <span class="stat__value">{{ today?.total_xp ?? 0 }}</span>
          <span class="stat__delta">上限 {{ today?.cap ?? 0 }}</span>
        </div>
        <div class="progress__bar" style="margin-top: 8px">
          <i :style="{ transform: `scaleX(${capPercent / 100})` }" />
        </div>
      </article>
    </section>

    <section class="card">
      <header class="card__head">
        <h2>待办试卷</h2>
        <RouterLink class="card__link" to="/student/papers">查看全部</RouterLink>
      </header>
      <EmptyState
        v-if="pending.length === 0"
        title="暂无待办"
        action-label="去练习"
        @action="$router.push('/student/papers')"
      />
      <div v-else class="table" style="margin-top: 10px">
        <div class="table__head" aria-hidden="true"><span>试卷</span><span>用途</span><span>截止</span></div>
        <RouterLink
          v-for="paper in pending"
          :key="paper.id"
          class="table__row"
          :to="`/student/papers?paper=${paper.id}`"
        >
          <span class="table__main">
            <strong>{{ paper.title }}</strong>
            <em>{{ paper.question_count }} 题 · {{ paper.duration_minutes > 0 ? `${paper.duration_minutes} 分钟` : '不限时' }}</em>
          </span>
          <span class="table__meta" style="text-align: left">
            {{ paper.kind === 'practice' ? '练习' : paper.kind === 'homework' ? '作业' : '考试' }}
          </span>
          <span class="table__meta">{{ paper.due_at ? `截止 ${formatDateTime(paper.due_at)}` : '不限时' }}</span>
        </RouterLink>
      </div>
    </section>

    <section class="card card--heat">
      <header class="card__head">
        <h2>学习热力</h2>
        <span class="card__meta">最近 52 周</span>
      </header>
      <HeatDots :days="activity" :weeks="52" role="student" />
    </section>

    <section class="card">
      <header class="card__head">
        <h2>最近成绩</h2>
        <RouterLink class="card__link" to="/student/growth">成长记录</RouterLink>
      </header>
      <EmptyState
        v-if="recent.length === 0"
        title="还没有已完成的练习"
        action-label="去练习"
        @action="$router.push('/student/papers')"
      />
      <div v-else class="table" style="margin-top: 10px">
        <div class="table__head" aria-hidden="true"><span>试卷</span><span>得分</span><span>状态</span></div>
        <RouterLink
          v-for="item in recent"
          :key="item.attempt_id"
          class="table__row"
          :to="`/student/attempts/${item.attempt_id}/result`"
        >
          <span class="table__main">
            <strong>{{ item.paper_title }}</strong>
            <em>{{ formatDateTime(item.submitted_at) }}</em>
          </span>
          <span class="table__meta">{{ formatScore(item.total_score) }} / {{ formatScore(item.full_score) }}</span>
          <BaseBadge :tone="item.needs_review ? 'amber' : 'lime'">
            {{ item.needs_review ? '待复核' : ATTEMPT_STATUS_LABEL[item.status] }}
          </BaseBadge>
        </RouterLink>
      </div>
    </section>
  </template>
</template>

<style scoped>
.report-export {
  display: grid;
  gap: 10px;
}

.report-export__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.report-export__dates {
  display: flex;
  align-items: center;
  gap: 6px;
}

/* 自定义下拉默认 width:100%，导出区里按内容宽度显示，避免整行换行。 */
.report-export :deep(.select) {
  width: auto;
  min-width: 240px;
  max-width: 340px;
}

.report-export__hint {
  margin: 0;
}

.report-export__result {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--lime);
  border-radius: 10px;
  background: var(--lime-wash);
}

.report-export__result-main {
  display: grid;
  gap: 2px;
  min-width: 0;
}

@media (max-width: 640px) {
  .report-export__dates {
    width: 100%;
  }

  .report-export__dates .input {
    flex: 1;
    min-width: 0;
  }

  .report-export :deep(.select) {
    width: 100%;
    min-width: 0;
    max-width: none;
  }
}
</style>
