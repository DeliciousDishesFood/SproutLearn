<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { knowledgeApi } from '@/api'
import type { KnowledgeDoc, KnowledgeUploadResult } from '@/api/types'
import { teacherErrorMessage, useTeacherClass } from '@/composables/useTeacherClass'
import { toast } from '@/composables/useToast'
import { formatDateTime } from '@/lib/format'
import {
  KNOWLEDGE_ACCEPT,
  KNOWLEDGE_MAX_FILES,
  KNOWLEDGE_MAX_TOTAL_MB,
  fileExtOf,
  formatBytes,
  isAllowedKnowledgeFile,
  knowledgeStatusLabel,
  knowledgeStatusTone,
} from '@/lib/knowledge'

const route = useRoute()
const router = useRouter()
const classId = computed(() => Number(route.params.classId))
const { detail, loadingClass, classError, className, classPath, loadClass } =
  useTeacherClass(classId)

const loading = ref(true)
const errorText = ref('')
const docs = ref<KnowledgeDoc[]>([])
const total = ref(0)
const page = ref(1)
const pageSize = 20
const statusFilter = ref(0)

const fileInput = ref<HTMLInputElement | null>(null)
const picked = ref<File[]>([])
const courseName = ref('')
const dragging = ref(false)
const uploading = ref(false)
const uploadError = ref('')
const uploadResult = ref<KnowledgeUploadResult | null>(null)
const skippedFiles = ref<Array<{ file_name: string; reason: string }>>([])

const deleteOpen = ref(false)
const deleteTarget = ref<KnowledgeDoc | null>(null)
const deleteAcknowledged = ref(false)
const deleting = ref(false)

const statusTabs = [
  { value: 0, label: '全部' },
  { value: 2, label: '可用' },
  { value: 1, label: '解析中' },
  { value: 3, label: '失败' },
]

const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const pickedBytes = computed(() => picked.value.reduce((sum, file) => sum + file.size, 0))
const canUpload = computed(
  () => picked.value.length > 0 && !uploading.value && pickedBytes.value <= KNOWLEDGE_MAX_TOTAL_MB * 1024 * 1024,
)
const uploadSummary = computed(() => {
  const result = uploadResult.value
  if (!result) return ''
  return `成功 ${result.success_list.length} 个，失败 ${result.fail_list.length} 个`
})

async function load(resetPage = false): Promise<void> {
  if (resetPage) page.value = 1
  loading.value = true
  errorText.value = ''
  try {
    const result = await knowledgeApi.list(classId.value, {
      status: statusFilter.value || undefined,
      page: page.value,
      page_size: pageSize,
    })
    docs.value = result.list ?? []
    total.value = result.total ?? docs.value.length
  } catch (cause) {
    docs.value = []
    total.value = 0
    errorText.value = teacherErrorMessage(cause, '知识库加载失败')
  } finally {
    loading.value = false
  }
}

async function boot(): Promise<void> {
  booting.value = true
  const ok = await loadClass()
  if (!ok) {
    booting.value = false
    return
  }
  courseName.value = detail.value?.course_name ?? ''
  await load(true)
  booting.value = false
}

const booting = ref(true)

function setStatus(value: number): void {
  if (statusFilter.value === value) return
  statusFilter.value = value
  void load(true)
}

function addFiles(files: FileList | File[]): void {
  uploadError.value = ''
  uploadResult.value = null
  skippedFiles.value = []
  const incoming = Array.from(files)
  const skips: Array<{ file_name: string; reason: string }> = []
  const merged = [...picked.value]
  for (const file of incoming) {
    if (!isAllowedKnowledgeFile(file.name)) {
      skips.push({ file_name: file.name, reason: '格式不支持' })
      continue
    }
    if (merged.some((item) => item.name === file.name && item.size === file.size)) {
      skips.push({ file_name: file.name, reason: '已在待上传列表' })
      continue
    }
    merged.push(file)
  }
  if (merged.length > KNOWLEDGE_MAX_FILES) {
    for (const file of merged.slice(KNOWLEDGE_MAX_FILES)) {
      skips.push({ file_name: file.name, reason: `超出单批 ${KNOWLEDGE_MAX_FILES} 个上限` })
    }
    merged.length = KNOWLEDGE_MAX_FILES
  }
  skippedFiles.value = skips
  picked.value = merged
}

