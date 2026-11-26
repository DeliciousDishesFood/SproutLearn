<script setup lang="ts">
// 学生课程切换器：数据源 GET /me/classes；切换后按 auth.me 权威值重载当前页。
// 呈现层用「课程」，底层仍是 class_id。
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronsUpDown, LogOut, Plus, ScanLine } from 'lucide-vue-next'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import { enrollmentsApi } from '@/api/enrollments'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { useToast } from '@/composables/useToast'
import { toUserMessage } from '@/api/client'
import type { MyClassItem } from '@/api/contract'

const props = withDefaults(
  defineProps<{
    /** sidebar：PC 侧栏底部；drawer：移动端抽屉顶部。 */
    variant?: 'sidebar' | 'drawer'
    /** 打开弹窗后通知父级关闭移动抽屉。 */
    closeDrawerOnOpen?: boolean
  }>(),
  { variant: 'sidebar', closeDrawerOnOpen: false },
)

const emit = defineEmits<{
  (event: 'open'): void
  (event: 'close'): void
  (event: 'changed'): void
}>()

const auth = useAuthStore()
const ui = useUiStore()
const router = useRouter()
const toast = useToast()

const classes = ref<MyClassItem[]>([])
const loading = ref(false)
const open = ref(false)
const switchingId = ref<number | null>(null)
/** 点击后立即让滑块先行，不必等服务端激活返回（失败再回弹）。 */
const pendingId = ref<number | null>(null)
const errorText = ref('')

const leaveTarget = ref<MyClassItem | null>(null)
const leaving = ref(false)
const leaveError = ref('')

const current = computed(() => classes.value.find((item) => item.is_active) ?? null)
/** 滑块命中的课程：优先跟随用户刚点的课程，再回落到服务端激活值。 */
const highlightId = computed(() => pendingId.value ?? current.value?.class_id ?? null)
const label = computed(() => current.value?.course_name || current.value?.class_name || '我的课程')
/** 邮箱注册学生尚未分配学号时明确提示，避免出现「学号 —」。 */
const rosterLabel = computed(
  () => current.value?.roster_no || auth.student?.student_no || '待分配',
)

// 滑块指示器：跟随当前课程项，用 transform 过渡而非硬切背景。
const listEl = ref<HTMLElement | null>(null)
const slider = ref({ y: 0, height: 0, visible: false })

function measureSlider(): void {
  const container = listEl.value
  if (!container) {
    slider.value = { y: 0, height: 0, visible: false }
    return
  }
  const picks = Array.from(container.querySelectorAll<HTMLElement>('.switcher__pick'))
  const targetId = pendingId.value ?? current.value?.class_id ?? null
  const index = classes.value.findIndex((item) => item.class_id === targetId)
  const target = index >= 0 ? picks[index] : null
  if (!target) {
    slider.value = { y: 0, height: 0, visible: false }
    return
  }
  slider.value = { y: target.offsetTop, height: target.offsetHeight, visible: true }
}

const sliderStyle = computed(() => ({
  '--sy': `${slider.value.y}px`,
  '--sh': `${slider.value.height}px`,
  opacity: slider.value.visible ? '1' : '0',
}))

function scheduleMeasure(): void {
  void nextTick(measureSlider)
}

async function load(): Promise<void> {
  if (!auth.isStudent) return
  loading.value = true
  try {
    const result = await enrollmentsApi.listMine()
    classes.value = result.list
    pendingId.value = null
    scheduleMeasure()
  } catch (error) {
    errorText.value = toUserMessage(error)
  } finally {
    loading.value = false
  }
}

function toggle(): void {
  open.value = !open.value
  if (open.value) {
    errorText.value = ''
    void load()
  }
}

// 弹层开关同步给宿主（移动抽屉需要临时让出焦点陷阱）。
watch(open, (value) => {
  if (value) emit('open')
  else emit('close')
})

async function select(item: MyClassItem): Promise<void> {
  if (switchingId.value !== null || item.is_active) {
    if (item.is_active) open.value = false
    return
  }
  switchingId.value = item.class_id
  pendingId.value = item.class_id
  errorText.value = ''
  try {
    await auth.switchClass(item.class_id)
    ui.setCurrentClassId(item.class_id)
    toast.success(`已切换到 ${item.course_name || item.class_name || '该课程'}`)
    open.value = false
    emit('changed')
  } catch (error) {
    pendingId.value = null
    scheduleMeasure()
    errorText.value = toUserMessage(error)
  } finally {
    switchingId.value = null
  }
}

function askLeave(item: MyClassItem): void {
  leaveTarget.value = item
  leaveError.value = ''
}

async function confirmLeave(): Promise<void> {
  const target = leaveTarget.value
  if (!target || leaving.value) return
  leaving.value = true
  leaveError.value = ''
  try {
    const activeClassId = await auth.leaveClass(target.enrollment_id)
    toast.success(`已退出 ${target.course_name || target.class_name || '该课程'}`)
    leaveTarget.value = null
    open.value = false
    if (activeClassId === null) {
      router.replace('/student/no-class')
      return
    }
    await load()
    emit('changed')
  } catch (error) {
    leaveError.value = toUserMessage(error)
  } finally {
    leaving.value = false
  }
}

function goJoin(): void {
  open.value = false
  void router.push('/student/join')
}

function goScan(): void {
  open.value = false
  void router.push('/student/join?mode=scan')
}

watch(
  () => auth.student?.class_id,
  () => {
    if (open.value) void load()
  },
)

watch(open, () => scheduleMeasure())
watch(pendingId, () => scheduleMeasure())

onMounted(() => {
  void load()
  window.addEventListener('resize', scheduleMeasure)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', scheduleMeasure)
})
</script>

