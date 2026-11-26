<script setup lang="ts">
// 课程卡片（学生端）：课程名、未交作业数、最近一次作业与截止。
// 未激活课程无法读取作业（后端 /classes/{id}/papers 仅对当前课程开放），如实提示并引导切换。
import { ChevronRight, Loader2 } from 'lucide-vue-next'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import type { MyClassItem } from '@/api/contract'
import { formatDateTime } from '@/utils/format'

defineProps<{
  item: MyClassItem
  active: boolean
  /** 仅当前课程可读作业统计；未激活课程传 null。 */
  stats: { pending: number; latestTitle: string | null; latestDue: string | null } | null
  loading?: boolean
  busy?: boolean
}>()

defineEmits<{
  (event: 'open'): void
  (event: 'activate'): void
}>()
</script>

<template>
  <article class="course-card" :class="{ 'is-active': active }">
    <button class="course-card__main" type="button" @click="$emit('open')">
      <span class="course-card__head">
        <strong>{{ item.course_name || item.class_name || '未命名课程' }}</strong>
        <BaseBadge v-if="active" tone="lime">当前课程</BaseBadge>
      </span>
      <span class="course-card__sub">
        {{ item.class_name || '—' }}
        <template v-if="item.roster_no"> · 学号 {{ item.roster_no }}</template>
      </span>

      <span class="course-card__stats">
        <template v-if="loading">
          <span class="course-card__line skeleton" aria-hidden="true" />
        </template>
        <template v-else-if="active && stats">
          <span class="course-card__stat">
            <em>未交作业</em>
            <b :class="{ 'is-warn': stats.pending > 0 }">{{ stats.pending }}</b>
          </span>
          <span class="course-card__latest">
            <em>最近作业</em>
            <b>{{ stats.latestTitle ?? '暂无作业' }}</b>
            <small v-if="stats.latestDue">截止 {{ formatDateTime(stats.latestDue) }}</small>
          </span>
        </template>
        <span v-else class="course-card__hint">切换到该课程后可查看作业与截止时间</span>
      </span>
    </button>

    <footer class="course-card__foot">
      <button
        v-if="!active"
        class="btn btn--sm"
        type="button"
        :disabled="busy"
        @click="$emit('activate')"
      >
        <Loader2 v-if="busy" :size="13" class="spin" aria-hidden="true" />
        切换到此课程
      </button>
      <button class="course-card__enter" type="button" @click="$emit('open')">
        查看课程 <ChevronRight :size="14" aria-hidden="true" />
      </button>
    </footer>
  </article>
</template>

<style scoped>
.course-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 16px 18px 12px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--surface);
  box-shadow: var(--card-shadow);
  transition:
    border-color var(--dur-fast) var(--ease-out),
    box-shadow var(--dur-fast) var(--ease-out);
  /* 与骨架卡等高：数据到达时不跳动。 */
  min-height: 168px;
}

.course-card:hover {
  border-color: var(--line-strong);
  box-shadow: 0 2px 10px rgba(16, 24, 40, 0.06);
}

.course-card.is-active {
  border-color: var(--lime-line);
}

.course-card__main {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.course-card__main:focus-visible {
  outline: var(--focus-ring);
  outline-offset: 3px;
  border-radius: 8px;
}

.course-card__head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.course-card__head strong {
  font-size: 15px;
  font-weight: 600;
  line-height: 1.35;
}

.course-card__sub {
  color: var(--text-3);
  font-size: 12px;
}

.course-card__stats {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 20px;
  margin-top: 4px;
  min-height: 44px;
}

.course-card__stat,
.course-card__latest {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.course-card__stat em,
.course-card__latest em {
  color: var(--text-3);
  font-size: 11px;
  font-style: normal;
}

.course-card__stat b {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.course-card__stat b.is-warn {
  color: var(--amber);
}

.course-card__latest b {
  max-width: 260px;
  overflow: hidden;
  font-size: 12.5px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.course-card__latest small {
  color: var(--text-3);
  font-size: 11.5px;
}

.course-card__hint {
  color: var(--muted);
  font-size: 12px;
  line-height: 1.6;
}

.course-card__line {
  width: 180px;
  height: 16px;
}

.course-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--line-soft);
}

.course-card__enter {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  margin-left: auto;
  padding: 4px 2px;
  border: 0;
  background: transparent;
  color: var(--lime-text);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.course-card__enter:focus-visible {
  outline: var(--focus-ring);
  outline-offset: 2px;
  border-radius: 6px;
}

.spin {
  animation: spin 900ms linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 640px) {
  .course-card {
    min-height: 176px;
  }

  .course-card__latest b {
    max-width: none;
    white-space: normal;
  }
}
</style>
