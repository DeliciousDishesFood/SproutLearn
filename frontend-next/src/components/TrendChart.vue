<script setup lang="ts">
import { computed } from 'vue'
import { useWidth } from '@/lib/useWidth'

interface TrendPoint {
  date: string
  label: string
  answers: number
  score: number | null
}

const props = withDefaults(
  defineProps<{
    points: TrendPoint[]
    height?: number
    emptyText?: string
  }>(),
  { height: 206, emptyText: '近 7 天还没有答题记录，完成一份练习后再来看。' },
)

const { el, width } = useWidth(320)

const PAD_TOP = 26
const PAD_BOTTOM = 34
const plotH = computed(() => props.height - PAD_TOP - PAD_BOTTOM)
const maxAnswers = computed(() => Math.max(1, ...props.points.map((item) => item.answers)))
const slot = computed(() => width.value / Math.max(1, props.points.length))
const barW = computed(() => Math.max(8, Math.min(20, slot.value * 0.38)))
const hasAny = computed(
  () => props.points.some((item) => item.answers > 0) || props.points.some((item) => item.score !== null),
)

const bars = computed(() =>
  props.points.map((item, index) => {
    const h = Math.round((item.answers / maxAnswers.value) * plotH.value)
    return {
      ...item,
      x: index * slot.value + (slot.value - barW.value) / 2,
      y: PAD_TOP + plotH.value - h,
      cx: index * slot.value + slot.value / 2,
      w: barW.value,
      h: Math.max(item.answers > 0 ? 4 : 2, h),
      today: index === props.points.length - 1,
    }
  }),
)

const scorePoints = computed(() =>
  bars.value
    .map((bar) => {
      if (bar.score === null) return null
      const clamped = Math.max(0, Math.min(100, bar.score))
      return {
        x: bar.cx,
        y: PAD_TOP + (1 - clamped / 100) * plotH.value,
        score: Math.round(clamped),
        label: bar.label,
      }
    })
    .filter((point): point is NonNullable<typeof point> => point !== null),
)