<template>
  <div class="switcher" :class="`switcher--${props.variant}`">
    <button
      class="switcher__trigger"
      type="button"
      aria-haspopup="dialog"
      :aria-expanded="open"
      :title="`${label} · 学号 ${rosterLabel}`"
      @click="toggle"
    >
      <span class="switcher__text">
        <strong>{{ label }}</strong>
        <em>学号 {{ rosterLabel }}</em>
      </span>
      <ChevronsUpDown :size="15" aria-hidden="true" />
    </button>

    <BaseModal
      :open="open"
      title="切换课程"
      description="当前激活的课程决定你看到的作业、试卷与成绩。"
      @close="open = false"
    >
      <div class="switcher__body">
        <p v-if="errorText" class="notice notice--danger" role="alert">{{ errorText }}</p>
        <p v-if="loading" class="small muted">正在读取课程…</p>
        <p v-else-if="classes.length === 0" class="small muted">还没有加入任何课程。</p>

        <div v-else class="switcher__list-wrap">
          <span class="switcher__slider" aria-hidden="true" :style="sliderStyle" />
          <ul ref="listEl" class="switcher__list">
            <li v-for="item in classes" :key="item.enrollment_id" class="switcher__item">
              <button
                class="switcher__pick"
                type="button"
                :class="{ 'is-highlight': item.class_id === highlightId }"
                :disabled="switchingId !== null"
                :aria-current="item.is_active ? 'true' : undefined"
                @click="select(item)"
              >
                <span class="switcher__name">
                  {{ item.course_name || item.class_name || '未命名课程' }}
                  <span v-if="item.is_active" class="switcher__badge">当前</span>
                </span>
                <span class="switcher__meta">
                  {{ item.class_name || '—' }} · 学号
                  {{ item.roster_no || auth.student?.student_no || '待分配' }}
                  <span v-if="switchingId === item.class_id"> · 切换中…</span>
                </span>
              </button>
              <button
                class="switcher__leave"
                type="button"
                :aria-label="`退出 ${item.course_name || item.class_name || '该课程'}`"
                @click="askLeave(item)"
              >
                <LogOut :size="14" aria-hidden="true" />
              </button>
            </li>
          </ul>
        </div>

        <div class="switcher__actions">
          <BaseButton size="sm" @click="goJoin">
            <Plus :size="14" aria-hidden="true" />输入课程邀请码
          </BaseButton>
          <BaseButton size="sm" variant="ghost" @click="goScan">
            <ScanLine :size="14" aria-hidden="true" />扫码加入课程
          </BaseButton>
        </div>
      </div>
    </BaseModal>

    <ConfirmDialog
      :open="leaveTarget !== null"
      title="退出课程"
      :target="leaveTarget ? `${leaveTarget.course_name || leaveTarget.class_name || '该课程'} · 学号 ${leaveTarget.roster_no || auth.student?.student_no || '待分配'}` : ''"
      message="退课后不再看到该课程的作业与成绩，历史学习数据不会删除。若退的是当前课程，会自动切换到其他课程。"
      :error="leaveError"
      confirm-label="确认退出课程"
      tone="danger"
      :loading="leaving"
      @confirm="confirmLeave"
      @cancel="leaveTarget = null"
    />
  </div>
</template>

<style scoped>
.switcher__trigger {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-alt);
  color: var(--text);
  cursor: pointer;
  text-align: left;
}

.switcher__trigger:hover {
  border-color: var(--line-strong, var(--line));
}

.switcher__trigger:focus-visible {
  outline: none;
  box-shadow: var(--focus-halo);
}

.switcher__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.switcher__text strong {
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.switcher__text em {
  color: var(--muted);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 10.5px;
  font-style: normal;
}

.switcher--drawer .switcher__trigger {
  padding: 10px 12px;
}

.switcher__body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: min(58dvh, 420px);
  overflow-y: auto;
  /* 列表加载前后保持同一高度，切换课程不引起弹层跳动。 */
  min-height: 200px;
}

.switcher__list-wrap {
  position: relative;
}

/* 滑块指示器：跟随当前课程项，只做 transform/height 过渡。 */
.switcher__slider {
  position: absolute;
  top: 0;
  left: 0;
  right: 42px;
  height: var(--sh, 0);
  border: 1px solid var(--lime-line);
  border-radius: 10px;
  background: var(--lime-soft);
  transform: translateY(var(--sy, 0));
  transition:
    transform var(--dur-fast) var(--ease-out),
    height var(--dur-fast) var(--ease-out),
    opacity var(--dur-fast) linear;
  pointer-events: none;
}

.switcher__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.switcher__item {
  display: flex;
  align-items: stretch;
  gap: 6px;
}

.switcher__pick {
  position: relative;
  z-index: 1;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 3px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  color: var(--text);
  text-align: left;
  cursor: pointer;
  transition:
    border-color var(--dur-fast) var(--ease-out),
    background var(--dur-fast) var(--ease-out);
}

.switcher__pick.is-highlight {
  border-color: transparent;
  background: transparent;
}

.switcher__pick:disabled {
  opacity: 0.7;
  cursor: progress;
}

.switcher__name {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
}

.switcher__badge {
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--lime);
  color: #14210f;
  font-size: 10px;
  font-weight: 700;
}

.switcher__meta {
  color: var(--muted);
  font-size: 11.5px;
}

.switcher__leave {
  flex: 0 0 36px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  color: var(--muted);
  cursor: pointer;
}

.switcher__leave:hover {
  border-color: var(--danger-text, #b42318);
  color: var(--danger-text, #b42318);
}

.switcher__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding-top: 4px;
}
</style>
