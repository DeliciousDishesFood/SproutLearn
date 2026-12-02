<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { classesApi, papersApi } from '@/api'
import type {
  ClassDetail,
  ClassScores,
  ClassStudentRow,
  EnrollTokenResult,
  InviteCodeResult,
  PaperListItem,
} from '@/api/types'
import { toast } from '@/composables/useToast'
import { uiStore } from '@/stores/ui'
import { copyText } from '@/utils/clipboard'
import {
  dueText,
  formatDate,
  formatDateTime,
  paperKindLabel,
  paperStatusLabel,
} from '@/lib/format'

const route = useRoute()
const classId = computed(() => Number(route.params.classId))

const loading = ref(true)
const errorText = ref('')
const detail = ref<ClassDetail | null>(null)
const papers = ref<PaperListItem[]>([])
const paperTotal = ref(0)
const students = ref<ClassStudentRow[]>([])
const studentTotal = ref(0)
const scores = ref<ClassScores | null>(null)
const invite = ref<InviteCodeResult | null>(null)
const inviteLoading = ref(false)

const resetOpen = ref(false)
const resetting = ref(false)
const copying = ref(false)

const qrOpen = ref(false)
const qr = ref<EnrollTokenResult | null>(null)
const qrLoading = ref(false)
const qrCopying = ref(false)
const qrError = ref('')
const qrErrorCode = ref<number | null>(null)
const nowTick = ref(Date.now())
let qrLastRequestAt = 0
let qrClock: ReturnType<typeof setInterval> | null = null
const reopenQrAfterReset = ref(false)

const averageRate = computed(() => Math.round((scores.value?.average_rate ?? 0) * 100))
const isArchived = computed(() => detail.value?.status !== 1)
const qrExpiresAt = computed(() => {
  const raw = qr.value?.expires_at
  if (!raw) return 0
  const parsed = Date.parse(raw)
  return Number.isFinite(parsed) ? parsed : 0
})
const qrSecondsLeft = computed(() =>
  qrExpiresAt.value ? Math.max(0, Math.ceil((qrExpiresAt.value - nowTick.value) / 1000)) : 0,
)
const qrExpired = computed(() => Boolean(qr.value) && qrSecondsLeft.value <= 0)
const qrCountdown = computed(() => {
  if (!qr.value) return '—'
  if (qrExpired.value) return '已过期'
  const minutes = Math.floor(qrSecondsLeft.value / 60)
  const seconds = qrSecondsLeft.value % 60
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
})

const recentPapers = computed(() => papers.value.slice(0, 6))

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40302) return '这个班级不属于当前账号'
  if (code === 40401 || code === 40400) return '班级不存在或已删除'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    detail.value = await classesApi.detail(classId.value)
    uiStore.setTeacherClass(classId.value)
  } catch (cause) {
    detail.value = null
    errorText.value = messageOf(cause, '班级加载失败')
    loading.value = false
    return
  }

  const [paperResult, studentResult, scoreResult, inviteResult] = await Promise.allSettled([
    papersApi.list(classId.value, { page: 1, page_size: 50 }),
    classesApi.students(classId.value, { page: 1, page_size: 50 }),
    classesApi.scores(classId.value),
    classesApi.inviteCode(classId.value),
  ])

  papers.value = paperResult.status === 'fulfilled' ? (paperResult.value.list ?? []) : []
  paperTotal.value = paperResult.status === 'fulfilled' ? paperResult.value.total : papers.value.length
  students.value = studentResult.status === 'fulfilled' ? (studentResult.value.list ?? []) : []
  studentTotal.value =
    studentResult.status === 'fulfilled' ? studentResult.value.total : students.value.length
  scores.value = scoreResult.status === 'fulfilled' ? scoreResult.value : null

  // 40401 = 当前没有有效邀请码，是正常空态，不弹错误。
  invite.value =
    inviteResult.status === 'fulfilled' ? inviteResult.value : null

  loading.value = false
}

async function generateInvite(): Promise<void> {
  if (inviteLoading.value || isArchived.value) return
  inviteLoading.value = true
  try {
    invite.value = await classesApi.resetInviteCode(classId.value)
    qr.value = null
    toast.success('已生成新的邀请码')
    resetOpen.value = false
    if (reopenQrAfterReset.value) {
      reopenQrAfterReset.value = false
      qrOpen.value = true
      await loadQr(true)
    }
  } catch (cause) {
    toast.error(messageOf(cause, '生成邀请码失败'))
  } finally {
    inviteLoading.value = false
  }
}

