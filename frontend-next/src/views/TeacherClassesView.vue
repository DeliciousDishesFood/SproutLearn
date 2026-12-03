<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import AppInput from '@/components/ui/AppInput.vue'
import { classesApi } from '@/api'
import type { ClassListItem } from '@/api/types'
import { uiStore } from '@/stores/ui'
import { toast } from '@/composables/useToast'
import { formatDate } from '@/lib/format'

const router = useRouter()

const loading = ref(true)
const loadingMore = ref(false)
const errorText = ref('')
const classes = ref<ClassListItem[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 30
const filter = ref<'all' | 'active' | 'archived'>('all')

const createOpen = ref(false)
const creating = ref(false)
const createError = ref('')
const form = ref({ className: '', courseName: '' })

const archiveTarget = ref<ClassListItem | null>(null)
const archiveOpen = ref(false)
const archiving = ref(false)

const hasMore = computed(() => classes.value.length < total.value)

const filtered = computed(() => {
  if (filter.value === 'active') return classes.value.filter((item) => item.status === 1)
  if (filter.value === 'archived') return classes.value.filter((item) => item.status !== 1)
  return classes.value
})

const activeCount = computed(() => classes.value.filter((item) => item.status === 1).length)

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40907) return '班级数量已达上限，请先归档旧班'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(reset = true): Promise<void> {
  if (reset) {
    loading.value = true
    page.value = 1
  } else {
    loadingMore.value = true
  }
  errorText.value = ''
  try {
    const result = await classesApi.list({ page: page.value, page_size: pageSize })
    const rows = result.list ?? []
    if (reset) classes.value = rows
    else {
      const seen = new Set(classes.value.map((item) => item.id))
      classes.value = [...classes.value, ...rows.filter((item) => !seen.has(item.id))]
    }
    total.value = result.total ?? rows.length
    if (reset && page.value === 1) uiStore.setClasses(rows)
  } catch (cause) {
    if (reset) classes.value = []
    errorText.value = messageOf(cause, '班级加载失败')
  } finally {
    loading.value = false
    loadingMore.value = false
  }
}

async function loadMore(): Promise<void> {
  if (loadingMore.value || !hasMore.value) return
  page.value += 1
  await load(false)
}

function openCreate(): void {
  form.value = { className: '', courseName: '' }
  createError.value = ''
  createOpen.value = true
}

async function createClass(): Promise<void> {
  if (creating.value) return
  const className = form.value.className.trim()
  const courseName = form.value.courseName.trim()
  if (!className) {
    createError.value = '请填写班级名称'
    return
  }
  if (!courseName) {
    createError.value = '请填写课程名称'
    return
  }
  creating.value = true
  createError.value = ''
  try {
    const created = await classesApi.create({ class_name: className, course_name: courseName })
    createOpen.value = false
    toast.success(`已创建《${created.class_name}》`)
    if (created.id) await router.push(`/teacher/classes/${created.id}`)
    else await load()
  } catch (cause) {
    createError.value = messageOf(cause, '创建失败，请稍后重试')
  } finally {
    creating.value = false
  }
}

function askArchive(item: ClassListItem): void {
  archiveTarget.value = item
  archiveOpen.value = true
}

async function toggleArchive(): Promise<void> {
  const target = archiveTarget.value
  if (!target || archiving.value) return
  archiving.value = true
  try {
    if (target.status === 1) await classesApi.archive(target.id)
    else await classesApi.restore(target.id)
    toast.success(target.status === 1 ? '班级已归档' : '班级已恢复')
    archiveOpen.value = false
    archiveTarget.value = null
    await load()
    void uiStore.loadClasses(true)
  } catch (cause) {
    toast.error(messageOf(cause, '操作失败，请稍后重试'))
  } finally {
    archiving.value = false
  }
}

