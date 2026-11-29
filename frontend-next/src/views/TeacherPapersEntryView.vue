<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { uiStore } from '@/stores/ui'

/**
 * `/teacher/papers` 是一级导航「作业与试卷」的稳定入口：
 * 教师当前班级从 uiStore 解析，解析不到就回班级列表，避免直接依赖 URL 里的 classId。
 */
const router = useRouter()
const message = ref('正在进入作业与试卷…')

onMounted(async () => {
  await uiStore.loadClasses()
  const classId = uiStore.currentClass.value?.id
  if (classId) {
    await router.replace(`/teacher/classes/${classId}/papers`)
    return
  }
  message.value = '还没有可用班级，先去我的班级创建或恢复一个班级。'
  await router.replace('/teacher/classes')
})
</script>

<template>
  <div class="page">
    <div class="papers-entry" role="status" aria-live="polite">
      <span class="papers-entry__dot" aria-hidden="true" />
      <p class="papers-entry__text">{{ message }}</p>
    </div>
  </div>
</template>

<style scoped>
.papers-entry {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 120px;
  padding: 28px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft);
}

.papers-entry__dot {
  width: 8px;
  height: 8px;
  flex: none;
  border-radius: 50%;
  background: var(--color-lime-deep);
  box-shadow: 0 0 0 4px var(--color-lime-wash);
}

.papers-entry__text {
  margin: 0;
  font-size: 13px;
  color: var(--color-ink-2);
}
</style>
