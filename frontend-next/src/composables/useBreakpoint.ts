import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

export type Breakpoint = 'mobile' | 'tablet' | 'laptop' | 'desktop' | 'wide'

const width = ref(typeof window === 'undefined' ? 1440 : window.innerWidth)
const height = ref(typeof window === 'undefined' ? 900 : window.innerHeight)
let subscribers = 0
let frame = 0

function sync(): void {
  if (typeof window === 'undefined') return
  width.value = window.innerWidth
  height.value = window.innerHeight
}

function onResize(): void {
  if (frame) return
  frame = requestAnimationFrame(() => {
    frame = 0
    sync()
  })
}

function subscribe(): void {
  if (typeof window === 'undefined') return
  subscribers += 1
  if (subscribers === 1) {
    sync()
    window.addEventListener('resize', onResize, { passive: true })
  }
}

function unsubscribe(): void {
  if (typeof window === 'undefined') return
  subscribers = Math.max(0, subscribers - 1)
  if (subscribers === 0) {
    window.removeEventListener('resize', onResize)
    if (frame) {
      cancelAnimationFrame(frame)
      frame = 0
    }
  }
}

/**
 * 五档断点（补充包 §4.5）：
 * 390 手机 / 768 平板竖 / 1024 平板横 / 1440 笔记本 / 1920 大屏。
 */
export function useBreakpoint() {
  if (typeof window !== 'undefined') sync()
  onMounted(subscribe)
  onBeforeUnmount(unsubscribe)

  const breakpoint = computed<Breakpoint>(() => {
    if (width.value >= 1920) return 'wide'
    if (width.value >= 1440) return 'desktop'
    if (width.value >= 1024) return 'laptop'
    if (width.value >= 768) return 'tablet'
    return 'mobile'
  })

  return {
    width,
    height,
    breakpoint,
    isMobile: computed(() => width.value < 768),
    isTablet: computed(() => width.value >= 768 && width.value < 1024),
    isLaptop: computed(() => width.value >= 1024 && width.value < 1440),
    isDesktop: computed(() => width.value >= 1440 && width.value < 1920),
    isWide: computed(() => width.value >= 1920),
  }
}