function onFilePick(event: Event): void {
  const input = event.target as HTMLInputElement
  if (input.files?.length) addFiles(input.files)
  input.value = ''
}

function onDrop(event: DragEvent): void {
  dragging.value = false
  if (event.dataTransfer?.files?.length) addFiles(event.dataTransfer.files)
}

function removeFile(index: number): void {
  picked.value = picked.value.filter((_, i) => i !== index)
}

function openPicker(): void {
  fileInput.value?.click()
}

async function upload(): Promise<void> {
  if (!canUpload.value) return
  uploading.value = true
  uploadError.value = ''
  uploadResult.value = null
  try {
    const result = await knowledgeApi.upload(
      classId.value,
      picked.value,
      courseName.value.trim() || undefined,
    )
    uploadResult.value = result
    if (result.success_list.length) {
      toast.success(`已上传 ${result.success_list.length} 个文档`)
      picked.value = []
      await load(true)
    }
    if (result.fail_list.length) {
      toast.error(`${result.fail_list.length} 个文件没有解析成功`)
    }
  } catch (cause) {
    uploadError.value = teacherErrorMessage(cause, '上传失败，请稍后重试')
  } finally {
    uploading.value = false
  }
}

function openDetail(doc: KnowledgeDoc): void {
  void router.push(`/teacher/classes/${classId.value}/knowledge/${doc.id}`)
}

function askDelete(doc: KnowledgeDoc): void {
  deleteTarget.value = doc
  deleteAcknowledged.value = false
  deleteOpen.value = true
}

function closeDelete(): void {
  deleteOpen.value = false
  deleteAcknowledged.value = false
}

async function confirmDelete(): Promise<void> {
  const target = deleteTarget.value
  if (!target || deleting.value || !deleteAcknowledged.value) return
  deleting.value = true
  try {
    await knowledgeApi.remove(target.id)
    docs.value = docs.value.filter((doc) => doc.id !== target.id)
    total.value = Math.max(0, total.value - 1)
    closeDelete()
    deleteTarget.value = null
    toast.success('文档已删除')
    if (!docs.value.length && page.value > 1) await load(true)
  } catch (cause) {
    toast.error(teacherErrorMessage(cause, '删除失败，请稍后重试'))
  } finally {
    deleting.value = false
  }
}

function gotoPage(next: number): void {
  const target = Math.min(Math.max(1, next), pageCount.value)
  if (target === page.value) return
  page.value = target
  void load()
}

function fileBadge(doc: KnowledgeDoc): string {
  return (doc.file_ext || fileExtOf(doc.file_name) || 'doc').toUpperCase()
}

watch(classId, () => void boot())

onMounted(() => {
  void boot()
})
</script>

