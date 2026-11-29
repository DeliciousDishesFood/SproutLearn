<script setup lang="ts">
import { computed, ref } from 'vue'
import Icon from './Icon.vue'
import type { CalendarEvent } from '@/lib/dashboard'

const props = withDefaults(
  defineProps<{
    events: CalendarEvent[]
    loading?: boolean
    error?: string
  }>(),
  { loading: false, error: '' },
)

const emit = defineEmits<{ retry: [] }>()

const today = new Date()
today.setHours(0, 0, 0, 0)

const selected = ref(new Date(today))
const cursor = ref(new Date(today.getFullYear(), today.getMonth(), 1))

const weekdays = ['一', '二', '三', '四', '五', '六', '日']
const weekNames = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

function keyOf(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(
    date.getDate(),
  ).padStart(2, '0')}`
}

function sameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  )
}

function addDays(date: Date, days: number): Date {
  const next = new Date(date)
  next.setDate(next.getDate() + days)
  return next
}

const eventsByDate = computed(() => {
  const map = new Map<string, CalendarEvent[]>()
  for (const event of props.events) {
    const list = map.get(event.date)
    if (list) list.push(event)
    else map.set(event.date, [event])
  }
  return map
})

const cells = computed(() => {
  const first = new Date(cursor.value.getFullYear(), cursor.value.getMonth(), 1)
  const offset = (first.getDay() + 6) % 7
  const start = addDays(first, -offset)

  return Array.from({ length: 42 }, (_, index) => {
    const date = addDays(start, index)
    const key = keyOf(date)
    const events = eventsByDate.value.get(key) ?? []
    return {
      key,
      date,
      day: date.getDate(),
      inMonth: date.getMonth() === cursor.value.getMonth(),
      isToday: sameDay(date, today),
      isSelected: sameDay(date, selected.value),
      hasDue: events.some((event) => event.kind === 'due'),
      hasPractice: events.some((event) => event.kind === 'practice'),
    }
  })
})

const monthLabel = computed(
  () => `${cursor.value.getFullYear()} 年 ${cursor.value.getMonth() + 1} 月`,
)

const selectedLabel = computed(() => {
  const date = selected.value
  return `${date.getMonth() + 1} 月 ${date.getDate()} 日 · ${weekNames[date.getDay()]}`
})

const selectedEvents = computed(() => eventsByDate.value.get(keyOf(selected.value)) ?? [])
const selectedDue = computed(() => selectedEvents.value.filter((event) => event.kind === 'due'))
const selectedPractice = computed(() =>
  selectedEvents.value.filter((event) => event.kind === 'practice'),
)

function move(delta: number): void {
  const next = new Date(cursor.value.getFullYear(), cursor.value.getMonth() + delta, 1)
  cursor.value = next
  const sameMonth =
    selected.value.getFullYear() === next.getFullYear() &&
    selected.value.getMonth() === next.getMonth()
  if (!sameMonth) {
    const backToToday =
      today.getFullYear() === next.getFullYear() && today.getMonth() === next.getMonth()
    selected.value = backToToday ? new Date(today) : new Date(next)
  }
}

function goToday(): void {
  cursor.value = new Date(today.getFullYear(), today.getMonth(), 1)
  selected.value = new Date(today)
}

function pick(cell: { date: Date; inMonth: boolean }): void {
  selected.value = new Date(cell.date)
  if (!cell.inMonth) {
    cursor.value = new Date(cell.date.getFullYear(), cell.date.getMonth(), 1)
  }
}

function cellLabel(cell: {
  date: Date
  inMonth: boolean
  isToday: boolean
  hasDue: boolean
  hasPractice: boolean
}): string {
  const date = `${cell.date.getMonth() + 1} 月 ${cell.date.getDate()} 日`
  const extras = [
    cell.isToday ? '今天' : '',
    cell.hasDue ? '有作业截止' : '',
    cell.hasPractice ? '有作答记录' : '',
  ].filter(Boolean)
  return extras.length ? `${date}，${extras.join('，')}` : date
}
</script>

<template>
  <section class="cal panel-glass" aria-label="学习日历">
    <header class="cal__head">
      <div>
        <p class="eyebrow">PLAN · 日历</p>
        <h2 class="cal__month">{{ monthLabel }}</h2>
      </div>
      <div class="cal__nav">
        <button type="button" aria-label="上个月" @click="move(-1)">
          <Icon name="arrowLeft" :size="14" />
        </button>
        <button type="button" aria-label="下个月" @click="move(1)">
          <Icon name="arrowRight" :size="14" />
        </button>
        <button class="cal__today" type="button" @click="goToday">今天</button>
      </div>
    </header>

    <p v-if="error" class="cal__status" role="alert">
      <Icon name="info" :size="12" />
      <span>{{ error }}</span>
      <button type="button" @click="emit('retry')">重试</button>
    </p>

    <div v-if="loading" class="cal__loading" aria-label="日历加载中">
      <span v-for="name in weekdays" :key="name" class="cal__weekday">{{ name }}</span>
      <i v-for="index in 42" :key="index" class="cal__skeleton" />
    </div>

    <div v-else class="cal__grid" role="grid" :aria-label="monthLabel">
      <span v-for="name in weekdays" :key="name" class="cal__weekday" role="columnheader">
        {{ name }}
      </span>
      <button
        v-for="cell in cells"
        :key="cell.key"
        type="button"
        role="gridcell"
        class="cal__day"
        :class="{
          'is-muted': !cell.inMonth,
          'is-today': cell.isToday,
          'is-selected': cell.isSelected,
        }"
        :aria-label="cellLabel(cell)"
        :aria-selected="cell.isSelected"
        @click="pick(cell)"
      >
        <span class="cal__num">{{ cell.day }}</span>
        <span v-if="cell.hasDue || cell.hasPractice" class="cal__dots" aria-hidden="true">
          <i v-if="cell.hasDue" class="cal__dot cal__dot--due" />
          <i v-if="cell.hasPractice" class="cal__dot cal__dot--practice" />
        </span>
      </button>
    </div>

    <footer class="cal__foot">
      <p class="cal__foot-date">{{ selectedLabel }}</p>

      <template v-if="selectedEvents.length">
        <p v-for="event in selectedDue.slice(0, 2)" :key="`due-${event.id ?? event.label}`" class="cal__foot-event">
          <span class="cal__foot-dot cal__foot-dot--due" />
          <span><b>截止：</b>{{ event.label }}</span>
        </p>
        <p
          v-for="event in selectedPractice.slice(0, 2)"
          :key="`practice-${event.id ?? event.label}`"
          class="cal__foot-event"
        >
          <span class="cal__foot-ring" />
          <span><b>完成：</b>{{ event.label }}</span>
        </p>
      </template>
      <p v-else-if="loading" class="cal__foot-event is-empty">正在读取截止日与练习记录…</p>
      <p v-else class="cal__foot-event is-empty">没有安排，适合轻松复盘。</p>
    </footer>
  </section>
</template>

<style scoped>
.cal {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
  padding: 22px 20px 18px;
  background:
    radial-gradient(90% 80% at 100% 0%, rgba(126, 176, 255, 0.14), transparent 62%),
    linear-gradient(165deg, rgba(255, 255, 255, 0.84), rgba(255, 255, 255, 0.48));
}

.cal__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.cal__month {
  margin: 8px 0 0;
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.035em;
  line-height: 1.2;
}

.cal__nav {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
}

.cal__nav button {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  border: 1px solid rgba(255, 255, 255, 0.76);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.44);
  color: var(--color-ink-2);
  transition:
    background var(--dur),
    color var(--dur),
    border-color var(--dur);
}

.cal__nav button:hover {
  border-color: rgba(19, 26, 21, 0.16);
  background: rgba(255, 255, 255, 0.84);
  color: var(--color-ink);
}

.cal__nav .cal__today {
  width: auto;
  padding: 0 10px;
  border-color: var(--color-lime-line);
  border-radius: 999px;
  background: var(--color-lime-wash);
  font-size: 9.5px;
  font-weight: 650;
  color: var(--color-lime-deep);
}

.cal__nav .cal__today:hover {
  border-color: var(--color-lime);
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.cal__status {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 10px 0 0;
  padding: 7px 9px;
  border-radius: 9px;
  background: rgba(180, 85, 63, 0.07);
  font-size: 9.5px;
  line-height: 1.45;
  color: #8f3f2e;
}

.cal__status span {
  flex: 1;
  min-width: 0;
}

.cal__status button {
  flex: none;
  border: 0;
  background: transparent;
  padding: 0;
  font-size: 9.5px;
  font-weight: 650;
  color: #8f3f2e;
  text-decoration: underline;
}

.cal__grid,
.cal__loading {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 2px;
  margin-top: 14px;
}

.cal__weekday {
  padding-bottom: 5px;
  text-align: center;
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: var(--color-ink-3);
}

.cal__skeleton {
  display: block;
  height: 36px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.045);
  animation: cal-pulse 1.4s ease-in-out infinite;
}

@keyframes cal-pulse {
  50% {
    background: rgba(19, 26, 21, 0.075);
  }
}

.cal__day {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  min-width: 0;
  height: 36px;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: var(--color-ink-2);
  font-size: 11px;
  transition:
    background var(--dur),
    color var(--dur);
}

.cal__day:hover {
  background: rgba(255, 255, 255, 0.6);
  color: var(--color-ink);
}

.cal__day.is-muted {
  color: var(--color-ink-3);
  opacity: 0.38;
}

.cal__day.is-selected {
  background: rgba(154, 230, 0, 0.11);
}

.cal__num {
  display: grid;
  place-items: center;
  width: 25px;
  height: 25px;
  border-radius: 50%;
}

.cal__day.is-today .cal__num {
  background: var(--color-lime);
  font-weight: 650;
  color: #18220a;
}

.cal__day.is-today:hover .cal__num {
  background: var(--color-lime-hi);
}

.cal__day.is-selected:not(.is-today) .cal__num {
  box-shadow: inset 0 0 0 1.5px var(--color-ink);
  font-weight: 600;
  color: var(--color-ink);
}

.cal__day.is-selected.is-today .cal__num {
  box-shadow: 0 0 0 2px rgba(19, 26, 21, 0.16);
}

.cal__dots {
  display: flex;
  align-items: center;
  gap: 3px;
  height: 5px;
}

/* 截止：实心黑点；作答：灰色空心圈；两者同现时并列。 */
.cal__dot--due {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--color-ink);
}

.cal__dot--practice {
  width: 5px;
  height: 5px;
  border: 1px solid rgba(19, 26, 21, 0.34);
  border-radius: 50%;
  background: transparent;
}

.cal__foot {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--color-line-soft);
}

.cal__foot-date {
  margin: 0;
  font-size: 9px;
  font-weight: 650;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
}

.cal__foot-event {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 0;
  min-width: 0;
  font-size: 11px;
  line-height: 1.45;
  color: var(--color-ink-2);
}

.cal__foot-event > span:last-child {
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.cal__foot-event b {
  font-weight: 650;
  color: var(--color-ink);
}

.cal__foot-event.is-empty {
  display: block;
  color: var(--color-ink-3);
}

.cal__foot-dot {
  flex: none;
  width: 4px;
  height: 4px;
  margin-top: 6px;
  border-radius: 50%;
}

.cal__foot-dot--due {
  background: var(--color-ink);
}

.cal__foot-ring {
  flex: none;
  width: 4px;
  height: 4px;
  margin-top: 6px;
  border: 1px solid rgba(19, 26, 21, 0.38);
  border-radius: 50%;
}

@media (max-width: 760px) {
  .cal__day,
  .cal__skeleton {
    height: 42px;
  }

  .cal__day {
    font-size: 12px;
  }
}
</style>
