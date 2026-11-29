<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    name: string
    size?: number
    stroke?: number
  }>(),
  { size: 18, stroke: 1.7 },
)

const paths: Record<string, string> = {
  leaf: 'M12 21v-7|M12 14c0-4 3-7 7-7 0 4-3 7-7 7Z|M12 14c0-3-2.5-5.5-5.5-5.5 0 3 2.5 5.5 5.5 5.5Z',
  sun: 'M12 4V2M12 22v-2M4 12H2M22 12h-2M5.6 5.6 4.2 4.2M19.8 19.8l-1.4-1.4M18.4 5.6l1.4-1.4M4.2 19.8l1.4-1.4|M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z',
  book: 'M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5V5.5Z|M20 18v3H6.5A2.5 2.5 0 0 1 4 18.5',
  message:
    'M20 12a8 8 0 0 1-11.6 7.1L4 20l1-4.2A8 8 0 1 1 20 12Z|M8.5 11h7|M8.5 14h4',
  arrowRight: 'M4 12h15|M13 6l6 6-6 6',
  arrowUpRight: 'M7 17 17 7|M8 7h9v9',
  arrowLeft: 'M20 12H5|M11 18l-6-6 6-6',
  clock: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z|M12 7v5l3.2 2',
  check: 'm5 12.5 4.5 4.5L19 7',
  chevronRight: 'm9 5 7 7-7 7',
  chevronDown: 'm6 9 6 6 6-6',
  send: 'm4 12 16-8-5.5 16-3.5-6.5L4 12Z|M11 13.5 20 4',
  refresh: 'M20 11a8 8 0 1 0-.7 4.3|M20 4v7h-7',
  mail: 'M3 6.5A2.5 2.5 0 0 1 5.5 4h13A2.5 2.5 0 0 1 21 6.5v11a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 17.5v-11Z|m4 7 8 6 8-6',
  lock: 'M6 11h12v9H6v-9Z|M8.5 11V7.5a3.5 3.5 0 1 1 7 0V11',
  eye: 'M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z|M12 9.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5Z',
  eyeOff:
    'M4 4l16 16|M9.9 5.9A9.8 9.8 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a17 17 0 0 1-3 3.8|M6.4 8.4A17.6 17.6 0 0 0 2.5 12S6 18.5 12 18.5c1.8 0 3.3-.5 4.6-1.3|M10 10a2.8 2.8 0 0 0 4 4',
  flame: 'M12 3c3 4 6 6 6 10a6 6 0 0 1-12 0c0-2 1-3.5 2.5-5C9 9.6 9.5 11 11 11c0-3 1-5 1-8Z',
  close: 'M6 6l12 12|M18 6 6 18',
  sparkle:
    'M12 3.5 13.6 9 19 10.5 13.6 12 12 17.5 10.4 12 5 10.5 10.4 9 12 3.5Z|M19 16l.7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7L19 16Z',
  target:
    'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z|M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z|M12 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z',
  chart: 'M4 20V4|M4 20h16|M8 17v-5|M13 17V8|M18 17v-8',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z|M4.5 20a7.5 7.5 0 0 1 15 0',
  logout: 'M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3|M10 8l-4 4 4 4|M6 12h9',
  plus: 'M12 5v14|M5 12h14',
  calendar: 'M5 6h14v14H5V6Z|M8 3v4|M16 3v4|M5 10h14',
  menu: 'M4 7h16|M4 12h16|M4 17h16',
  dots: 'M6 12h.01|M12 12h.01|M18 12h.01',
  play: 'M9 6.5 18 12l-9 5.5v-11Z',
  info: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Z|M12 11v5|M12 8h.01',
  alert: 'M12 3 22 20H2L12 3Z|M12 9v5|M12 17h.01',
  copy: 'M9 9h10v10H9V9Z|M5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1',
  file: 'M6 3h8l4 4v14H6V3Z|M14 3v5h5|M9 12h6|M9 16h6',
  edit: 'M4 20h4L19 9a2.1 2.1 0 0 0-4-4L4 16v4Z|M14 6l4 4',
  trash: 'M4 7h16|M9 7V4h6v3|M6 7l1 13h10l1-13|M10 11v5|M14 11v5',
  search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14Z|m16.5 16.5 4 4',
  upload: 'M12 16V4|M7 9l5-5 5 5|M4 16v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3',
  download: 'M12 4v12|M7 11l5 5 5-5|M4 20h16',
  layers: 'm12 3 9 5-9 5-9-5 9-5Z|m3 12 9 5 9-5|m3 16 9 5 9-5',
}

const list = computed(() => (paths[props.name] ?? '').split('|').filter(Boolean))
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    :stroke-width="stroke"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <path v-for="(d, index) in list" :key="index" :d="d" />
  </svg>
</template>
