<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    values: number[]
    width?: number
    height?: number
    invert?: boolean
  }>(),
  { width: 132, height: 44, invert: false },
)

const geometry = computed(() => {
  const values = props.values.length ? props.values : [0, 0]
  const max = Math.max(...values)
  const min = Math.min(...values)
  const span = Math.max(1, max - min)
  const pad = 4
  const stepX = (props.width - pad * 2) / Math.max(1, values.length - 1)
  const points = values.map((value, index) => {
    const ratio = (value - min) / span
    const y = pad + (1 - ratio) * (props.height - pad * 2)
    return { x: pad + index * stepX, y }
  })
  const line = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')
  const area = `${line} L${points[points.length - 1].x},${props.height} L${points[0].x},${props.height} Z`
  return { points, line, area }
})

const last = computed(() => geometry.value.points[geometry.value.points.length - 1])
</script>

<template>
  <svg :width="width" :height="height" :viewBox="`0 0 ${width} ${height}`" fill="none" aria-hidden="true">
    <path :d="geometry.area" fill="var(--color-lime)" fill-opacity="0.14" />
    <path
      :d="geometry.line"
      :stroke="invert ? 'var(--color-paper)' : 'var(--color-ink)'"
      stroke-width="1.6"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
    <circle :cx="last.x" :cy="last.y" r="3" fill="var(--color-lime)" />
  </svg>
</template>
