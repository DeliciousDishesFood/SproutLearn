<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Icon from '@/components/Icon.vue'
import Heatmap from '@/components/Heatmap.vue'
import { workbenchApi } from '@/api'
import type { GrowthLedgerItem, GrowthResult, StudentWorkbench } from '@/api/types'
import { difficultyLabel, formatClock, formatDate } from '@/lib/format'

const loading = ref(true)
const errorText = ref('')
const growth = ref<GrowthResult | null>(null)
const bench = ref<StudentWorkbench | null>(null)
const growthError = ref('')
const benchError = ref('')

let requestSeq = 0

const level = computed(() => growth.value?.level ?? bench.value?.level ?? null)
const xpTotal = computed(() => growth.value?.xp_total ?? bench.value?.xp_total ?? 0)
const levelTitle = computed(() => level.value?.title || '新芽')
const progress = computed(() => Math.max(0, Math.min(100, level.value?.progress_pct ?? 0)))
const ringAngle = computed(() => `${progress.value * 3.6}deg`)

const nextText = computed(() => {
  const current = level.value
  if (!current) return '正在读取等级进度'
  if (current.next_level === null || current.next_min_xp === null) return '已到最高等级'
  return `再得 ${current.xp_to_next ?? 0} XP 升到 Lv.${current.next_level}`
})

const streak = computed(() => bench.value?.streak_days ?? null)
const todayXp = computed(() => bench.value?.today_xp ?? null)
const activity = computed(() => bench.value?.activity ?? [])
const hasActivity = computed(() =>
  activity.value.some((day) => day.answers > 0 || (day.xp ?? 0) > 0),
)
const ledger = computed(() => growth.value?.ledger ?? [])

function ledgerTime(value: string): string {
  return `${formatDate(value)} ${formatClock(value)}`
}

const weekStats = computed(() => {
  const recent = activity.value.slice(-7)
  return {
    answers: recent.reduce((sum, day) => sum + Math.max(0, day.answers ?? 0), 0),
    days: recent.filter((day) => day.answers > 0).length,
  }
})

const sourceMeta: Record<string, { label: string; icon: string }> = {
  login: { label: '每日登录', icon: 'sun' },
  practice: { label: '练习答对', icon: 'target' },
  homework: { label: '作业提交', icon: 'book' },
  exam: { label: '测验提交', icon: 'chart' },
  streak: { label: '连击奖励', icon: 'flame' },
}

function metaOf(item: GrowthLedgerItem): { label: string; icon: string } {
  return sourceMeta[item.source] ?? { label: '成长奖励', icon: 'sparkle' }
}

function markerOf(item: GrowthLedgerItem): string {
  const raw = item.note?.trim() ?? ''
  if (item.source === 'homework' || item.source === 'exam') return '提交奖励已入账'
  if (item.source === 'practice') {
    const code = raw.split(/[：:]/).pop()?.trim() ?? ''
    const label = difficultyLabel(code)
    return label ? `${label}难度` : '答题奖励'
  }
  return raw || '成长奖励'
}

