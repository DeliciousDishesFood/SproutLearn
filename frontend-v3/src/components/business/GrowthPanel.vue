<script setup lang="ts">
// 成长面板（共用视觉）：学生看个人 XP／等级／连续天数，教师看班级整体成长。
// 数据源不同、组件同一套视觉；不新增接口。
import { computed, onMounted, ref, watch } from 'vue'
import { Flame, Sprout, Users } from 'lucide-vue-next'
import BaseButton from '@/components/ui/BaseButton.vue'
import { workbenchApi } from '@/api/workbench'
import { toUserMessage } from '@/api/client'
import type { StudentWorkbench, TeacherWorkbench } from '@/api/contract'
import { formatPercent, formatScore } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    variant?: 'student' | 'class'
    /** variant=class 时必填。 */
    classId?: number | null
  }>(),
  { variant: 'student', classId: null },
)

const loading = ref(true)
const errorText = ref('')
const studentData = ref<StudentWorkbench | null>(null)
const classData = ref<TeacherWorkbench | null>(null)

const isClass = computed(() => props.variant === 'class')
const title = computed(() => (isClass.value ? '班级成长' : '我的成长'))

const level = computed(() => studentData.value?.level ?? null)
const progress = computed(() => Math.min(100, Math.max(0, Math.round(level.value?.progress_pct ?? 0))))

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    if (isClass.value) {
      if (!props.classId) {
        loading.value = false
        return
      }
      classData.value = await workbenchApi.teacher(props.classId)
    } else {
      studentData.value = await workbenchApi.student()
    }
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.variant, props.classId],
  () => void load(),
)

onMounted(load)
</script>

<template>
  <section class="growth-panel" :class="{ 'growth-panel--class': isClass }">
    <div v-if="errorText" class="notice notice--danger notice--with-action growth-panel__error">
      <span>{{ errorText }}</span>
      <BaseButton size="sm" @click="load">重试</BaseButton>
    </div>

    <div v-else-if="loading" class="growth-panel__skeleton" aria-hidden="true">
      <div class="skeleton growth-panel__bar" />
      <div class="skeleton growth-panel__line" />
    </div>

    <template v-else-if="!isClass && studentData">
      <header class="growth-panel__head">
        <div>
          <p class="growth-panel__eyebrow">{{ title }} · 当前等级</p>
          <p class="growth-panel__level">
            <span class="growth-panel__badge" aria-hidden="true"><Sprout :size="16" /></span>
            Lv.{{ level?.level ?? 1 }} · {{ level?.title ?? '青芽' }}
          </p>
        </div>
        <span class="growth-panel__xp">{{ studentData.xp_total }} XP</span>
      </header>

      <div class="growth-panel__progress">
        <span class="progress__bar"><i :style="{ transform: `scaleX(${progress / 100})` }" /></span>
        <span class="growth-panel__pct">{{ progress }}%</span>
      </div>

      <div class="growth-panel__meta">
        <span class="growth-panel__chip">
          <Flame :size="13" aria-hidden="true" />连续学习 {{ studentData.streak_days }} 天
        </span>
        <span>今日 XP {{ studentData.today?.total_xp ?? 0 }} / {{ studentData.today?.cap ?? 0 }}</span>
        <span v-if="level?.next_min_xp">距下一级还需 {{ level?.xp_to_next ?? 0 }} XP</span>
        <span v-else>已达最高等级</span>
      </div>
    </template>

    <template v-else-if="isClass && classData">
      <header class="growth-panel__head">
        <div>
          <p class="growth-panel__eyebrow">{{ title }} · 近况</p>
          <p class="growth-panel__level">
            <span class="growth-panel__badge" aria-hidden="true"><Users :size="16" /></span>
            活跃学生 {{ classData.active_students }} 人
          </p>
        </div>
        <span class="growth-panel__xp">平均分 {{ formatScore(classData.average_score) }}</span>
      </header>

      <div class="growth-panel__metrics">
        <div class="growth-panel__metric">
          <em>今日提交</em>
          <b>{{ classData.today_submissions }}</b>
        </div>
        <div class="growth-panel__metric">
          <em>待复核</em>
          <b>{{ classData.pending_review }}</b>
        </div>
        <div class="growth-panel__metric">
          <em>平均得分率</em>
          <b>{{ formatPercent(classData.average_score_rate) }}</b>
        </div>
      </div>

      <div v-if="classData.top_students.length > 0" class="growth-panel__meta">
        <span v-for="(student, index) in classData.top_students.slice(0, 3)" :key="student.student_id">
          TOP{{ index + 1 }} {{ student.name }} · {{ student.xp_total }} XP
        </span>
      </div>
    </template>
  </section>
</template>

<style scoped>
.growth-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px 22px;
  border: 1px solid var(--graphite-line);
  border-radius: var(--radius);
  background: var(--graphite);
  color: var(--graphite-ink);
  box-shadow: 0 8px 22px rgba(14, 18, 16, 0.16);
}

.growth-panel__error {
  margin: 0;
}

.growth-panel__skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.growth-panel__bar {
  height: 26px;
  width: 46%;
  background: rgba(255, 255, 255, 0.12);
}

.growth-panel__line {
  height: 8px;
  background: rgba(255, 255, 255, 0.1);
}

.growth-panel__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.growth-panel__eyebrow {
  color: var(--graphite-ink-3);
  font-size: 11.5px;
  letter-spacing: 0.08em;
}

.growth-panel__level {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 5px;
  font-size: 18px;
  font-weight: 600;
}

.growth-panel__badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: rgba(154, 230, 0, 0.14);
  color: var(--lime);
}

.growth-panel__xp {
  color: var(--graphite-ink-2);
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.growth-panel__progress {
  display: flex;
  align-items: center;
  gap: 10px;
}

.growth-panel__progress .progress__bar {
  flex: 1;
  background: rgba(255, 255, 255, 0.12);
}

.growth-panel__progress .progress__bar i {
  background: var(--lime);
}

.growth-panel__pct {
  color: var(--lime);
  font-size: 12px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.growth-panel__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  color: var(--graphite-ink-3);
  font-size: 11.5px;
}

.growth-panel__chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--lime);
}

.growth-panel__metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.growth-panel__metric {
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 10px 12px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 10px;
  background: var(--graphite-2);
}

.growth-panel__metric em {
  color: var(--graphite-ink-3);
  font-size: 11px;
  font-style: normal;
}

.growth-panel__metric b {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 640px) {
  .growth-panel {
    padding: 16px;
  }

  .growth-panel__metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
