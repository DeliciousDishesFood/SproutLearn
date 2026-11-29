import { onBeforeUnmount, onMounted, ref } from 'vue'

/** 让 SVG 图表按容器实际像素宽绘制，避免移动端文字被整体缩放。 */
export function useWidth(fallback = 240) {
  const el = ref<HTMLElement | null>(null)
  const width = ref(fallback)
  let observer: ResizeObserver | null = null

  onMounted(() => {
    if (!el.value) return
    width.value = Math.max(240, el.value.clientWidth)
    observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (entry) width.value = Math.max(240, Math.round(entry.contentRect.width))
    })
    observer.observe(el.value)
  })

  onBeforeUnmount(() => observer?.disconnect())

  return { el, width }
}
