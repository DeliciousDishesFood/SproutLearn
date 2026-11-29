// 学情报告导出：时间范围快捷项、PDF 页数解析与下载（导出结果提示用）。

export type ReportPreset = '7d' | '30d' | 'term' | 'custom'

export const REPORT_PRESET_OPTIONS: { label: string; value: ReportPreset }[] = [
  { label: '近 7 天', value: '7d' },
  { label: '近 30 天', value: '30d' },
  { label: '本学期', value: 'term' },
  { label: '自定义', value: 'custom' },
]

function iso(date: Date): string {
  const pad = (n: number): string => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

/** 快捷区间：结束日固定为今天；本学期按秋季 9/1、春季 2/15 起算。 */
export function presetRange(
  preset: Exclude<ReportPreset, 'custom'>,
  today = new Date(),
): { from: string; to: string } {
  const to = iso(today)
  if (preset === '7d') return { from: iso(new Date(today.getTime() - 6 * 86400000)), to }
  if (preset === '30d') return { from: iso(new Date(today.getTime() - 29 * 86400000)), to }
  const month = today.getMonth() + 1
  const start =
    month >= 9
      ? new Date(today.getFullYear(), 8, 1)
      : month === 1
        ? new Date(today.getFullYear() - 1, 8, 1)
        : new Date(today.getFullYear(), 1, 15)
  // 后端限制区间 ≤180 天；学期过长时以结束日向前取 180 天。
  const earliest = new Date(today.getTime() - 180 * 86400000)
  return { from: iso(start < earliest ? earliest : start), to }
}

/** 从 PDF 字节读页数：优先 /Type /Pages 的 /Count，回退统计页面对象；失败返回 null。 */
export async function countPdfPages(blob: Blob): Promise<number | null> {
  try {
    const text = new TextDecoder('latin1').decode(await blob.arrayBuffer())
    const counted = text.match(/\/Type\s*\/Pages[\s\S]*?\/Count\s+(\d+)/)
    if (counted) return Number(counted[1])
    const objects = text.match(/\/Type\s*\/Page[^s]/g)
    return objects && objects.length > 0 ? objects.length : null
  } catch {
    return null
  }
}

/** 触发浏览器下载（不进入页面跳转）。 */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}