function qrErrorMessage(cause: unknown): string {
  const code = (cause as { code?: number })?.code
  if (code === 42901) return '二维码签发过于频繁，请等待 60 秒后再试（42901）'
  if (code === 40401) return '当前没有有效邀请码，请先重置邀请码（40401）'
  if (code === 40305) return '班级已归档，恢复后才能生成入班二维码（40305）'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动（-1）'
  return cause instanceof Error && cause.message ? cause.message : '二维码加载失败'
}

/** 只读接口：loading 期间不重复请求，成功后 2 秒内忽略重复点击。 */
async function loadQr(force = false): Promise<void> {
  if (qrLoading.value || isArchived.value) return
  const now = Date.now()
  if (!force && now - qrLastRequestAt < 2000) return
  qrLastRequestAt = now
  qrLoading.value = true
  qrError.value = ''
  qrErrorCode.value = null
  try {
    qr.value = await classesApi.enrollToken(classId.value)
    nowTick.value = Date.now()
  } catch (cause) {
    qrErrorCode.value = (cause as { code?: number })?.code ?? -1
    qrError.value = qrErrorMessage(cause)
  } finally {
    qrLoading.value = false
  }
}

function openQr(): void {
  if (isArchived.value) return
  qrOpen.value = true
  nowTick.value = Date.now()
  if (!qr.value || qrExpired.value) void loadQr(true)
}

async function copyQrUrl(): Promise<void> {
  if (!qr.value?.join_url || qrCopying.value) return
  qrCopying.value = true
  try {
    if (await copyText(qr.value.join_url)) {
      toast.success('入班链接已复制')
    } else {
      toast.error('复制失败，请手动选择链接')
    }
  } finally {
    qrCopying.value = false
  }
}

function openQrWindow(): void {
  if (!qr.value?.join_url || qrExpired.value) return
  window.open(qr.value.join_url, '_blank', 'noopener,noreferrer')
}

function resetForQr(): void {
  qrOpen.value = false
  resetOpen.value = true
  reopenQrAfterReset.value = true
}

function openReset(): void {
  reopenQrAfterReset.value = false
  resetOpen.value = true
}

function cancelReset(): void {
  reopenQrAfterReset.value = false
  resetOpen.value = false
}

async function copyInvite(): Promise<void> {
  if (!invite.value?.invite_code || copying.value) return
  copying.value = true
  try {
    if (await copyText(invite.value.invite_code)) {
      toast.success('邀请码已复制')
    } else {
      toast.error('复制失败，请手动选择邀请码')
    }
  } finally {
    copying.value = false
  }
}

function statusOfStudent(row: ClassStudentRow): string {
  if (row.status !== 1) return '已停用'
  if (row.must_change_password) return '待改密'
  return '在读'
}

onMounted(() => {
  void load()
})

watch(qrOpen, (open) => {
  if (open) {
    nowTick.value = Date.now()
    if (!qrClock) {
      qrClock = setInterval(() => {
        nowTick.value = Date.now()
      }, 1000)
    }
  } else if (qrClock) {
    clearInterval(qrClock)
    qrClock = null
  }
})

onBeforeUnmount(() => {
  if (qrClock) clearInterval(qrClock)
})
</script>

