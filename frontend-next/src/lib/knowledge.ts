/** 知识库通用：状态文案、文件大小、上传格式。 */

export const KNOWLEDGE_EXT = ['pdf', 'doc', 'docx', 'ppt', 'pptx', 'md', 'txt'] as const
export const KNOWLEDGE_ACCEPT = KNOWLEDGE_EXT.map((ext) => `.${ext}`).join(',')
export const KNOWLEDGE_MAX_FILES = 20
export const KNOWLEDGE_MAX_TOTAL_MB = 100

export type KnowledgeTone = 'ok' | 'warn' | 'danger' | 'muted'

export function knowledgeStatusLabel(status: number): string {
  switch (status) {
    case 1:
      return '解析中'
    case 2:
      return '可用'
    case 3:
      return '解析失败'
    default:
      return '未知'
  }
}

export function knowledgeStatusTone(status: number): KnowledgeTone {
  if (status === 2) return 'ok'
  if (status === 1) return 'warn'
  if (status === 3) return 'danger'
  return 'muted'
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  let value = bytes
  let index = 0
  while (value >= 1024 && index < units.length - 1) {
    value /= 1024
    index += 1
  }
  return `${value >= 10 || index === 0 ? Math.round(value) : value.toFixed(1)} ${units[index]}`
}

export function fileExtOf(name: string): string {
  const dot = name.lastIndexOf('.')
  return dot >= 0 ? name.slice(dot + 1).toLowerCase() : ''
}

/** 与后端 UPLOAD_ALLOWED_EXT 保持一致；上传前先挡一层。 */
export function isAllowedKnowledgeFile(name: string): boolean {
  return (KNOWLEDGE_EXT as readonly string[]).includes(fileExtOf(name))
}
