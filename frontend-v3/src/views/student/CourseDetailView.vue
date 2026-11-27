<script setup lang="ts">
// 学生课程详情：课程信息 + 作业分组。
// 后端按会话 class_id 鉴权 /classes/{id}/papers，非当前课程需先切换（如实提示，不越权请求）。
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, RefreshCw } from 'lucide-vue-next'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import CourseHomeworkList from '@/components/business/CourseHomeworkList.vue'
import { enrollmentsApi } from '@/api/enrollments'
import { toUserMessage } from '@/api/client'
import type { MyClassItem } from '@/api/contract'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { useToast } from '@/composables/useToast'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()
const toast = useToast()

const classId = computed(() => Number(route.params.classId))
const classes = ref<MyClassItem[]>([])
const loading = ref(true)
const errorText = ref('')
const switching = ref(false)

const current = computed(() => classes.value.find((item) => item.class_id === classId.value) ?? null)
const isActive = computed(() => current.value?.is_active === true)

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
}

async function switchHere(): Promise<void> {
  if (switching.value) return
  switching.value = true
  errorText.value = ''
  try {
    await auth.switchClass(classId.value)
    ui.setCurrentClassId(classId.value)
    toast.success('已切换课程')
    await load()
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    switching.value = false
  }
}

onMounted(load)
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <p class="page-head__crumb">
        <RouterLink to="/student/courses">我的课程</RouterLink> · {{ current?.class_name ?? '课程详情' }}
      </p>
      <h1>{{ current?.course_name || current?.class_name || '课程详情' }}</h1>
      <p v-if="current" class="page-head__lede">
        {{ current.teacher_name || '——' }}
        <template v-if="current.roster_no"> · 学号 {{ current.roster_no }}</template>
      </p>
    </div>
    <div class="page-head__actions">
      <RouterLink class="btn" to="/student/courses">
        <ArrowLeft :size="14" aria-hidden="true" />返回课程列表
      </RouterLink>
      <RouterLink v-if="isActive" class="btn" to="/student/papers">全部试卷</RouterLink>
    </div>
  </header>

  <div v-if="errorText" class="notice notice--danger notice--with-action">
    <span>{{ errorText }}</span>
    <BaseButton size="sm" @click="load">重试</BaseButton>
  </div>

  <p v-if="loading" class="loading-line">正在读取课程…</p>

  <template v-else>
    <EmptyState
      v-if="!current"
      title="找不到这门课程"
      description="可能已退出该课程，请回到课程列表重新选择。"
      action-label="回到课程列表"
      @action="router.push('/student/courses')"
    />

    <template v-else>
      <section v-if="!isActive" class="card course-switch">
        <header class="card__head">
          <h2>这门课程还不是当前课程</h2>
          <BaseBadge tone="plain">未激活</BaseBadge>
        </header>
        <p class="small muted" style="margin-top: 6px">
          作业与成绩按当前课程读取。切换到这门课程后即可查看作业、截止时间与作答入口。
        </p>
        <div class="row" style="margin-top: 12px">
          <BaseButton variant="primary" :loading="switching" @click="switchHere">
            <RefreshCw :size="14" aria-hidden="true" />切换到此课程
          </BaseButton>
        </div>
      </section>

      <section v-else class="card">
        <header class="card__head">
          <h2>课程作业</h2>
          <RouterLink class="card__link" :to="`/student/courses/${classId}/homework`">
            查看全部作业
          </RouterLink>
        </header>
        <div style="margin-top: 12px">
          <CourseHomeworkList :class-id="classId" />
        </div>
      </section>
    </template>
  </template>
</template>

<style scoped>
.course-switch {
  border-color: var(--amber-line);
  background: var(--amber-soft);
}
</style>