<template>
  <div class="page class-detail">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/teacher/classes">我的班级</RouterLink>
      <span class="crumb__sep">/</span>
      <span>{{ detail?.class_name || '班级详情' }}</span>
    </nav>

    <div v-if="loading" class="detail-loading" aria-label="班级加载中">
      <span class="sk-line" style="width: 30%; height: 22px" />
      <span class="sk-line" style="width: 52%; height: 34px" />
      <div class="detail-loading__row">
        <span class="detail-loading__panel" />
        <span class="detail-loading__panel" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">班级没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <div class="detail-actions">
        <button type="button" class="btn btn--ink btn--sm" @click="load">
          <Icon name="refresh" :size="14" />重新加载
        </button>
        <RouterLink to="/teacher/classes" class="btn btn--ghost btn--sm">回到班级列表</RouterLink>
      </div>
    </div>

    <template v-else-if="detail">
      <header class="class-hero reveal" style="--i: 1">
        <div class="class-hero__main">
          <div class="class-hero__top">
            <span class="class-hero__code mono">{{ detail.class_code }}</span>
            <span class="tone" :class="isArchived ? 'tone--plain' : 'tone--lime'">
              {{ isArchived ? '已归档' : '进行中' }}
            </span>
          </div>
          <h1 class="class-hero__title">{{ detail.class_name }}</h1>
          <p class="class-hero__course">{{ detail.course_name }}</p>
          <p class="class-hero__meta">创建于 {{ formatDate(detail.created_at) }} · 学生数 {{ detail.student_count }}</p>
        </div>

        <div class="class-hero__stats">
          <div class="class-stat">
            <span class="class-stat__value mono">{{ studentTotal }}</span>
            <span class="class-stat__label">学生</span>
          </div>
          <div class="class-stat">
            <span class="class-stat__value mono">{{ paperTotal }}</span>
            <span class="class-stat__label">试卷</span>
          </div>
          <div class="class-stat">
            <span class="class-stat__value mono">{{ detail.doc_count }}</span>
            <span class="class-stat__label">资料</span>
          </div>
        </div>

        <div class="class-hero__actions">
          <RouterLink
            v-if="!isArchived"
            :to="`/teacher/classes/${classId}/papers/new`"
            class="btn btn--ink btn--sm"
          >
            <Icon name="plus" :size="14" />
            新建试卷
          </RouterLink>
          <RouterLink :to="`/teacher/classes/${classId}/papers`" class="btn btn--ghost btn--sm">
            全部试卷
          </RouterLink>
        </div>
        <span class="class-hero__index" aria-hidden="true">CL</span>
      </header>

      <nav class="class-tools reveal" style="--i: 2" aria-label="班级工具">
        <RouterLink :to="`/teacher/classes/${classId}/banks`" class="class-tool">
          <span class="class-tool__icon"><Icon name="layers" :size="16" /></span>
          <span class="class-tool__main">
            <b>题库</b>
            <small>{{ detail.course_name }} · 导入、编辑、讲评</small>
          </span>
          <Icon name="chevronRight" :size="14" class="class-tool__chev" />
        </RouterLink>
        <RouterLink :to="`/teacher/classes/${classId}/knowledge`" class="class-tool">
          <span class="class-tool__icon"><Icon name="book" :size="16" /></span>
          <span class="class-tool__main">
            <b>知识库</b>
            <small>{{ detail.doc_count }} 份资料 · 上传与切片</small>
          </span>
          <Icon name="chevronRight" :size="14" class="class-tool__chev" />
        </RouterLink>
        <button
          type="button"
          class="class-tool class-tool--action"
          :disabled="isArchived"
          @click="openQr"
        >
          <span class="class-tool__icon"><Icon name="send" :size="16" /></span>
          <span class="class-tool__main">
            <b>邀请学生</b>
            <small>入班二维码 · 链接 · 有效期</small>
          </span>
          <Icon name="chevronRight" :size="14" class="class-tool__chev" />
        </button>
        <RouterLink :to="`/teacher/classes/${classId}/settings`" class="class-tool">
          <span class="class-tool__icon"><Icon name="edit" :size="16" /></span>
          <span class="class-tool__main">
            <b>班级设置</b>
            <small>名称、状态与归档</small>
          </span>
          <Icon name="chevronRight" :size="14" class="class-tool__chev" />
        </RouterLink>
      </nav>

      <div v-if="isArchived" class="archived-note reveal" style="--i: 2">
        <Icon name="info" :size="15" />
        这个班级已归档：学生无法继续作答，邀请码也不能重置。可在班级列表恢复。
      </div>

      <!-- 邀请码 -->
      <section class="invite reveal" style="--i: 2" aria-label="班级邀请码">
        <div class="invite__main">
          <p class="eyebrow">INVITE · 入班邀请码</p>
          <template v-if="invite?.invite_code">
            <div class="invite__row">
              <span class="invite__code mono">{{ invite.invite_code }}</span>
              <button type="button" class="btn btn--ghost btn--sm" :disabled="copying" @click="copyInvite">
                {{ copying ? '复制中…' : '复制' }}
              </button>
              <button
                type="button"
                class="btn btn--ghost btn--sm"
                :disabled="isArchived"
                @click="openReset"
              >
                重置
              </button>
            </div>
            <p class="invite__hint">
              学生输入这 6 位码即可入班
              <template v-if="invite.expires_at"> · {{ formatDateTime(invite.expires_at) }} 失效</template>
            </p>
          </template>
          <template v-else>
            <p class="invite__empty">还没有可用的邀请码</p>
            <button
              type="button"
              class="btn btn--ink btn--sm invite__generate"
              :disabled="inviteLoading || isArchived"
              :aria-busy="inviteLoading || undefined"
              @click="generateInvite"
            >
              {{ inviteLoading ? '生成中…' : '生成邀请码' }}
              <Icon name="arrowRight" :size="13" />
            </button>
          </template>
        </div>
        <div class="invite__side">
          <p class="invite__side-label">班级码</p>
          <p class="invite__side-value mono">{{ detail.class_code }}</p>
          <p class="invite__side-note">公开班级码只用于识别，入班需要邀请码。</p>
        </div>
      </section>

      <div class="detail-grid">
        <section class="panel-glass papers reveal" style="--i: 3" aria-labelledby="papers-title">
          <div class="section-head">
            <div>
              <p class="eyebrow">PAPERS · 最近试卷</p>
              <h2 id="papers-title" class="papers__title">从最近一份开始。</h2>
            </div>
            <RouterLink :to="`/teacher/classes/${classId}/papers`" class="text-link">
              全部 {{ paperTotal }}
              <Icon name="arrowRight" :size="12" />
            </RouterLink>
          </div>

          <ol v-if="recentPapers.length" class="paper-rows">
            <li v-for="paper in recentPapers" :key="paper.id">
              <RouterLink :to="`/teacher/papers/${paper.id}`" class="paper-row">
                <span class="paper-row__kind" :class="`is-${paper.kind}`">
                  {{ paperKindLabel(paper.kind) }}
                </span>
                <span class="paper-row__main">
                  <span class="paper-row__title">{{ paper.title }}</span>
                  <span class="paper-row__meta">
                    {{ paper.question_count }} 题 · {{ paper.total_score }} 分
                    <template v-if="paper.due_at"> · 截止 {{ formatDateTime(paper.due_at) }}</template>
                  </span>
                </span>
                <span class="paper-row__status">{{ paperStatusLabel(paper.status) }}</span>
                <span class="paper-row__due">
                  {{ paper.status === 'published' ? dueText(paper.due_at_utc) : '—' }}
                </span>
                <span class="paper-row__go"><Icon name="arrowRight" :size="14" /></span>
              </RouterLink>
            </li>
          </ol>

          <div v-else class="papers__empty">
            <p class="papers__empty-title">这个班还没有试卷</p>
            <p class="papers__empty-sub">从题库选题或整库随机，几十秒就能组一份。</p>
            <RouterLink v-if="!isArchived" :to="`/teacher/classes/${classId}/papers/new`" class="btn btn--ink btn--sm">
              新建试卷
              <Icon name="arrowRight" :size="13" />
            </RouterLink>
          </div>
        </section>

        <aside class="detail-side">
          <section class="panel-glass score reveal" style="--i: 4">
            <p class="eyebrow">SCORE · 班级成绩</p>
            <p class="score__value mono">{{ averageRate }}<em>%</em></p>
            <p class="score__label">已提交作答平均得分率</p>
            <div class="score__bar">
              <span class="score__fill" :style="{ width: `${averageRate}%` }" />
            </div>
            <p class="score__hint">
              {{ scores?.submitted_count ?? 0 }} 份已提交作答参与计算
            </p>
          </section>

          <section class="panel-glass roster reveal" style="--i: 5">
            <div class="roster__head">
              <p class="eyebrow">ROSTER · 学生名单</p>
              <span class="roster__count mono">{{ studentTotal }}</span>
            </div>
            <ol v-if="students.length" class="roster__list">
              <li v-for="student in students" :key="student.id" class="roster__row">
                <span class="roster__avatar">{{ student.name.slice(0, 1) }}</span>
                <span class="roster__main">
                  <span class="roster__name">{{ student.name }}</span>
                  <span class="roster__meta mono">{{ student.student_no || '—' }} · LV.{{ student.level }}</span>
                </span>
                <span class="roster__xp mono">{{ student.xp_total }}<em>XP</em></span>
                <span class="tone" :class="student.status === 1 ? 'tone--plain' : 'tone--danger'">
                  {{ statusOfStudent(student) }}
                </span>
              </li>
            </ol>
            <p v-else class="roster__empty">还没有学生入班。把邀请码发给学生即可。</p>
          </section>
        </aside>
      </div>

      <p class="detail-note reveal" style="--i: 6">
        <span class="dot" />
        班级信息来自 /classes/{{ classId }}，成绩来自 /classes/{{ classId }}/scores，名单来自 /classes/{{ classId }}/students；邀请码为空时会显式生成。
      </p>
    </template>

    <AppModal
      v-model="qrOpen"
      title="邀请学生入班"
      description="学生扫码或打开链接即可进入入班页；二维码由后端签发，默认 10 分钟有效。"
      size="md"
    >
      <div v-if="qrLoading && !qr" class="qr-state">
        <span class="qr-state__spinner" aria-hidden="true" />
        <p>正在签发入班二维码…</p>
      </div>

      <div v-else-if="qrError && !qr" class="qr-state qr-state--error" role="alert">
        <span class="qr-state__icon"><Icon name="alert" :size="18" /></span>
        <p class="qr-state__title">二维码没有签发出来</p>
        <p class="qr-state__text">{{ qrError }}</p>
        <div class="qr-state__actions">
          <button
            v-if="qrErrorCode === 40401"
            type="button"
            class="btn btn--ink btn--sm"
            @click="resetForQr"
          >
            去重置邀请码
          </button>
          <button type="button" class="btn btn--ghost btn--sm" :disabled="qrLoading" @click="loadQr(true)">
            <Icon name="refresh" :size="13" />
            重试
          </button>
        </div>
      </div>

      <template v-else-if="qr">
        <div class="qr">
          <div class="qr__code" :class="{ 'is-expired': qrExpired }">
            <div v-if="qr.qr_svg" class="qr__svg" v-html="qr.qr_svg" />
            <div v-else class="qr__fallback">二维码生成失败，请复制下方链接</div>
          </div>

          <div class="qr__side">
            <div class="qr__countdown" :class="{ 'is-expired': qrExpired }">
              <span>{{ qrExpired ? '二维码已过期' : '剩余有效时间' }}</span>
              <b class="mono">{{ qrCountdown }}</b>
            </div>
            <p v-if="qrExpired" class="qr__expired-note">
              重新生成会签发新二维码，旧二维码立即失效。
            </p>

            <label class="qr__label" for="qr-join-url">入班链接</label>
            <p id="qr-join-url" class="qr__url">{{ qr.join_url }}</p>

            <div class="qr__actions">
              <button
                type="button"
                class="btn btn--ink btn--sm"
                :disabled="qrCopying"
                @click="copyQrUrl"
              >
                <Icon name="copy" :size="13" />
                {{ qrCopying ? '复制中…' : '复制链接' }}
              </button>
              <button
                type="button"
                class="btn btn--ghost btn--sm"
                :disabled="qrExpired"
                @click="openQrWindow"
              >
                <Icon name="arrowUpRight" :size="13" />
                在新窗口打开
              </button>
            </div>

            <button
              type="button"
              class="btn btn--ghost btn--sm qr__regen"
              :disabled="qrLoading"
              :aria-busy="qrLoading || undefined"
              @click="loadQr(true)"
            >
              <Icon name="refresh" :size="13" />
              {{ qrLoading ? '重新生成中…' : qrExpired ? '重新生成' : '重新生成二维码' }}
            </button>

            <p v-if="qrError" class="qr__inline-error" role="alert">{{ qrError }}</p>
          </div>
        </div>
      </template>

      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="qrOpen = false">关闭</button>
      </template>
    </AppModal>

    <AppModal
      v-model="resetOpen"
      title="重置邀请码？"
      description="旧邀请码会立即失效，已经入班的学生不受影响。"
      size="sm"
      @close="cancelReset"
    >
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="cancelReset">取消</button>
        <button
          type="button"
          class="btn btn--ink btn--sm"
          :disabled="inviteLoading"
          @click="generateInvite"
        >
          {{ inviteLoading ? '生成中…' : '重置邀请码' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.class-detail {
  padding-bottom: 96px;
}

/* ---------- 头图 ---------- */
.class-hero {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  align-items: center;
  gap: 34px;
  overflow: hidden;
  border-radius: 28px;
  padding: 28px 32px;
  color: #eef5f0;
  background:
    radial-gradient(110% 130% at 100% 0%, rgba(154, 230, 0, 0.16), transparent 55%),
    linear-gradient(150deg, #111a14 0%, #18241c 60%, #131c16 100%);
  box-shadow: 0 30px 60px -50px rgba(10, 22, 14, 0.7);
}

.class-hero__main {
  min-width: 0;
}

.class-hero__top {
  display: flex;
  align-items: center;
  gap: 10px;
}

.class-hero__code {
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.1em;
  color: rgba(238, 245, 240, 0.45);
}

.class-hero__title {
  margin: 9px 0 0;
  font-size: clamp(28px, 3.2vw, 38px);
  font-weight: 650;
  line-height: 1.1;
  letter-spacing: -0.045em;
}

.class-hero__course {
  margin: 7px 0 0;
  font-size: 12.5px;
  color: rgba(238, 245, 240, 0.55);
}

.class-hero__meta {
  margin: 6px 0 0;
  font-size: 10.5px;
  color: rgba(238, 245, 240, 0.36);
}

.class-hero__stats {
  display: flex;
  gap: 30px;
  padding: 0 8px;
}

.class-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.class-stat__value {
  font-size: 26px;
  font-weight: 600;
  line-height: 1;
  color: var(--color-lime);
}

.class-stat__label {
  font-size: 10px;
  color: rgba(238, 245, 240, 0.42);
}

.class-hero__actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: none;
}

.class-hero__actions .btn--ghost {
  color: rgba(238, 245, 240, 0.7);
  box-shadow: inset 0 0 0 1px rgba(238, 245, 240, 0.18);
}

.class-hero__actions .btn--ghost:hover {
  color: var(--color-ink);
  background: var(--color-paper-2);
}

.class-hero__index {
  position: absolute;
  right: 24px;
  bottom: -6px;
  font-size: 78px;
  font-weight: 650;
  letter-spacing: -0.06em;
  color: rgba(238, 245, 240, 0.04);
  pointer-events: none;
}

/* ---------- 班级工具 ---------- */
.class-tools {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-top: 16px;
}

.class-tool {
  display: flex;
  align-items: center;
  gap: 11px;
  min-width: 0;
  padding: 14px 16px;
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
  color: var(--color-ink);
  transition:
    background var(--dur),
    box-shadow var(--dur);
}

.class-tool:hover {
  background: #fff;
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-lime-line);
}

.class-tool__icon {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  flex: none;
  border-radius: 10px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.class-tool__main {
  display: flex;
  flex: 1;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.class-tool__main b {
  font-size: 12.5px;
  font-weight: 650;
}

.class-tool__main small {
  overflow: hidden;
  font-size: 10px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.class-tool__chev {
  flex: none;
  color: var(--color-ink-3);
}

.archived-note {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 14px;
  padding: 10px 14px;
  border-radius: 12px;
  background: var(--color-warn-wash);
  color: var(--color-warn);
  font-size: 11.5px;
}

/* ---------- 邀请码 ---------- */
.invite {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 30px;
  margin-top: 16px;
  border-radius: 22px;
  padding: 20px 26px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.invite__row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 8px;
}

.invite__code {
  font-size: 28px;
  font-weight: 600;
  letter-spacing: 0.16em;
  line-height: 1;
  color: var(--color-ink);
}

.invite__hint {
  margin: 8px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.invite__empty {
  margin: 8px 0 0;
  font-size: 12.5px;
  color: var(--color-ink-3);
}

.invite__generate {
  margin-top: 10px;
}

.invite__side {
  flex: none;
  padding-left: 26px;
  border-left: 1px solid var(--color-line-soft);
  text-align: right;
}

.invite__side-label {
  margin: 0;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.invite__side-value {
  margin: 4px 0 0;
  font-size: 15px;
  font-weight: 650;
}

.invite__side-note {
  margin: 5px 0 0;
  max-width: 200px;
  font-size: 9.5px;
  line-height: 1.5;
  color: var(--color-ink-3);
}

/* ---------- 邀请学生二维码 ---------- */
.class-tool--action {
  border: 0;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.class-tool--action:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}

.qr {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 22px;
  align-items: start;
}

.qr__code {
  display: grid;
  place-items: center;
  aspect-ratio: 1;
  padding: 12px;
  border-radius: 18px;
  background: #fff;
  box-shadow:
    inset 0 0 0 1px var(--color-line-soft),
    0 16px 40px -30px rgba(16, 19, 15, 0.35);
  transition: opacity var(--dur);
}

.qr__code.is-expired {
  opacity: 0.4;
}

.qr__svg,
.qr__svg :deep(svg) {
  display: block;
  width: 100%;
  height: auto;
}

.qr__fallback {
  padding: 16px;
  font-size: 11.5px;
  line-height: 1.6;
  text-align: center;
  color: var(--color-ink-3);
}

.qr__side {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 8px;
}

.qr__countdown {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--color-lime-wash);
  font-size: 11px;
  color: var(--color-ink-2);
}

.qr__countdown b {
  font-size: 18px;
  font-weight: 650;
  letter-spacing: 0.02em;
  color: var(--color-lime-deep);
}

.qr__countdown.is-expired {
  background: #fdf0ee;
  color: var(--color-danger);
}

.qr__countdown.is-expired b {
  color: var(--color-danger);
}

.qr__expired-note {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--color-danger);
}

.qr__label {
  margin-top: 4px;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.qr__url {
  margin: 0;
  border-radius: 10px;
  padding: 9px 11px;
  background: rgba(19, 26, 21, 0.04);
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--color-ink-2);
  word-break: break-all;
}

.qr__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.qr__regen {
  align-self: flex-start;
}

.qr__inline-error {
  margin: 0;
  border-radius: 10px;
  padding: 8px 10px;
  background: #fdf0ee;
  font-size: 10.5px;
  line-height: 1.55;
  color: var(--color-danger);
}

.qr-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 30px 16px;
  text-align: center;
  color: var(--color-ink-3);
  font-size: 12px;
}

.qr-state--error {
  align-items: flex-start;
  text-align: left;
}

.qr-state__spinner {
  width: 28px;
  height: 28px;
  border: 2px solid var(--color-line-soft);
  border-top-color: var(--color-lime-deep);
  border-radius: 50%;
  animation: qr-spin 900ms linear infinite;
}

@keyframes qr-spin {
  to {
    transform: rotate(360deg);
  }
}

.qr-state__icon {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: #fdf0ee;
  color: var(--color-danger);
}

.qr-state__title {
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: var(--color-ink);
}

.qr-state__text {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.qr-state__actions {
  display: flex;
  gap: 8px;
  margin-top: 4px;
}

/* ---------- 网格 ---------- */
.detail-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.3fr) minmax(0, 0.9fr);
  align-items: start;
  gap: 16px;
  margin-top: 16px;
}

.papers {
  border-radius: 26px;
  padding: 24px 26px 20px;
}

.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 18px;
  margin-bottom: 12px;
}

.papers__title {
  margin: 8px 0 0;
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.03em;
}

.paper-rows {
  display: flex;
  flex-direction: column;
  margin: 0;
  padding: 0;
  list-style: none;
}

.paper-row {
  display: grid;
  grid-template-columns: 48px minmax(0, 1fr) 46px auto 26px;
  align-items: center;
  gap: 12px;
  padding: 13px 4px;
  border-top: 1px solid var(--color-line-soft);
  transition: background var(--dur);
}

.paper-row:hover {
  background: rgba(154, 230, 0, 0.04);
}

.paper-row__kind {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 42px;
  height: 23px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: 9.5px;
  font-weight: 650;
  color: var(--color-ink-2);
}

.paper-row__kind.is-homework {
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.paper-row__kind.is-exam {
  background: #fdf1ef;
  color: var(--color-danger);
}

.paper-row__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 3px;
}

.paper-row__title {
  overflow: hidden;
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.paper-row__meta {
  font-size: 10px;
  color: var(--color-ink-3);
}

.paper-row__status {
  font-size: 10px;
  color: var(--color-ink-3);
}

.paper-row__due {
  font-size: 10.5px;
  font-weight: 550;
  color: var(--color-ink-3);
  white-space: nowrap;
}

.paper-row__go {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  color: var(--color-ink-3);
}

.paper-row:hover .paper-row__go {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.papers__empty {
  padding: 24px 4px 10px;
  border-top: 1px solid var(--color-line-soft);
}

.papers__empty-title {
  margin: 0;
  font-size: 14px;
  font-weight: 650;
}

.papers__empty-sub {
  margin: 6px 0 14px;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

/* ---------- 侧栏 ---------- */
.detail-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.score,
.roster {
  border-radius: 24px;
  padding: 20px 22px;
}

.score__value {
  margin: 16px 0 0;
  font-size: 40px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.05em;
}

.score__value em {
  margin-left: 2px;
  font-size: 14px;
  font-style: normal;
  color: var(--color-ink-3);
}

.score__label {
  margin: 6px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.score__bar {
  height: 5px;
  margin-top: 16px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.07);
  overflow: hidden;
}

.score__fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--color-lime-deep);
  transition: width 500ms var(--ease-out);
}

.score__hint {
  margin: 8px 0 0;
  font-size: 10px;
  color: var(--color-ink-3);
}

.roster__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 4px;
}

.roster__count {
  font-size: 11px;
  color: var(--color-ink-3);
}

.roster__list {
  display: flex;
  flex-direction: column;
  max-height: 330px;
  margin: 0;
  padding: 0;
  overflow-y: auto;
  scrollbar-gutter: stable;
  list-style: none;
}

.roster__row {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 8px 0;
  border-top: 1px solid var(--color-line-soft);
}

.roster__row:first-child {
  border-top: 0;
}

.roster__avatar {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border-radius: 50%;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: 11px;
  font-weight: 650;
}

.roster__main {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 1px;
}

.roster__name {
  overflow: hidden;
  font-size: 11.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.roster__meta {
  font-size: 9px;
  color: var(--color-ink-3);
}

.roster__xp {
  font-size: 10px;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.roster__xp em {
  font-size: 8px;
  font-style: normal;
  opacity: 0.7;
}

.roster__row .tone {
  height: 20px;
  padding: 0 7px;
  font-size: 9px;
}

.roster__empty {
  margin: 14px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.detail-note {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  margin: 26px 0 0;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.detail-note .dot {
  margin-top: 7px;
  color: var(--color-lime-deep);
}

.detail-actions {
  display: flex;
  gap: 10px;
  margin-top: 8px;
}

/* ---------- 骨架 ---------- */
.detail-loading {
  display: flex;
  flex-direction: column;
  gap: 16px;
  border-radius: 28px;
  padding: 32px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.detail-loading__row {
  display: grid;
  grid-template-columns: 1.3fr 0.9fr;
  gap: 16px;
  margin-top: 10px;
}

.detail-loading__panel {
  height: 300px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.55);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 1100px) {
  .class-tools {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .class-hero {
    grid-template-columns: 1fr;
    gap: 20px;
  }

  .class-hero__stats {
    padding: 14px 0 0;
    border-top: 1px solid rgba(238, 245, 240, 0.1);
  }

  .class-hero__actions {
    flex-direction: row;
  }

  .detail-grid {
    grid-template-columns: 1fr;
  }

  .detail-side {
    display: grid;
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 720px) {
  .class-tools {
    grid-template-columns: 1fr;
  }

  .qr {
    grid-template-columns: 1fr;
  }

  .qr__code {
    width: 100%;
    max-width: 240px;
    margin: 0 auto;
  }

  .class-hero {
    padding: 24px 20px;
  }

  .invite {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
    padding: 20px;
  }

  .invite__side {
    padding: 14px 0 0;
    border-left: 0;
    border-top: 1px solid var(--color-line-soft);
    text-align: left;
    width: 100%;
  }

  .invite__side-note {
    max-width: none;
  }

  .paper-row {
    grid-template-columns: 42px minmax(0, 1fr) 24px;
  }

  .paper-row__status,
  .paper-row__due {
    display: none;
  }

  .papers {
    padding: 20px 18px 16px;
  }

  .detail-side {
    grid-template-columns: 1fr;
  }
}
</style>
