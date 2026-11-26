<script setup lang="ts">
// 课程作业页：/student/courses/:classId/homework?paper=<id>
// 通知点击后带 paper 定位并高亮；数据全部复用既有接口。
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, RefreshCw } from 'lucide-vue-next'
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
const highlightPaperId = computed(() => {
  const raw = route.query.paper
  const value = Number(Array.isArray(raw) ? raw[0] : raw)
  return Number.isInteger(value) && value > 0 ? value : null
})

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
        <RouterLink to="/student/courses">我的课程</RouterLink> ·
        <RouterLink :to="`/student/courses/${classId}`">{{ current?.class_name ?? '课程' }}</RouterLink> ·
        作业
      </p>
      <h1>课程作业</h1>
      <p v-if="current" class="page-head__lede">
        {{ current.course_name || current.class_name }} · 按待完成 / 已提交 / 已批改分组
      </p>
    </div>
    <div class="page-head__actions">
      <RouterLink class="btn" :to="`/student/courses/${classId}`">
        <ArrowLeft :size="14" aria-hidden="true" />返回课程
      </RouterLink>
    </div>
  </header>

  <div v-if="errorText" class="notice notice--danger notice--with-action">
    <span>{{ errorText }}</span>
    <BaseButton size="sm" @click="load">重试</BaseButton>
  </div>

  <p v-if="loading" class="loading-line">正在读取作业…</p>

  <template v-else>
    <EmptyState
      v-if="!current"
      title="找不到这门课程"
      description="可能已退出该课程，请回到课程列表重新选择。"
      action-label="回到课程列表"
      @action="router.push('/student/courses')"
    />

    <section v-else-if="!isActive" class="card">
      <h2 style="font-size: 15px">该课程未激活</h2>
      <p class="small muted" style="margin-top: 6px">
        作业按当前课程读取。切换到这门课程后即可查看见该课程的作业与作答入口。
      </p>
      <div class="row" style="margin-top: 12px">
        <BaseButton variant="primary" :loading="switching" @click="switchHere">
          <RefreshCw :size="14" aria-hidden="true" />切换到此课程
        </BaseButton>
      </div>
    </section>

    <section v-else class="card">
      <CourseHomeworkList :key="classId" :class-id="classId" :highlight-paper-id="highlightPaperId" />
    </section>
  </template>
</template>