const scoreLine = computed(() =>
  scorePoints.value.map((p, index) => `${index === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' '),
)

const baseline = computed(() => PAD_TOP + plotH.value)
const averageScore = computed(() => {
  const valid = scorePoints.value
  if (!valid.length) return null
  return Math.round(valid.reduce((sum, point) => sum + point.score, 0) / valid.length)
})
const totalAnswers = computed(() => props.points.reduce((sum, item) => sum + item.answers, 0))
const summary = computed(
  () =>
    `近 7 天答题 ${totalAnswers.value} 题，平均得分率 ${
      averageScore.value === null ? '暂无' : `${averageScore.value}%`
    }`,
)
</script>

<template>
  <div ref="el" class="trend">
    <div class="trend__head">
      <p class="trend__kicker">LAST 7 DAYS · 学习趋势</p>
      <div class="trend__legend">
        <span><i class="trend__swatch trend__swatch--bar" />答题数</span>
        <span><i class="trend__swatch trend__swatch--line" />得分率</span>
      </div>
    </div>

    <p v-if="!hasAny" class="trend__empty">{{ emptyText }}</p>

    <svg
      v-else
      :width="width"
      :height="height"
      role="img"
      :aria-label="summary"
      class="trend__svg"
    >
      <line
        :x1="0"
        :x2="width"
        :y1="baseline"
        :y2="baseline"
        stroke="var(--color-line)"
        stroke-width="1"
      />

      <g v-for="(bar, index) in bars" :key="bar.date">
        <title>{{ bar.label }}：{{ bar.answers }} 题{{ bar.score === null ? '' : `，得分率 ${Math.round(bar.score)}%` }}</title>
        <rect
          :x="bar.x"
          :y="bar.y"
          :width="bar.w"
          :height="bar.h"
          rx="6"
          :fill="bar.today ? 'var(--color-lime)' : 'var(--color-ink)'"
          :fill-opacity="bar.today ? 1 : bar.answers > 0 ? 0.2 : 0.06"
          class="trend__bar"
          :style="{ animationDelay: `${index * 40}ms` }"
        />
        <text
          :x="bar.cx"
          :y="height - 20"
          text-anchor="middle"
          font-size="9.5"
          font-weight="500"
          :fill="bar.today ? 'var(--color-ink)' : 'var(--color-ink-3)'"
          class="mono"
        >
          {{ bar.label }}
        </text>
        <text
          v-if="bar.answers > 0"
          :x="bar.cx"
          :y="bar.y - 6"
          text-anchor="middle"
          font-size="9"
          font-weight="600"
          fill="var(--color-ink-3)"
          class="mono"
        >
          {{ bar.answers }}
        </text>
      </g>

      <path
        v-if="scorePoints.length >= 2"
        :d="scoreLine"
        class="trend__line"
        stroke="var(--color-ink)"
        stroke-width="1.8"
        stroke-linecap="round"
        stroke-linejoin="round"
        fill="none"
      />
      <g v-for="point in scorePoints" :key="`score-${point.label}`">
        <circle
          :cx="point.x"
          :cy="point.y"
          r="3.2"
          fill="var(--color-paper-2)"
          stroke="var(--color-ink)"
          stroke-width="1.6"
        >
          <title>{{ point.label }}：得分率 {{ point.score }}%</title>
        </circle>
      </g>

      <text
        v-if="averageScore !== null"
        :x="width"
        :y="12"
        text-anchor="end"
        font-size="9"
        font-weight="600"
        fill="var(--color-lime-deep)"
        class="mono"
      >
        均 {{ averageScore }}%
      </text>
    </svg>

    <div class="trend__foot">
      <p>
        近 7 天 <b>{{ totalAnswers }}</b> 题
        <span class="trend__dot" />
        有记录 <b>{{ points.filter((p) => p.answers > 0).length }}</b> 天
      </p>
      <p v-if="averageScore !== null" class="trend__avg mono">平均得分率 {{ averageScore }}%</p>
      <p v-else class="trend__avg is-muted">得分率暂无</p>
    </div>
  </div>
</template>

<style scoped>
.trend {
  min-width: 0;
  width: 100%;
}

.trend__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 4px;
}

.trend__kicker {
  margin: 0;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.trend__legend {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: none;
  font-size: 9px;
  color: var(--color-ink-3);
}

.trend__legend span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.trend__swatch {
  display: inline-block;
}

.trend__swatch--bar {
  width: 7px;
  height: 9px;
  border-radius: 2px;
  background: rgba(19, 26, 21, 0.26);
}

.trend__swatch--line {
  width: 12px;
  height: 0;
  border-top: 1.6px solid var(--color-ink);
  position: relative;
}

.trend__swatch--line::after {
  content: '';
  position: absolute;
  top: -3px;
  left: 4px;
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--color-paper-2);
  border: 1.2px solid var(--color-ink);
}

.trend__svg {
  display: block;
  max-width: 100%;
  overflow: visible;
}

.trend__bar {
  transform-box: fill-box;
  transform-origin: bottom;
  animation: trend-grow 760ms var(--ease-out) both;
  transition: fill-opacity 180ms ease;
}

.trend__bar:hover {
  fill-opacity: 0.45;
}

.trend__line {
  stroke-dasharray: 520;
  animation: trend-draw 1200ms var(--ease-out) 160ms both;
}

@keyframes trend-grow {
  from {
    transform: scaleY(0);
  }
}

@keyframes trend-draw {
  from {
    stroke-dashoffset: 520;
  }
  to {
    stroke-dashoffset: 0;
  }
}

.trend__empty {
  margin: 0;
  padding: 44px 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.38);
  box-shadow: inset 0 0 0 1px rgba(19, 26, 21, 0.05);
  text-align: center;
  font-size: 12px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.trend__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 6px;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.trend__foot p {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 0;
}

.trend__foot b {
  font-weight: 650;
  color: var(--color-ink);
}

.trend__dot {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--color-line);
}

.trend__avg {
  flex: none;
  font-weight: 600;
  color: var(--color-lime-deep);
}

.trend__avg.is-muted {
  color: var(--color-ink-3);
  font-weight: 500;
}
</style>
