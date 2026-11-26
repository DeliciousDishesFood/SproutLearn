<script setup lang="ts">
// 学生课程列表：呈现层用「课程」表达，底层仍是 class_id（不新增实体/接口）。
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { KeyRound, Plus, ScanLine } from 'lucide-vue-next'
import BaseButton from '@/components/ui/BaseButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import CourseCard from '@/components/business/CourseCard.vue'
import { enrollmentsApi } from '@/api/enrollments'
import { papersApi } from '@/api/papers'
import { toUserMessage } from '@/api/client'
import type { MyClassItem } from '@/api/contract'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { useToast } from '@/composables/useToast'

const auth = useAuthStore()
const ui = useUiStore()
const router = useRouter()
const toast = useToast()

const classes = ref<MyClassItem[]>([])
const loading = ref(true)
const errorText = ref('')
const statsLoading = ref(false)
const stats = ref<{ pending: number; latestTitle: string | null; latestDue: string | null } | null>(null)
const switchingId = ref<number | null>(null)

const active = computed(() => classes.value.find((item) => item.is_active) ?? null)
const activeClassId = computed(() => active.value?.class_id ?? null)

/** 作业统计只能读取当前课程（后端按会话 class_id 鉴权），其余课程如实提示切换。 */
async function loadStats(): Promise<void> {
  if (!activeClassId.value) {
    stats.value = null
    return
  }
  statsLoading.value = true
  try {
    const result = await papersApi.list(activeClassId.value, { page: 1, page_size: 100 })
    const homeworks = result.list.filter((paper) => paper.kind === 'homework')
    const pending = homeworks.filter((paper) => !paper.my_attempt_status).length
    const sorted = [...homeworks].sort((left, right) => {
      const leftAt = Date.parse(left.due_at ?? left.created_at)
      const rightAt = Date.parse(right.due_at ?? right.created_at)
      return (Number.isFinite(rightAt) ? rightAt : 0) - (Number.isFinite(leftAt) ? leftAt : 0)
    })
    const latest = sorted[0] ?? null
    stats.value = {
      pending,
      latestTitle: latest?.title ?? null,
      latestDue: latest?.due_at ?? null,
    }
  } catch (error) {
    stats.value = null
    errorText.value = toUserMessage(error)
  } finally {
    statsLoading.value = false
  }
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const result = await enrollmentsApi.listMine()
    classes.value = result.list
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
  await loadStats()
}

function openCourse(item: MyClassItem): void {
  void router.push(`/student/courses/${item.class_id}`)
}

async function activateCourse(item: MyClassItem): Promise<void> {
  if (switchingId.value !== null || item.is_active) return
  switchingId.value = item.class_id
  errorText.value = ''
  try {
    await auth.switchClass(item.class_id)
    ui.setCurrentClassId(item.class_id)
    toast.success(`已切换到 ${item.course_name || item.class_name || '该课程'}`)
    await load()
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    switchingId.value = null
  }
}

onMounted(load)
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <p class="page-head__crumb">我的 · 课程</p>
      <h1>我的课程</h1>
      <p class="page-head__lede">课程由老师创建，加入后即可看到作业、试卷与成绩。</p>
    </div>
    <div class="page-head__actions">
      <RouterLink class="btn" to="/student/join?mode=scan">
        <ScanLine :size="14" aria-hidden="true" />扫码加入课程
      </RouterLink>
      <RouterLink class="btn btn--primary" to="/student/join">
        <KeyRound :size="14" aria-hidden="true" />输入课程邀请码
      </RouterLink>
    </div>
  </header>

  <div v-if="errorText" class="notice notice--danger notice--with-action">
    <span>{{ errorText }}</span>
    <BaseButton size="sm" @click="load">重试</BaseButton>
  </div>

  <div v-if="loading" class="course-grid" aria-hidden="true">
    <div v-for="index in 2" :key="index" class="skeleton card-skeleton course-skeleton" />
  </div>

  <template v-else>
    <EmptyState
      v-if="classes.length === 0"
      title="还没有加入任何课程"
      description="扫描老师提供的二维码，或输入 6 位课程邀请码，即可开始练习。"
    >
      <div class="row row--wrap" style="margin-top: 10px">
        <RouterLink class="btn btn--sm" to="/student/join?mode=scan">
          <ScanLine :size="13" aria-hidden="true" />扫码加入课程
        </RouterLink>
        <RouterLink class="btn btn--sm" to="/student/join">
          <KeyRound :size="13" aria-hidden="true" />输入课程邀请码
        </RouterLink>
      </div>
    </EmptyState>

    <div v-else class="course-grid">
      <CourseCard
        v-for="item in classes"
        :key="item.enrollment_id"
        :item="item"
        :active="item.is_active"
        :stats="item.is_active ? stats : null"
        :loading="item.is_active && statsLoading"
        :busy="switchingId === item.class_id"
        @open="openCourse(item)"
        @activate="activateCourse(item)"
      />
      <RouterLink class="course-add" to="/student/join">
        <Plus :size="18" aria-hidden="true" />
        <span>加入更多课程</span>
        <em>输入课程邀请码或用相机扫码</em>
      </RouterLink>
    </div>
  </template>
</template>

<style scoped>
.course-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 14px;
}

.course-skeleton {
  height: 176px;
}

.course-add {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  min-height: 176px;
  padding: 18px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  background: var(--surface-alt);
  color: var(--muted);
  text-decoration: none;
  text-align: center;
  transition:
    border-color var(--dur-fast) var(--ease-out),
    background var(--dur-fast) var(--ease-out);
}

.course-add:hover {
  border-color: var(--lime);
  background: var(--lime-wash);
  color: var(--lime-text);
  text-decoration: none;
}

.course-add span {
  font-size: 13px;
  font-weight: 600;
}

.course-add em {
  color: var(--text-3);
  font-size: 11.5px;
  font-style: normal;
}

@media (max-width: 640px) {
  .course-grid {
    grid-template-columns: 1fr;
  }
}
</style>