<template>
  <div class="page knowledge">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">KNOWLEDGE BASE · 知识库</p>
        <h1 class="page-title">老师上传的资料，是小芽回答问题的依据。</h1>
        <p class="page-sub">
          <template v-if="detail">
            {{ className }} · {{ total }} 份文档 · 解析完成后才会进入 AI 检索
          </template>
          <template v-else>课件、讲义、题库解析都可以上传；切片会进入向量检索。</template>
        </p>
      </div>
      <div class="page-actions">
        <RouterLink :to="classPath" class="btn btn--ghost btn--sm">
          <Icon name="arrowLeft" :size="13" />
          返回班级
        </RouterLink>
      </div>
    </header>

    <section class="upload panel-glass reveal" aria-label="上传知识库文档">
      <div
        class="upload__drop"
        :class="{ 'is-dragging': dragging, 'is-disabled': uploading }"
        role="button"
        tabindex="0"
        @click="openPicker"
        @keydown.enter.prevent="openPicker"
        @keydown.space.prevent="openPicker"
        @dragover.prevent="dragging = true"
        @dragleave.prevent="dragging = false"
        @drop.prevent="onDrop"
      >
        <input
          ref="fileInput"
          type="file"
          class="upload__input"
          :accept="KNOWLEDGE_ACCEPT"
          multiple
          @change="onFilePick"
        />
        <span class="upload__icon"><Icon name="upload" :size="20" /></span>
        <span class="upload__title">拖文件到这里，或点击选择</span>
        <span class="upload__hint">
          PDF / Word / PPT / Markdown / TXT，单个批次最多 {{ KNOWLEDGE_MAX_FILES }} 个、共
          {{ KNOWLEDGE_MAX_TOTAL_MB }}MB
        </span>
      </div>

      <div class="upload__side">
        <AppInput v-model="courseName" label="课程名称（选填）" :maxlength="120" hint="留空则使用班级课程名" />
        <div class="upload__actions">
          <button type="button" class="btn btn--primary btn--sm" :disabled="!canUpload" @click="upload">
            <Icon name="upload" :size="13" />
            {{ uploading ? '解析中，请稍候…' : `上传${picked.length ? ` ${picked.length} 个文件` : ''}` }}
          </button>
          <span v-if="picked.length" class="upload__size mono">{{ formatBytes(pickedBytes) }}</span>
        </div>
        <p class="upload__note">上传后同步解析，文件较大时可能要几十秒，别重复点。</p>
      </div>

      <ul v-if="picked.length" class="upload__files">
        <li v-for="(file, index) in picked" :key="`${file.name}-${file.size}`" class="upload__file">
          <span class="upload__file-ext">{{ fileExtOf(file.name).toUpperCase() || 'FILE' }}</span>
          <span class="upload__file-name">{{ file.name }}</span>
          <span class="upload__file-size mono">{{ formatBytes(file.size) }}</span>
          <button
            type="button"
            class="upload__file-remove"
            :aria-label="`移除 ${file.name}`"
            :disabled="uploading"
            @click="removeFile(index)"
          >
            <Icon name="close" :size="12" />
          </button>
        </li>
      </ul>

      <div v-if="skippedFiles.length" class="upload__skipped" role="status">
        <p class="upload__skipped-head">已跳过 {{ skippedFiles.length }} 个文件</p>
        <ul>
          <li v-for="item in skippedFiles" :key="`${item.file_name}-${item.reason}`">
            <b>{{ item.file_name }}</b>
            <span>{{ item.reason }}</span>
          </li>
        </ul>
      </div>

      <div v-if="uploadError" class="inline-state inline-state--error" role="alert">
        {{ uploadError }}
      </div>

      <div v-if="uploadResult" class="upload__result">
        <div class="upload__result-head">
          <span class="upload__result-title">本次上传：{{ uploadSummary }}</span>
          <button type="button" class="upload__result-close" aria-label="收起结果" @click="uploadResult = null">
            <Icon name="close" :size="12" />
          </button>
        </div>
        <ul v-if="uploadResult.success_list.length" class="upload__successes">
          <li v-for="item in uploadResult.success_list" :key="item.doc_id">
            <b>{{ item.file_name }}</b>
            <span v-if="item.status === 2">
              {{ item.chunk_count }} 个切片
              <template v-if="item.page_count"> · {{ item.page_count }} 页</template>
              <template v-if="!item.chunk_count">（没有切出内容，可能正文为空）</template>
            </span>
            <span v-else>已入库，仍在解析</span>
          </li>
        </ul>
        <ul v-if="uploadResult.fail_list.length" class="upload__failures">
          <li v-for="fail in uploadResult.fail_list" :key="fail.file_name">
            <b>{{ fail.file_name }}</b>
            <span>[{{ fail.error_code }}] {{ fail.error_message }}</span>
          </li>
        </ul>
      </div>
    </section>

    <div class="knowledge__toolbar">
      <div class="seg" role="tablist" aria-label="按解析状态筛选">
        <button
          v-for="tab in statusTabs"
          :key="tab.value"
          type="button"
          class="seg__btn"
          :class="{ 'is-on': statusFilter === tab.value }"
          role="tab"
          :aria-selected="statusFilter === tab.value"
          @click="setStatus(tab.value)"
        >
          {{ tab.label }}
        </button>
      </div>
      <p class="knowledge__count mono">{{ docs.length }} / {{ total }}</p>
    </div>

    <div v-if="booting || loadingClass" class="knowledge__skeleton" aria-label="文档加载中">
      <span v-for="index in 4" :key="index" class="doc-sk">
        <span class="sk-line" style="width: 30%" />
        <span class="sk-line" style="width: 60%; height: 9px" />
      </span>
    </div>

    <div v-else-if="classError" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">班级信息没有加载出来</p>
      <p class="state-card__sub">{{ classError }}</p>
      <RouterLink :to="classPath" class="btn btn--ink btn--sm">返回班级</RouterLink>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">知识库没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load()">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <div v-else-if="loading && !docs.length" class="knowledge__skeleton" aria-label="文档加载中">
      <span v-for="index in 4" :key="index" class="doc-sk">
        <span class="sk-line" style="width: 30%" />
        <span class="sk-line" style="width: 60%; height: 9px" />
      </span>
    </div>

    <div v-else-if="!docs.length" class="state-card">
      <span class="state-card__icon"><Icon name="file" :size="19" /></span>
      <p class="state-card__title">
        {{ statusFilter ? '这个状态下还没有文档。' : '知识库还是空的。' }}
      </p>
      <p class="state-card__sub">
        {{
          statusFilter
            ? '切回「全部」看看，或者换一个状态。'
            : '先上传一份课件或讲义，解析成功后小芽才能引用它回答问题。'
        }}
      </p>
      <button v-if="!statusFilter" type="button" class="btn btn--ink btn--sm" @click="openPicker">
        <Icon name="upload" :size="14" />
        上传第一份文档
      </button>
      <button v-else type="button" class="btn btn--ghost btn--sm" @click="setStatus(0)">查看全部</button>
    </div>

    <template v-else>
      <ol class="doc-list" :class="{ 'is-loading': loading }">
        <li v-for="doc in docs" :key="doc.id" class="doc">
          <button type="button" class="doc__main" @click="openDetail(doc)">
            <span class="doc__ext">{{ fileBadge(doc) }}</span>
            <span class="doc__body">
              <span class="doc__title">{{ doc.title }}</span>
              <span class="doc__meta">
                <span>{{ formatBytes(doc.file_size) }}</span>
                <template v-if="doc.page_count">
                  <span class="doc__sep">·</span>
                  <span>{{ doc.page_count }} 页</span>
                </template>
                <span class="doc__sep">·</span>
                <span>{{ doc.chunk_count }} 个切片</span>
                <span class="doc__sep">·</span>
                <span>{{ formatDateTime(doc.created_at) }}</span>
              </span>
              <span v-if="doc.status === 3 && doc.error_message" class="doc__error">
                {{ doc.error_message }}
              </span>
            </span>
            <span class="doc__status" :class="`is-${knowledgeStatusTone(doc.status)}`">
              {{ knowledgeStatusLabel(doc.status) }}
            </span>
            <span class="doc__go"><Icon name="chevronRight" :size="15" /></span>
          </button>
          <button
            type="button"
            class="doc__delete"
            :aria-label="`删除 ${doc.title}`"
            @click="askDelete(doc)"
          >
            <Icon name="trash" :size="14" />
          </button>
        </li>
      </ol>

      <nav v-if="pageCount > 1" class="knowledge__pager" aria-label="文档分页">
        <button type="button" class="btn btn--ghost btn--sm" :disabled="page <= 1 || loading" @click="gotoPage(page - 1)">
          <Icon name="arrowLeft" :size="13" />
          上一页
        </button>
        <span class="mono">{{ page }} / {{ pageCount }}</span>
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :disabled="page >= pageCount || loading"
          @click="gotoPage(page + 1)"
        >
          下一页
          <Icon name="arrowRight" :size="13" />
        </button>
      </nav>
    </template>

    <p class="knowledge__foot">
      学生端不直接展示知识库；这里上传的内容只用于小芽检索与讲解引用。
    </p>

    <AppModal v-model="deleteOpen" size="sm" title="删除这份文档？">
      <p class="doc-delete__text">
        《{{ deleteTarget?.title }}》的全文与切片都会被删除，小芽将不再引用它回答本班问题。
      </p>
      <label class="doc-delete__ack">
        <input v-model="deleteAcknowledged" type="checkbox" :disabled="deleting" />
        <span>我确认删除全文与全部切片，删除后不可恢复</span>
      </label>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="deleting" @click="closeDelete">
          取消
        </button>
        <button
          type="button"
          class="btn btn--danger btn--sm"
          :disabled="deleting || !deleteAcknowledged"
          @click="confirmDelete"
        >
          {{ deleting ? '删除中…' : '确认删除' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.knowledge {
  padding-bottom: 96px;
}

/* ---------- 上传 ---------- */
.upload {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(240px, 0.6fr);
  gap: 18px;
  margin-bottom: 24px;
  border-radius: 24px;
  padding: 18px;
}

.upload__drop {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 168px;
  border: 1.5px dashed var(--color-line);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.45);
  text-align: center;
  transition: border-color var(--dur), background var(--dur);
}

.upload__drop:hover,
.upload__drop.is-dragging {
  border-color: var(--color-lime-deep);
  background: var(--color-lime-wash);
}

.upload__drop.is-disabled {
  pointer-events: none;
  opacity: 0.6;
}

.upload__input {
  display: none;
}

.upload__icon {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.upload__title {
  font-size: var(--text-base);
  font-weight: 650;
  color: var(--color-ink);
}

.upload__hint {
  max-width: 380px;
  font-size: var(--text-2xs);
  line-height: 1.6;
  color: var(--color-ink-3);
}

.upload__side {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 12px;
}

.upload__actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.upload__size {
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.upload__note {
  margin: 0;
  font-size: var(--text-2xs);
  line-height: 1.6;
  color: var(--color-ink-3);
}

.upload__files {
  display: flex;
  grid-column: 1 / -1;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.upload__file {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border-radius: 10px;
  background: rgba(19, 26, 21, 0.035);
}

.upload__file-ext {
  flex: none;
  padding: 2px 6px;
  border-radius: 5px;
  background: var(--color-ink);
  color: var(--color-paper-2);
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.06em;
}

.upload__file-name {
  overflow: hidden;
  flex: 1;
  font-size: var(--text-xs);
  color: var(--color-ink-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.upload__file-size {
  flex: none;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.upload__file-remove {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  flex: none;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: var(--color-ink-3);
}

.upload__file-remove:hover {
  background: #fdf0ee;
  color: var(--color-danger);
}

.upload__skipped {
  grid-column: 1 / -1;
  border-radius: 12px;
  padding: 11px 14px;
  background: var(--color-warn-wash);
  box-shadow: inset 0 0 0 1px rgba(146, 100, 12, 0.16);
}

.upload__skipped-head {
  margin: 0;
  font-size: var(--text-xs);
  font-weight: 650;
  color: var(--color-warn);
}

.upload__skipped ul,
.upload__successes {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}

.upload__skipped li,
.upload__successes li {
  display: flex;
  gap: 8px;
  font-size: var(--text-2xs);
}

.upload__skipped li {
  color: var(--color-warn);
}

.upload__successes li {
  color: var(--color-success);
}

.upload__skipped b,
.upload__successes b {
  flex: none;
  max-width: 48%;
  overflow: hidden;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.upload__result {
  grid-column: 1 / -1;
  border-radius: 12px;
  padding: 12px 14px;
  background: var(--color-success-wash);
  box-shadow: inset 0 0 0 1px var(--color-success-line);
}

.upload__result-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.upload__result-title {
  font-size: var(--text-xs);
  font-weight: 650;
  color: var(--color-success);
}

.upload__result-close {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--color-ink-3);
}

.upload__failures {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}

.upload__failures li {
  display: flex;
  gap: 8px;
  font-size: var(--text-2xs);
  color: var(--color-danger);
}

.upload__failures b {
  flex: none;
  font-weight: 650;
}

.inline-state {
  grid-column: 1 / -1;
  border-radius: 10px;
  padding: 9px 12px;
  font-size: var(--text-xs);
}

.inline-state--error {
  background: #fdf0ee;
  color: var(--color-danger);
}

/* ---------- 工具条 ---------- */
.knowledge__toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.seg {
  display: inline-flex;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
}

.seg__btn {
  height: 30px;
  padding: 0 13px;
  border: 0;
  border-radius: 999px;
  background: transparent;
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--color-ink-3);
}

.seg__btn:hover {
  color: var(--color-ink);
}

.seg__btn.is-on {
  background: var(--color-paper-2);
  color: var(--color-ink);
  box-shadow: 0 1px 2px rgba(13, 23, 18, 0.08);
}

.knowledge__count {
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

/* ---------- 文档列表 ---------- */
.doc-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
  transition: opacity var(--dur);
}

.doc-list.is-loading {
  opacity: 0.55;
}

.doc {
  display: flex;
  align-items: stretch;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.56);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
  transition:
    transform var(--dur) var(--ease-out),
    background var(--dur),
    box-shadow var(--dur);
}

.doc:hover {
  transform: translateY(-1px);
  background: rgba(255, 255, 255, 0.82);
  box-shadow: inset 0 0 0 1px var(--color-line), var(--shadow-card);
}

.doc__main {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 14px;
  padding: 14px 10px 14px 16px;
  border: 0;
  border-radius: 16px 0 0 16px;
  background: transparent;
  text-align: left;
}

.doc__ext {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  flex: none;
  border-radius: 12px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: 9.5px;
  font-weight: 750;
  letter-spacing: 0.04em;
}

.doc__body {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 3px;
}

.doc__title {
  overflow: hidden;
  font-size: var(--text-base);
  font-weight: 550;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.doc__sep {
  color: var(--color-line);
}

.doc__error {
  overflow: hidden;
  font-size: var(--text-2xs);
  color: var(--color-danger);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc__status {
  flex: none;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: var(--text-2xs);
  font-weight: 650;
}

.doc__status.is-ok {
  background: var(--color-success-wash);
  color: var(--color-success);
}

.doc__status.is-warn {
  background: var(--color-warn-wash);
  color: var(--color-warn);
}

.doc__status.is-danger {
  background: #fdf0ee;
  color: var(--color-danger);
}

.doc__status.is-muted {
  background: rgba(19, 26, 21, 0.05);
  color: var(--color-ink-3);
}

.doc__go {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: none;
  border-radius: 50%;
  color: var(--color-ink-3);
}

.doc:hover .doc__go {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.doc__delete {
  display: grid;
  place-items: center;
  width: 44px;
  flex: none;
  border: 0;
  border-radius: 0 16px 16px 0;
  background: transparent;
  color: var(--color-ink-3);
}

.doc__delete:hover {
  background: #fdf0ee;
  color: var(--color-danger);
}

.knowledge__pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin-top: 22px;
}

.knowledge__pager .mono {
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

.knowledge__foot {
  margin: 26px 0 0;
  border-radius: 14px;
  padding: 13px 16px;
  background: rgba(19, 26, 21, 0.03);
  font-size: var(--text-2xs);
  line-height: 1.7;
  color: var(--color-ink-3);
}

.doc-delete__text {
  margin: 0;
  font-size: var(--text-base);
  line-height: 1.75;
  color: var(--color-ink-2);
}

.doc-delete__ack {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 14px;
  border-radius: 10px;
  padding: 10px 12px;
  background: #fdf0ee;
  font-size: var(--text-xs);
  line-height: 1.55;
  color: var(--color-danger);
  cursor: pointer;
}

.doc-delete__ack input {
  margin-top: 2px;
  accent-color: var(--color-danger);
}

/* ---------- 骨架 ---------- */
.knowledge__skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.doc-sk {
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-radius: 16px;
  padding: 20px 16px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.btn--danger {
  background: var(--color-danger);
  color: #fff;
}

.btn--danger:hover:not(:disabled) {
  background: #961b12;
}

.btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
}

@media (max-width: 900px) {
  .upload {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .upload {
    padding: 14px;
  }

  .upload__drop {
    min-height: 148px;
  }

  .doc__main {
    align-items: flex-start;
    gap: 10px;
    padding: 13px 8px 13px 12px;
  }

  .doc__ext {
    width: 40px;
    height: 40px;
  }

  .doc__title {
    display: -webkit-box;
    white-space: normal;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
  }

  .doc__status {
    display: none;
  }

  .doc__go {
    display: none;
  }

  .doc__delete {
    width: 40px;
  }
}
</style>