function ledgerLink(item: GrowthLedgerItem): string | null {
  if (item.ref_type === 'attempt' && item.ref_id) return `/student/attempts/${item.ref_id}/result`
  return null
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  const current = ++requestSeq
  loading.value = true
  errorText.value = ''
  growthError.value = ''
  benchError.value = ''
  try {
    const [growthResult, benchResult] = await Promise.allSettled([
      workbenchApi.growth(),
      workbenchApi.student(),
    ])
    if (current !== requestSeq) return

    if (growthResult.status === 'fulfilled') growth.value = growthResult.value
    else growthError.value = messageOf(growthResult.reason, 'XP 明细加载失败')

    if (benchResult.status === 'fulfilled') bench.value = benchResult.value
    else benchError.value = messageOf(benchResult.reason, '学习节奏加载失败')

    if (!growth.value && !bench.value) {
      errorText.value = growthError.value || benchError.value || '成长数据加载失败'
    }
  } finally {
    if (current === requestSeq) loading.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page growth">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">GROWTH · 成长记录</p>
        <h1 class="page-title">
          <template v-if="loading">正在整理你的成长记录…</template>
          <template v-else-if="errorText">成长数据暂时没有加载出来。</template>
          <template v-else>{{ levelTitle }} · Lv.{{ level?.level ?? 1 }}，{{ nextText }}。</template>
        </h1>
        <p class="page-sub">
          XP 来自每日登录、练习答对、作业与测验提交；连续学习还有额外奖励。升级后这里会更新称号。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink to="/student" class="btn btn--ghost">
          回工作台
          <Icon name="arrowRight" :size="14" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="growth__skeleton" aria-label="成长数据加载中">
      <div class="growth__sk-hero">
        <span class="sk-line" style="width: 22%" />
        <span class="sk-line" style="width: 46%; height: 34px" />
        <span class="sk-line" style="width: 60%" />
        <span class="sk-line" style="width: 100%; height: 10px" />
      </div>
      <div class="growth__sk-grid">
        <div class="growth__sk-panel">
          <span class="sk-line" style="width: 38%" />
          <span class="sk-line" style="width: 80%; height: 120px" />
        </div>
        <div class="growth__sk-panel">
          <span class="sk-line" style="width: 42%" />
          <span v-for="index in 4" :key="index" class="sk-line" style="width: 100%" />
        </div>
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">成长记录没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <template v-else>
      <section class="level-card reveal" style="--i: 1" aria-labelledby="level-title">
        <div class="level-card__copy">
          <p class="level-card__kicker">LEVEL PROGRESS · 等级进度</p>
          <div class="level-card__headline">
            <span class="level-card__badge mono">Lv.{{ level?.level ?? 1 }}</span>
            <h2 id="level-title" class="level-card__title">{{ levelTitle }}</h2>
          </div>
          <p class="level-card__next">{{ nextText }}</p>

          <div
            class="level-card__bar"
            role="progressbar"
            :aria-valuenow="progress"
            aria-valuemin="0"
            aria-valuemax="100"
            :aria-label="`当前等级进度 ${progress}%`"
          >
            <span class="level-card__bar-fill" :style="{ width: `${progress}%` }" />
          </div>
          <div class="level-card__bar-meta mono">
            <span>{{ level?.min_xp ?? 0 }} XP</span>
            <span>{{ level?.next_min_xp ?? '—' }} XP</span>
          </div>
        </div>

        <div class="level-card__ring" :style="{ '--angle': ringAngle }" aria-hidden="true">
          <div class="level-card__ring-inner">
            <span class="mono">{{ level?.level ?? 1 }}</span>
            <small>LEVEL</small>
          </div>
        </div>

        <div class="level-card__stats">
          <div class="level-stat">
            <b class="mono">{{ xpTotal }}</b>
            <small>总 XP</small>
          </div>
          <div class="level-stat">
            <b class="mono">{{ streak ?? '—' }}</b>
            <small>连续学习天数</small>
          </div>
          <div class="level-stat">
            <b class="mono">{{ todayXp === null ? '—' : `+${todayXp}` }}</b>
            <small>今日获得</small>
          </div>
        </div>
      </section>

      <div class="growth__stack">
        <section
          class="panel-glass growth__panel reveal"
          style="--i: 2"
          aria-labelledby="ledger-title"
        >
          <div class="growth__panel-head">
            <div>
              <p class="eyebrow">XP LEDGER · 最近记录</p>
              <h2 id="ledger-title" class="growth__panel-title">每一笔 XP 都能对上来源。</h2>
            </div>
            <span class="growth__badge">{{ ledger.length }} 条</span>
          </div>

          <div v-if="growthError" class="inline-state inline-state--error" role="alert">
            <p>XP 明细没有加载出来：{{ growthError }}</p>
            <button type="button" @click="load">重新加载</button>
          </div>

          <div v-else-if="!ledger.length" class="inline-state">
            <span class="inline-state__icon"><Icon name="sparkle" :size="18" /></span>
            <p class="inline-state__title">还没有 XP 记录</p>
            <p class="inline-state__sub">
              每天的第一次登录、每道作答的练习都会记在这里，累计 100 XP 就能升到 Lv.2。
            </p>
            <RouterLink to="/student/courses" class="btn btn--ink btn--sm">
              去完成作业
              <Icon name="arrowRight" :size="13" />
            </RouterLink>
          </div>

          <div v-else class="ledger">
            <div class="ledger__head" aria-hidden="true">
              <span>来源</span>
              <span>说明</span>
              <span class="ledger__head-xp">经验</span>
              <span class="ledger__head-time">时间</span>
            </div>
            <div v-for="item in ledger" :key="item.id" class="ledger__row">
              <span class="ledger__source">
                <span class="ledger__icon">
                  <Icon :name="metaOf(item).icon" :size="14" />
                </span>
                <b>{{ metaOf(item).label }}</b>
              </span>
              <span class="ledger__note">
                {{ markerOf(item) }}
                <RouterLink
                  v-if="ledgerLink(item)"
                  :to="ledgerLink(item)!"
                  class="ledger__link"
                >
                  看答卷
                  <Icon name="arrowUpRight" :size="12" />
                </RouterLink>
              </span>
              <span class="ledger__xp mono">+{{ item.xp }}</span>
              <span class="ledger__time mono">{{ ledgerTime(item.created_at) }}</span>
            </div>
          </div>
        </section>

        <section
          class="panel-glass growth__panel reveal"
          style="--i: 3"
          aria-labelledby="rhythm-title"
        >
          <div class="growth__panel-head">
            <div>
              <p class="eyebrow">RHYTHM · 近 12 周</p>
              <h2 id="rhythm-title" class="growth__panel-title">每天答几题，格子就亮几格。</h2>
            </div>
            <span v-if="bench" class="growth__badge">连续 {{ streak ?? 0 }} 天</span>
          </div>

          <div v-if="benchError" class="inline-state inline-state--error" role="alert">
            <p>学习节奏没有加载出来：{{ benchError }}</p>
            <button type="button" @click="load">重新加载</button>
          </div>

          <template v-else-if="bench">
            <div class="rhythm">
              <Heatmap
                class="rhythm__heat"
                :days="activity"
                :weeks="12"
                :streak="streak ?? 0"
                :today-xp="todayXp ?? 0"
              />
              <aside class="rhythm__side" aria-label="本周学习节奏">
                <p class="rhythm__kicker">THIS WEEK · 本周</p>
                <p class="rhythm__value mono">
                  {{ weekStats.answers }}<small>题</small>
                </p>
                <p class="rhythm__value-label">本周作答</p>
                <dl class="rhythm__facts">
                  <div>
                    <dt>本周有练习</dt>
                    <dd>{{ weekStats.days }} 天</dd>
                  </div>
                  <div>
                    <dt>连续学习</dt>
                    <dd>{{ streak ?? 0 }} 天</dd>
                  </div>
                  <div>
                    <dt>今日获得</dt>
                    <dd class="is-lime mono">+{{ todayXp ?? 0 }} XP</dd>
                  </div>
                </dl>
                <p class="rhythm__tip">格子越深，当天作答越多；浅色格子是已过去但没有练习的日期。</p>
              </aside>
            </div>
            <p v-if="!hasActivity" class="growth__hint">
              <span class="dot" />
              近 12 周还没有练习记录。去完成一份课程作业或练习，第一格就会亮起来。
              <RouterLink to="/student/courses" class="text-link">
                去课程
                <Icon name="arrowRight" :size="12" />
              </RouterLink>
            </p>
            <p v-else class="growth__hint">
              <span class="dot" />
              热力图按每天作答的题数计数，今日获得的 XP 显示在右下角。
            </p>
          </template>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.growth {
  padding-bottom: 96px;
}

/* ---------- 等级卡 ---------- */
.level-card {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 24px 40px;
  padding: 30px 34px 26px;
  border-radius: 30px;
  color: #eef5f0;
  background:
    radial-gradient(110% 130% at 100% 0%, rgba(154, 230, 0, 0.18), transparent 52%),
    linear-gradient(150deg, #111a14 0%, #18241c 55%, #131c16 100%);
  box-shadow: 0 34px 70px -50px rgba(10, 22, 14, 0.7);
}

.level-card__kicker {
  margin: 0;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.18em;
  color: rgba(238, 245, 240, 0.5);
}

.level-card__headline {
  display: flex;
  align-items: baseline;
  gap: 14px;
  margin-top: 12px;
}

.level-card__badge {
  flex: none;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(154, 230, 0, 0.14);
  box-shadow: inset 0 0 0 1px rgba(154, 230, 0, 0.28);
  font-size: 12px;
  font-weight: 600;
  color: var(--color-lime);
}

.level-card__title {
  margin: 0;
  font-size: clamp(26px, 3vw, 38px);
  font-weight: 650;
  line-height: 1.1;
  letter-spacing: -0.045em;
}

.level-card__next {
  margin: 12px 0 0;
  font-size: 12.5px;
  color: rgba(238, 245, 240, 0.55);
}

.level-card__bar {
  position: relative;
  overflow: hidden;
  height: 8px;
  margin-top: 18px;
  border-radius: 999px;
  background: rgba(238, 245, 240, 0.12);
}

.level-card__bar-fill {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: linear-gradient(90deg, #7fbe00, var(--color-lime-hi));
  box-shadow: 0 0 18px rgba(154, 230, 0, 0.35);
  transition: width 700ms var(--ease-out);
}

.level-card__bar-meta {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 10px;
  color: rgba(238, 245, 240, 0.38);
}

.level-card__ring {
  --angle: 0deg;
  position: relative;
  display: grid;
  place-items: center;
  width: 132px;
  height: 132px;
  border-radius: 50%;
  background: conic-gradient(var(--color-lime) var(--angle), rgba(238, 245, 240, 0.13) 0);
  transition: background 700ms var(--ease-out);
}

.level-card__ring::before {
  content: '';
  position: absolute;
  inset: 9px;
  border-radius: 50%;
  background: #131d16;
  box-shadow: inset 0 0 0 1px rgba(238, 245, 240, 0.07);
}

.level-card__ring-inner {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
}

.level-card__ring-inner span {
  font-size: 40px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.05em;
  color: var(--color-lime);
}

.level-card__ring-inner small {
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.2em;
  color: rgba(238, 245, 240, 0.42);
}

.level-card__stats {
  grid-column: 1 / -1;
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
  padding-top: 22px;
  border-top: 1px solid rgba(238, 245, 240, 0.09);
}

.level-stat {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.level-stat b {
  font-size: 24px;
  font-weight: 600;
  line-height: 1;
  color: #f3f8f4;
}

.level-stat small {
  font-size: 10.5px;
  color: rgba(238, 245, 240, 0.42);
}

/* ---------- 面板栈：表上图下 ---------- */
.growth__stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
  margin-top: 20px;
}

.growth__panel {
  padding: 26px 28px 28px;
  min-width: 0;
}

.growth__panel-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
}

.growth__panel-title {
  margin: 6px 0 0;
  font-size: 17px;
  font-weight: 650;
  line-height: 1.35;
  letter-spacing: -0.025em;
  color: var(--color-ink);
}

.growth__badge {
  flex: none;
  padding: 4px 9px;
  border-radius: 999px;
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
  font-size: 10px;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.growth__hint {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 6px;
  margin: 20px 0 0;
  padding-top: 16px;
  border-top: 1px solid var(--color-line-soft);
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.growth__hint .dot {
  margin-top: 7px;
  flex: none;
  background: var(--color-lime);
}

.text-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: var(--color-lime-deep);
  font-weight: 600;
}

.text-link:hover {
  text-decoration: underline;
}

/* ---------- 空 / 错误 ---------- */
.inline-state {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  padding: 22px;
  border-radius: 18px;
  background: rgba(19, 26, 21, 0.025);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.inline-state__icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  margin-bottom: 2px;
  border-radius: 50%;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.inline-state__title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.inline-state__sub {
  margin: 0;
  max-width: 44ch;
  font-size: 12px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.inline-state .btn {
  margin-top: 6px;
}

.inline-state--error {
  color: var(--color-danger);
  background: rgba(180, 35, 24, 0.04);
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.14);
}

.inline-state--error p {
  margin: 0;
  font-size: 12px;
  line-height: 1.7;
}

.inline-state--error button {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-danger);
  text-decoration: underline;
}

/* ---------- XP 明细表 ---------- */
.ledger {
  display: flex;
  flex-direction: column;
}

.ledger__head,
.ledger__row {
  display: grid;
  grid-template-columns: minmax(120px, 0.9fr) minmax(0, 1.9fr) 64px 128px;
  align-items: center;
  gap: 14px;
}

.ledger__head {
  padding: 0 10px 9px;
  border-bottom: 1px solid var(--color-line-soft);
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--color-ink-3);
}

.ledger__head-xp,
.ledger__head-time {
  text-align: right;
}

.ledger__row {
  padding: 11px 10px;
  border-bottom: 1px solid rgba(19, 26, 21, 0.045);
  transition: background var(--dur);
}

.ledger__row:last-child {
  border-bottom: 0;
}

.ledger__row:hover {
  background: rgba(19, 26, 21, 0.022);
}

.ledger__source {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.ledger__source b {
  overflow: hidden;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ledger__icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 28px;
  height: 28px;
  border-radius: 9px;
  background: rgba(19, 26, 21, 0.035);
  color: var(--color-ink-2);
}

.ledger__note {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  overflow: hidden;
  font-size: 11px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.ledger__link {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  font-size: 10px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition: color var(--dur);
}

.ledger__link:hover {
  color: var(--color-lime-deep);
}

.ledger__xp {
  text-align: right;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.ledger__time {
  text-align: right;
  font-size: 10px;
  color: var(--color-ink-3);
  white-space: nowrap;
}

/* ---------- 热力与本周 ---------- */
.rhythm {
  display: grid;
  grid-template-columns: minmax(0, 500px) minmax(0, 1fr);
  gap: 36px;
  align-items: start;
}

.rhythm__heat {
  min-width: 0;
}

.rhythm__side {
  padding-left: 32px;
  border-left: 1px solid var(--color-line-soft);
}

.rhythm__kicker {
  margin: 0;
  font-size: 9.5px;
  font-weight: 650;
  letter-spacing: 0.14em;
  color: var(--color-ink-3);
}

.rhythm__value {
  margin: 14px 0 0;
  font-size: 44px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.05em;
  color: var(--color-ink);
}

.rhythm__value small {
  margin-left: 4px;
  font-size: 13px;
  font-weight: 500;
  letter-spacing: 0;
  color: var(--color-ink-3);
}

.rhythm__value-label {
  margin: 6px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.rhythm__facts {
  display: flex;
  flex-direction: column;
  margin: 20px 0 0;
  padding: 0;
}

.rhythm__facts > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 0;
  border-top: 1px solid var(--color-line-soft);
}

.rhythm__facts dt {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.rhythm__facts dd {
  margin: 0;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink);
}

.rhythm__facts dd.is-lime {
  color: var(--color-lime-deep);
}

.rhythm__tip {
  margin: 18px 0 0;
  font-size: 10.5px;
  line-height: 1.75;
  color: var(--color-ink-3);
}

/* ---------- 骨架 ---------- */
.growth__skeleton {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.growth__sk-hero {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 32px 34px;
  border-radius: 30px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.growth__sk-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.growth__sk-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 28px;
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.46);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 1040px) {
  .rhythm {
    grid-template-columns: 1fr;
    gap: 26px;
  }

  .rhythm__side {
    padding: 22px 0 0;
    border-left: 0;
    border-top: 1px solid var(--color-line-soft);
  }

  .rhythm__facts {
    max-width: 420px;
  }
}

@media (max-width: 720px) {
  .level-card {
    grid-template-columns: 1fr;
    gap: 22px;
    padding: 24px 20px 22px;
    border-radius: 24px;
  }

  .level-card__ring {
    justify-self: flex-start;
    width: 104px;
    height: 104px;
  }

  .level-card__ring-inner span {
    font-size: 32px;
  }

  .level-card__stats {
    gap: 12px;
  }

  .level-stat b {
    font-size: 20px;
  }

  .growth__stack {
    gap: 14px;
    margin-top: 16px;
  }

  .growth__panel {
    padding: 22px 18px 24px;
    border-radius: 24px;
  }

  .growth__panel-head {
    flex-direction: column;
    gap: 8px;
  }

  .growth__sk-grid {
    grid-template-columns: 1fr;
  }

  .ledger__head {
    display: none;
  }

  .ledger__row {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 4px 12px;
    padding: 12px 4px;
  }

  .ledger__source {
    grid-column: 1;
    grid-row: 1;
  }

  .ledger__xp {
    grid-column: 2;
    grid-row: 1;
    text-align: right;
  }

  .ledger__note {
    grid-column: 1;
    grid-row: 2;
    overflow: visible;
    white-space: normal;
  }

  .ledger__time {
    grid-column: 2;
    grid-row: 2;
    text-align: right;
  }

  .rhythm__value {
    font-size: 36px;
  }

  .rhythm__side {
    padding-top: 20px;
  }
}
</style>
