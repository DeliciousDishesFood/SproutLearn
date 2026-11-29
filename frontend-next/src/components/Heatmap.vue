<script setup lang="ts">
import { computed } from 'vue'
import type { ActivityDay } from '@/api/types'

interface HeatCell {
  key: string
  label: string
  value: number
  future: boolean
  today: boolean
}

const props = withDefaults(
  defineProps<{
    days: ActivityDay[]
    weeks?: number
    streak?: number
    todayXp?: number
  }>(),
  { weeks: 12, streak: 0, todayXp: 0 },
)

const weekdayNames = ['一', '二', '三', '四', '五', '六', '日']

function startOfDay(date: Date): Date {
  const next = new Date(date)
  next.setHours(0, 0, 0, 0)
  return next
}

function addDays(date: Date, days: number): Date {
  const next = new Date(date)
  next.setDate(next.getDate() + days)
  return next
}

function keyOf(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(
    date.getDate(),
  ).padStart(2, '0')}`
}

const today = startOfDay(new Date())
const todayKey = keyOf(today)
const answerMap = computed(
  () => new Map(props.days.map((day) => [day.date, Math.max(0, day.answers ?? 0)])),
)

const weekGrid = computed<HeatCell[][]>(() => {
  const dow = (today.getDay() + 6) % 7
  const monday = addDays(today, -dow)
  const start = addDays(monday, -(props.weeks - 1) * 7)

  return Array.from({ length: props.weeks }, (_, weekIndex) =>
    Array.from({ length: 7 }, (_, dayIndex) => {
      const date = addDays(start, weekIndex * 7 + dayIndex)
      const key = keyOf(date)
      const future = date.getTime() > today.getTime()
      return {
        key,
        label: `${date.getMonth() + 1} 月 ${date.getDate()} 日`,
        value: future ? 0 : (answerMap.value.get(key) ?? 0),
        future,
        today: key === todayKey,
      }
    }),
  )
})

const flatCells = computed(() => weekGrid.value.flat())
const total = computed(() =>
  flatCells.value.reduce((sum, cell) => sum + (cell.future ? 0 : cell.value), 0),
)
const activeDays = computed(
  () => flatCells.value.filter((cell) => !cell.future && cell.value > 0).length,
)

const rangeLabel = computed(() => {
  const dow = (today.getDay() + 6) % 7
  const start = addDays(today, -((props.weeks - 1) * 7 + dow))
  return `${start.getMonth() + 1} 月 — ${today.getMonth() + 1} 月`
})

const ariaLabel = computed(
  () => `近 ${props.weeks} 周练习热力图，${activeDays.value} 天有练习，共 ${total.value} 题。`,
)

function levelOf(value: number): number {
  if (value <= 0) return 0
  if (value <= 2) return 1
  if (value <= 4) return 2
  if (value <= 6) return 3
  return 4
}
</script>

<template>
  <div class="heat" role="group" :aria-label="ariaLabel">
    <div class="heat__head">
      <p class="heat__kicker">DAILY RHYTHM · {{ rangeLabel }}</p>
      <div class="heat__legend" aria-hidden="true">
        <span>少</span>
        <i v-for="level in 5" :key="level" :class="`is-${level - 1}`" />
        <span>多</span>
      </div>
    </div>

    <div class="heat__body">
      <div class="heat__dow" aria-hidden="true">
        <span v-for="name in weekdayNames" :key="name">{{ name }}</span>
      </div>
      <div class="heat__weeks" aria-hidden="true">
        <div v-for="(week, weekIndex) in weekGrid" :key="weekIndex" class="heat__week">
          <span
            v-for="cell in week"
            :key="cell.key"
            class="heat__cell"
            :class="[
              `is-${levelOf(cell.value)}`,
              { 'is-today': cell.today, 'is-future': cell.future },
            ]"
            :title="cell.future ? '' : `${cell.label} · ${cell.value} 题`"
          />
        </div>
      </div>
    </div>

    <div class="heat__foot">
      <p>
        <b>{{ activeDays }}</b> / {{ weeks * 7 }} 天有练习
        <span class="heat__dot" />
        连续 <b>{{ streak }}</b> 天
      </p>
      <p class="heat__xp mono">今日 +{{ todayXp }} XP</p>
    </div>
  </div>
</template>

<style scoped>
.heat {
  width: 100%;
  max-width: 500px;
  min-width: 0;
}

.heat__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.heat__kicker {
  margin: 0;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.14em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.heat__legend {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: none;
  font-size: 9px;
  color: var(--color-ink-3);
}

.heat__legend i {
  display: block;
  width: 10px;
  height: 10px;
  border-radius: 3px;
}

.heat__legend i.is-0 {
  background: rgba(19, 26, 21, 0.06);
}

.heat__legend i.is-1 {
  background: rgba(154, 230, 0, 0.16);
}

.heat__legend i.is-2 {
  background: rgba(154, 230, 0, 0.32);
}

.heat__legend i.is-3 {
  background: rgba(154, 230, 0, 0.52);
}

.heat__legend i.is-4 {
  background: rgba(154, 230, 0, 0.78);
}

.heat__body {
  display: flex;
  align-items: stretch;
  gap: 8px;
}

.heat__dow {
  display: grid;
  grid-template-rows: repeat(7, 1fr);
  gap: 4px;
  flex: none;
  width: 14px;
  font-size: 8.5px;
  color: var(--color-ink-3);
}

.heat__dow span {
  display: grid;
  place-items: center;
  line-height: 1;
}

.heat__weeks {
  display: flex;
  flex: 1;
  gap: 4px;
  min-width: 0;
}

.heat__week {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.heat__cell {
  display: block;
  width: 100%;
  aspect-ratio: 1;
  border-radius: 4px;
  background: rgba(19, 26, 21, 0.06);
  transition: transform 180ms var(--ease-out);
}

.heat__cell.is-1 {
  background: rgba(154, 230, 0, 0.16);
}

.heat__cell.is-2 {
  background: rgba(154, 230, 0, 0.32);
}

.heat__cell.is-3 {
  background: rgba(154, 230, 0, 0.52);
}

.heat__cell.is-4 {
  background: rgba(154, 230, 0, 0.78);
}

.heat__cell.is-future {
  background: transparent;
  box-shadow: inset 0 0 0 1px rgba(19, 26, 21, 0.045);
}

.heat__cell.is-today {
  box-shadow: 0 0 0 1.5px var(--color-ink);
}

.heat__cell:hover:not(.is-future) {
  transform: scale(1.1);
}

.heat__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 14px;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.heat__foot p {
  margin: 0;
}

.heat__foot b {
  font-weight: 650;
  color: var(--color-ink);
}

.heat__dot {
  display: inline-block;
  width: 4px;
  height: 4px;
  margin: 0 5px 1px;
  border-radius: 50%;
  background: var(--color-lime-deep);
}

.heat__xp {
  flex: none;
  font-weight: 600;
  color: var(--color-lime-deep);
}
</style>