function statusLabel(item: ClassListItem): string {
  return item.status === 1 ? '进行中' : '已归档'
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page classes">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">CLASSES · 我的班级</p>
        <h1 class="page-title">
          <template v-if="loading">正在整理班级…</template>
          <template v-else-if="errorText">班级暂时没有加载出来。</template>
          <template v-else-if="classes.length">
            {{ classes.length }} 个班级，{{ activeCount }} 个在进行。
          </template>
          <template v-else>先创建第一个班级。</template>
        </h1>
        <p class="page-sub">
          班级是作业、题库与成绩的边界。归档后数据保留，但学生无法继续作答。
        </p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn--ink btn--sm" @click="openCreate">
          <Icon name="plus" :size="14" />
          创建班级
        </button>
      </div>
    </header>

    <div v-if="!loading && classes.length" class="classes-toolbar reveal" style="--i: 1">
      <div class="seg" role="tablist" aria-label="筛选班级">
        <button
          v-for="item in [
            { key: 'all', label: '全部', count: classes.length },
            { key: 'active', label: '进行中', count: activeCount },
            { key: 'archived', label: '已归档', count: classes.length - activeCount },
          ]"
          :key="item.key"
          type="button"
          class="seg__btn"
          :class="{ 'is-on': filter === item.key }"
          role="tab"
          :aria-selected="filter === item.key"
          @click="filter = item.key as 'all' | 'active' | 'archived'"
        >
          {{ item.label }}
          <span class="seg__count mono">{{ item.count }}</span>
        </button>
      </div>
      <p class="classes-toolbar__count mono">{{ classes.length }} / {{ total }}</p>
    </div>

    <div v-if="loading" class="classes-grid" aria-label="班级加载中">
      <div v-for="index in 4" :key="index" class="class-sk">
        <span class="sk-line" style="width: 30%" />
        <span class="sk-line" style="width: 62%; height: 20px" />
        <span class="sk-line" style="width: 44%" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">班级没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load()">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="!classes.length" class="state-card">
      <span class="state-card__icon"><Icon name="book" :size="19" /></span>
      <p class="state-card__title">还没有班级</p>
      <p class="state-card__sub">创建班级后，学生用邀请码入班，你就能发布作业和查看成绩。</p>
      <button type="button" class="btn btn--ink btn--sm" @click="openCreate">
        创建第一个班级
        <Icon name="arrowRight" :size="13" />
      </button>
    </div>

    <template v-else>
      <div v-if="filtered.length" class="classes-grid reveal" style="--i: 2">
        <article
          v-for="item in filtered"
          :key="item.id"
          class="class-card"
          :class="{ 'is-archived': item.status !== 1 }"
        >
          <div class="class-card__top">
            <span class="class-card__code mono">{{ item.class_code }}</span>
            <span class="tone" :class="item.status === 1 ? 'tone--lime' : 'tone--plain'">
              {{ statusLabel(item) }}
            </span>
          </div>

          <RouterLink :to="`/teacher/classes/${item.id}`" class="class-card__body">
            <h2 class="class-card__name">{{ item.class_name }}</h2>
            <p class="class-card__course">{{ item.course_name }}</p>

            <div class="class-card__stats">
              <span>
                <b class="mono">{{ item.student_count }}</b>
                学生
              </span>
              <span>
                <b class="mono">{{ item.doc_count }}</b>
                资料
              </span>
              <span>
                <b>{{ formatDate(item.created_at) }}</b>
                创建
              </span>
            </div>
          </RouterLink>

          <div class="class-card__foot">
            <span class="class-card__links">
              <RouterLink :to="`/teacher/classes/${item.id}`" class="text-link">
                进入班级
                <Icon name="arrowRight" :size="12" />
              </RouterLink>
              <RouterLink
                v-if="item.status === 1"
                :to="`/teacher/classes/${item.id}/papers`"
                class="text-link is-muted"
              >
                试卷
              </RouterLink>
            </span>
            <button
              type="button"
              class="class-card__archive"
              @click="askArchive(item)"
            >
              {{ item.status === 1 ? '归档' : '恢复' }}
            </button>
          </div>
        </article>
      </div>

      <div v-else class="state-card">
        <span class="state-card__icon"><Icon name="book" :size="19" /></span>
        <p class="state-card__title">这个筛选下没有班级</p>
        <p class="state-card__sub">切回“全部”看看其他班级。</p>
      </div>

      <div v-if="hasMore" class="classes-more">
        <button type="button" class="btn btn--ghost btn--sm" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '加载中…' : '加载更多' }}
        </button>
      </div>
    </template>

    <!-- 创建班级 -->
    <AppModal
      v-model="createOpen"
      title="创建班级"
      description="班级名称对学生可见；课程名称会作为学习空间的标题。"
      size="sm"
    >
      <div class="create-form">
        <AppInput
          v-model="form.className"
          label="班级名称"
          placeholder="例如：计网 2026 春季班"
          :maxlength="40"
          required
        />
        <AppInput
          v-model="form.courseName"
          label="课程名称"
          placeholder="例如：计算机网络"
          :maxlength="40"
          required
        />
        <p v-if="createError" class="create-form__error" role="alert">{{ createError }}</p>
      </div>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="createOpen = false">取消</button>
        <button
          type="button"
          class="btn btn--ink btn--sm"
          :disabled="creating"
          :aria-busy="creating || undefined"
          @click="createClass"
        >
          {{ creating ? '创建中…' : '创建班级' }}
        </button>
      </template>
    </AppModal>

    <!-- 归档确认 -->
    <AppModal
      v-model="archiveOpen"
      :title="archiveTarget?.status === 1 ? '归档这个班级？' : '恢复这个班级？'"
      :description="
        archiveTarget?.status === 1
          ? `《${archiveTarget?.class_name || ''}》归档后学生无法继续作答，数据会保留。`
          : `《${archiveTarget?.class_name || ''}》恢复后学生可以继续学习和作答。`
      "
      size="sm"
    >
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" @click="archiveTarget = null">取消</button>
        <button
          type="button"
          class="btn btn--ink btn--sm"
          :disabled="archiving"
          @click="toggleArchive"
        >
          {{ archiving ? '处理中…' : archiveTarget?.status === 1 ? '确认归档' : '确认恢复' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.classes {
  padding-bottom: 96px;
}

.classes-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.seg {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
}

.seg__btn {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 30px;
  padding: 0 13px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition: background var(--dur), color var(--dur);
}

.seg__btn:hover {
  color: var(--color-ink);
}

.seg__btn.is-on {
  background: var(--color-paper-2);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(13, 23, 18, 0.08);
}

.seg__count {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.classes-toolbar__count {
  font-size: 11px;
  color: var(--color-ink-3);
}

/* ---------- 卡片 ---------- */
.classes-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.class-card {
  display: flex;
  flex-direction: column;
  border-radius: 24px;
  padding: 20px 22px 16px;
  background: rgba(255, 255, 255, 0.64);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
  transition:
    transform var(--dur) var(--ease-out),
    box-shadow var(--dur);
}

.class-card:hover {
  transform: translateY(-2px);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line),
    var(--shadow-card);
}

.class-card.is-archived {
  background: rgba(255, 255, 255, 0.4);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.class-card.is-archived:hover {
  transform: none;
}

.class-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.class-card__code {
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
}

.class-card__body {
  display: block;
  margin-top: 14px;
}

.class-card__name {
  margin: 0;
  font-size: 21px;
  font-weight: 650;
  line-height: 1.25;
  letter-spacing: -0.035em;
  color: var(--color-ink);
}

.class-card.is-archived .class-card__name {
  color: var(--color-ink-2);
}

.class-card__course {
  margin: 5px 0 0;
  font-size: 12px;
  color: var(--color-ink-2);
}

.class-card__stats {
  display: flex;
  gap: 28px;
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid var(--color-line-soft);
}

.class-card__stats span {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.class-card__stats b {
  font-size: 14px;
  font-weight: 650;
  color: var(--color-ink);
}

.class-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 16px;
  padding-top: 12px;
}

.class-card__links {
  display: inline-flex;
  align-items: center;
  gap: 16px;
}

.text-link.is-muted {
  font-weight: 500;
  color: var(--color-ink-3);
}

.class-card__archive {
  border: 0;
  background: transparent;
  font-size: 11px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition: color var(--dur);
}

.class-card__archive:hover {
  color: var(--color-danger);
}

.classes-more {
  display: flex;
  justify-content: center;
  margin-top: 20px;
}

.class-sk {
  display: flex;
  flex-direction: column;
  gap: 16px;
  border-radius: 24px;
  padding: 24px 22px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

/* ---------- 表单 ---------- */
.create-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.create-form__error {
  margin: 0;
  padding: 9px 12px;
  border-radius: 10px;
  background: #fdf1ef;
  font-size: 11.5px;
  color: var(--color-danger);
}

@media (max-width: 900px) {
  .classes-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .class-card {
    padding: 18px 18px 14px;
  }

  .class-card__stats {
    gap: 22px;
  }
}
</style>
