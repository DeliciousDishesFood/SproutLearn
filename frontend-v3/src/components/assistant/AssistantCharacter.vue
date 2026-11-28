<script setup lang="ts">
// 品牌角色「小芽」：极简豆形 + 两片叶 + 两点眼睛，无嘴无表情，避免诡异感。
withDefaults(
  defineProps<{
    tone?: 'student' | 'teacher'
  }>(),
  { tone: 'student' },
)
</script>

<template>
  <svg class="sprout-char" viewBox="0 0 64 64" aria-hidden="true" focusable="false">
    <!-- 两片叶：左右各一，简单三段曲线 -->
    <path
      d="M32.6 22.4c-.6-6.4 2.6-10.4 8.6-11.2.4 6.2-2.8 10.2-8.6 11.2Z"
      :fill="tone === 'teacher' ? '#B4F51A' : '#1B2A00'"
    />
    <path
      d="M31.4 22.4c-5.8-1-9-5-8.6-11.2 6 .8 9.2 4.8 8.6 11.2Z"
      :fill="tone === 'teacher' ? '#9AE600' : '#1B2A00'"
      opacity="0.92"
    />
    <!-- 芽身：圆角豆形，无嘴 -->
    <path
      d="M32 20.5c8.4 0 13.5 6 13.5 14.4 0 9.1-6 14.6-13.5 14.6s-13.5-5.5-13.5-14.6C18.5 26.5 23.6 20.5 32 20.5Z"
      :fill="tone === 'teacher' ? '#F2F5F3' : '#FFFFFF'"
    />
    <!-- 眼睛：两个静止圆点 -->
    <circle cx="27" cy="34.6" r="2.3" :fill="tone === 'teacher' ? '#151B17' : '#1B2A00'" />
    <circle cx="37" cy="34.6" r="2.3" :fill="tone === 'teacher' ? '#151B17' : '#1B2A00'" />
    <!-- 一片高光，交代体积 -->
    <ellipse cx="24.6" cy="27.4" rx="3" ry="1.9" fill="#FFFFFF" opacity="0.75" />
    <!-- 教师版：右上小闪光，保留 Sparkles 语义 -->
    <path
      v-if="tone === 'teacher'"
      d="M48.4 14.2l1 2.6 2.6 1-2.6 1-1 2.6-1-2.6-2.6-1 2.6-1 1-2.6Z"
      fill="#B4F51A"
    />
  </svg>
</template>

<style scoped>
.sprout-char {
  display: block;
  width: 100%;
  height: 100%;
}
</style>
