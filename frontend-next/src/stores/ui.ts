import { computed, reactive } from 'vue'
import { classesApi } from '@/api'
import type { ClassListItem, MyClassItem } from '@/api/types'
import { SESSION_CLEARED_EVENT } from '@/api/client'
import { toast } from '@/composables/useToast'
import { session } from '@/lib/session'

export interface ClassOption {
  id: number
  name: string
  courseName: string
  active: boolean
  studentCount?: number
}

const state = reactive({
  classes: [] as ClassOption[],
  loaded: false,
  loading: false,
  error: '',
  menuOpen: false,
  classPickerOpen: false,
  /** 教师端当前浏览班级；学生端以 session.user.class_id 为准。 */
  teacherClassId: null as number | null,
})

function fromStudent(row: MyClassItem): ClassOption {
  return {
    id: row.class_id,
    name: row.class_name ?? row.course_name ?? `班级 ${row.class_id}`,
    courseName: row.course_name ?? '',
    active: row.is_active || row.class_id === session.activeClassId.value,
  }
}

function fromTeacher(row: ClassListItem): ClassOption {
  return {
    id: row.id,
    name: row.class_name,
    courseName: row.course_name,
    active: row.id === state.teacherClassId,
    studentCount: row.student_count,
  }
}

const currentClass = computed<ClassOption | null>(() => {
  if (session.role.value === 'teacher') {
    return state.classes.find((item) => item.id === state.teacherClassId) ?? state.classes[0] ?? null
  }
  return state.classes.find((item) => item.id === session.activeClassId.value) ?? null
})

let inflight: Promise<ClassOption[]> | null = null

async function fetchClasses(): Promise<ClassOption[]> {
  state.loading = true
  state.error = ''
  try {
    if (session.role.value === 'teacher') {
      const page = await classesApi.list({ page: 1, page_size: 50 })
      state.classes = page.list.map(fromTeacher)
      if (state.teacherClassId === null) state.teacherClassId = state.classes[0]?.id ?? null
    } else {
      const result = await classesApi.mine()
      state.classes = result.list.map(fromStudent)
    }
    state.classes = state.classes.map((item) => ({
      ...item,
      active:
        session.role.value === 'teacher'
          ? item.id === state.teacherClassId
          : item.id === session.activeClassId.value,
    }))
    state.loaded = true
    return state.classes
  } catch (cause) {
    state.error = cause instanceof Error ? cause.message : '班级加载失败'
    return state.classes
  } finally {
    state.loading = false
  }
}

async function loadClasses(force = false): Promise<ClassOption[]> {
  if (!session.isLoggedIn.value) return []
  if (state.loaded && !force) return state.classes
  if (inflight) return inflight
  inflight = fetchClasses()
  try {
    return await inflight
  } finally {
    inflight = null
  }
}

/** 用页面已拉到的列表回填全局班级状态，避免再发一次 page_size=50。 */
function setClasses(rows: ClassListItem[]): void {
  state.classes = rows.map(fromTeacher)
  if (state.teacherClassId === null) state.teacherClassId = state.classes[0]?.id ?? null
  state.classes = state.classes.map((item) => ({
    ...item,
    active: item.id === state.teacherClassId,
  }))
  state.loaded = true
}

/** 学生切班唯一入口：activate → 更新 user → 可见提示。 */
async function activateStudentClass(classId: number): Promise<ClassOption | null> {
  const target = state.classes.find((item) => item.id === classId)
  if (!target) return null
  if (session.activeClassId.value === classId) {
    state.classes = state.classes.map((item) => ({ ...item, active: item.id === classId }))
    return target
  }
  try {
    await session.ensureActiveClass(classId)
    state.classes = state.classes.map((item) => ({ ...item, active: item.id === classId }))
    toast.success(`已切换到课程《${target.courseName || target.name}》`)
    return target
  } catch (cause) {
    const code = (cause as { code?: number }).code
    if (code === 40305) toast.error('班级已归档，请重新选择')
    else if (code === 40916) toast.error('尚未加入班级，请先加入')
    else toast.error('切换失败，请稍后重试')
    return null
  }
}

function setTeacherClass(classId: number): void {
  state.teacherClassId = classId
  state.classes = state.classes.map((item) => ({ ...item, active: item.id === classId }))
}

function reset(): void {
  state.classes = []
  state.loaded = false
  state.loading = false
  state.error = ''
  state.menuOpen = false
  state.classPickerOpen = false
  state.teacherClassId = null
}

if (typeof window !== 'undefined') {
  window.addEventListener(SESSION_CLEARED_EVENT, reset)
}

export const uiStore = {
  state,
  classes: computed(() => state.classes),
  currentClass,
  loading: computed(() => state.loading),
  loadClasses,
  setClasses,
  activateStudentClass,
  setTeacherClass,
  openMenu: () => {
    state.menuOpen = true
  },
  closeMenu: () => {
    state.menuOpen = false
  },
  openClassPicker: () => {
    state.classPickerOpen = true
  },
  closeClassPicker: () => {
    state.classPickerOpen = false
  },
  reset,
}
