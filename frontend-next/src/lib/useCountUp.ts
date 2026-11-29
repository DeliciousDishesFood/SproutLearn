import { onBeforeUnmount, ref } from 'vue'

/** 数字进入视口时做一次克制的计数，不在值变化时反复跳动。 */
export function useCountUp(target: () => number, duration = 900) {
  const value = ref(0)
  let raf = 0
  let started = false

  function run() {
    if (started) return
    started = true
    const end = target()
    const start = performance.now()
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - progress, 3)
      value.value = Math.round(end * eased)
      if (progress < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
  }

  onBeforeUnmount(() => cancelAnimationFrame(raf))

  return { value, run }
}
