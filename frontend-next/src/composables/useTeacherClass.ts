import { computed, ref, type ComputedRef } from 'vue'
import { classesApi } from '@/api'
import type { ClassDetail } from '@/api/types'
import { uiStore } from '@/stores/ui'

/** 教师业务错误统一翻译；页面不再各写一套 code → 文案。 */
export function teacherErrorMessage(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  switch (code) {
    case 40301:
      return '当前账号不是教师，无法访问教学功能'
    case 40302:
      return '这个班级不属于当前账号'
    case 40305:
      return '班级已归档，先恢复班级再操作'
    case 40401:
      return '内容不存在或已被删除'
    case 40909:
      return '题目已被已发布试卷引用，不能删除'
    case 40912:
      return '题库里还有题目，先清空题目再删除题库'
    case 40913:
      return '题库名称重复，换一个名称再试'
    case 42203:
      return '导入内容有格式错误，请按提示修正后再试'
    case 41501:
      return '不支持这种文件格式，请改用 .txt / .md / .csv'
    case 41301:
    case 41302:
      return '文件太大，请拆分后分批导入'
    case 42901:
      return '操作太频繁，请稍后再试'
    case 50301:
      return 'AI 识别暂不可用，请稍后重试或先用模板预览'
    case 40001:
      return cause instanceof Error && cause.message ? cause.message : '提交内容不合法'
    case -1:
      return '暂时连不上服务器，请确认后端已启动'
    default:
      return cause instanceof Error && cause.message ? cause.message : fallback
  }
}

/**
 * 教师班级上下文：只认路由 :classId，加载详情并写入 uiStore；
 * 绝不使用学生端的全局 activeClassId。
 */
export function useTeacherClass(classId: ComputedRef<number>) {
  const detail = ref<ClassDetail | null>(null)
  const loadingClass = ref(true)
  const classError = ref('')

  const className = computed(() => detail.value?.class_name ?? '班级')
  const archived = computed(() => detail.value?.status === 0)
  const classPath = computed(() => `/teacher/classes/${classId.value}`)

  async function loadClass(): Promise<boolean> {
    loadingClass.value = true
    classError.value = ''
    try {
      detail.value = await classesApi.detail(classId.value)
      uiStore.setTeacherClass(classId.value)
      return true
    } catch (cause) {
      detail.value = null
      classError.value = teacherErrorMessage(cause, '班级信息加载失败')
      return false
    } finally {
      loadingClass.value = false
    }
  }

  return { detail, loadingClass, classError, className, archived, classPath, loadClass }
}
