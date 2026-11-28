<script setup lang="ts">
// 悬浮助手挂载点：Teleport 到 body，仅登录态渲染；路由切换不卸载（PRD §3.1）。
import { useAuthStore } from '@/stores/auth'
import { useAssistantStore } from '@/stores/assistant'
import AssistantFab from './AssistantFab.vue'
import AssistantPanel from './AssistantPanel.vue'

const auth = useAuthStore()
const store = useAssistantStore()
</script>

<template>
  <Teleport to="body">
    <div v-if="auth.isLoggedIn" class="assistant-root">
      <!-- 面板用 v-show 保留挂载：收起后草稿、消息与滚动位置不丢（AC-03）。 -->
      <AssistantFab v-show="!store.open" />
      <AssistantPanel v-show="store.open" />
    </div>
  </Teleport>
</template>

<style scoped>
/* 固定底栏页面可通过覆盖本变量抬高 FAB（PRD §3.1）。 */
.assistant-root {
  --assistant-fab-lift: 0px;
}
</style>
