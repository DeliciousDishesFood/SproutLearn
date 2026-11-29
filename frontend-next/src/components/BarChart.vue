<script setup lang="ts">
import { computed } from 'vue'
import { useWidth } from '@/lib/useWidth'

interface Item {
  date?: string
  label: string
  value: number
  highlight?: boolean
}

const props = withDefaults(
  defineProps<{
    items: Item[]
    height?: number
    emptyText?: string
  }>(),
  { height: 156, emptyText: '这段时间还没有练习记录' },
)

const { el, width } = useWidth(260)

const PAD_TOP = 16
const LABEL_H = 24
const plotH = computed(() => props.height - PAD_TOP - LABEL_H)
const max = computed(() => Math.max(1, ...props.items.map((item) => item.value)))
const slot = computed(() => width.value / Math.max(1, props.items.length))
const barW = computed(() => Math.max(6, Math.min(18, slot.value * 0.42)))
const empty = computed(() => props.items.every((item) => item.value === 0))

const bars = computed(() =>
  props.items.map((item, index) => {
    const h = Math.round((item.value / max.value) * plotH.value)
    return {
      ...item,
      x: index * slot.value + (slot.value - barW.value) / 2,
      y: PAD_TOP + plotH.value - h,
      w: barW.value,
      h: Math.max(item.value > 0 ? 4 : 2, h),
      cx: index * slot.value + slot.value / 2,
      showLabel:
        props.items.length <= 8 ||
        width.value > 520 ||
        (index % 3 === 0 && props.items.length - 1 - index >= 2) ||
        index === props.items.length - 1,
    }
  }),
)

const baseline = computed(() => PAD_TOP + plotH.value)
const summary = computed(
  () => `近 ${props.items.length} 天答题数：${props.items.map((i) => `${i.label} ${i.value}`).join('、')}`,
)
</script>

<template>
  <div ref="el" class="w-full">
    <p v-if="empty" class="py-10 text-center text-[12px] text-ink-3">{{ emptyText }}</p>
    <svg
      v-else
      :width="width"
      :height="height"
      role="img"
      :aria-label="summary"
      class="block max-w-full overflow-visible"
    >
      <line
        :x1="0"
        :x2="width"
        :y1="baseline"
        :y2="baseline"
        stroke="var(--color-line)"
        stroke-width="1"
      />
      <g v-for="(bar, index) in bars" :key="bar.date ?? bar.label">
        <title>{{ bar.label }}：{{ bar.value }} 题</title>
        <rect
          :x="bar.x"
          :y="bar.y"
          :width="bar.w"
          :height="bar.h"
          rx="6"
          :fill="bar.highlight ? 'var(--color-lime)' : 'var(--color-ink)'"
          :fill-opacity="bar.highlight ? 1 : bar.value > 0 ? 0.16 : 0.06"
          class="bar"
          :style="{ animationDelay: `${index * 32}ms` }"
        />
        <text
          v-if="bar.showLabel"
          :x="bar.cx"
          :y="height - 7"
          text-anchor="middle"
          font-size="9.5"
          font-weight="500"
          :fill="bar.highlight ? 'var(--color-ink-2)' : 'var(--color-ink-3)'"
          class="mono"
        >
          {{ bar.label }}
        </text>
      </g>
      <circle
        v-if="bars.length"
        :cx="bars[bars.length - 1].cx"
        :cy="bars[bars.length - 1].y - 7"
        r="2.5"
        fill="var(--color-lime-deep)"
      />
    </svg>
  </div>
</template>

<style scoped>
.bar {
  transform-box: fill-box;
  transform-origin: bottom;
  animation: grow-bar 760ms var(--ease-out) both;
  transition: fill-opacity 180ms ease;
}

.bar:hover {
  fill-opacity: 0.42;
}
</style>
