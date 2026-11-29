<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { knowledgeApi } from '@/api'
import type { KnowledgeChunk, KnowledgeDocDetail } from '@/api/types'
import { teacherErrorMessage, useTeacherClass } from '@/composables/useTeacherClass'
import { toast } from '@/composables/useToast'
import { formatDateTime } from '@/lib/format'
import {
  fileExtOf,
  formatBytes,
  knowledgeStatusLabel,
  knowledgeStatusTone,
} from '@/lib/knowledge'

const route = useRoute()
const router = useRouter()
const classId = computed(() => Number(route.params.classId))
const docId = computed(() => Number(route.params.docId))
const { classError, className, loadClass } = useTeacherClass(classId)

const booting = ref(true)
const errorText = ref('')
const doc = ref<KnowledgeDocDetail | null>(null)
const chunks = ref<KnowledgeChunk[]>([])
const chunkTotal = ref(0)
const chunkPage = ref(1)
const chunkPageSize = 20
const chunksLoading = ref(false)
const chunksError = ref('')

const expanded = ref<Set<number>>(new Set())

const deleteOpen = ref(false)
const deleteAcknowledged = ref(false)
const deleting = ref(false)

const chunkPageCount = computed(() => Math.max(1, Math.ceil(chunkTotal.value / chunkPageSize)))
const extLabel = computed(() =>
  (doc.value?.file_ext || (doc.value ? fileExtOf(doc.value.file_name) : 'doc') || 'doc').toUpperCase(),
)
const statusTone = computed(() => (doc.value ? knowledgeStatusTone(doc.value.status) : 'muted'))
const knowledgePath = computed(() => `/teacher/classes/${classId.value}/knowledge`)

const facts = computed(() => {
  if (!doc.value) return []
  return [
    { label: '文件大小', value: formatBytes(doc.value.file_size) },
    ...(doc.value.page_count ? [{ label: '页数', value: `${doc.value.page_count} 页` }] : []),
    { label: '切片', value: `${doc.value.chunk_count} 个` },
    { label: '课程', value: doc.value.course_name || className.value },
    { label: '上传时间', value: formatDateTime(doc.value.created_at) },
  ]
})

async function loadChunks(): Promise<void> {
  chunksLoading.value = true
  chunksError.value = ''
  try {
    const result = await knowledgeApi.chunks(docId.value, {
      page: chunkPage.value,
      page_size: chunkPageSize,
    })
    chunks.value = result.list ?? []
    chunkTotal.value = result.total ?? chunks.value.length
  } catch (cause) {
    chunks.value = []
    chunkTotal.value = 0
    chunksError.value = teacherErrorMessage(cause, '切片加载失败')
  } finally {
    chunksLoading.value = false
  }
}

async function boot(): Promise<void> {
  booting.value = true
  errorText.value = ''
  doc.value = null
  chunks.value = []
  chunkTotal.value = 0
  expanded.value = new Set()
  try {
    const ok = await loadClass()
    if (!ok) return
    doc.value = await knowledgeApi.detail(docId.value)
    await loadChunks()
  } catch (cause) {
    errorText.value = teacherErrorMessage(cause, '文档加载失败')
  } finally {
    booting.value = false
  }
}

function toggleChunk(id: number): void {
  const next = new Set(expanded.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  expanded.value = next
}

function gotoChunkPage(next: number): void {
  const target = Math.min(Math.max(1, next), chunkPageCount.value)
  if (target === chunkPage.value) return
  chunkPage.value = target
  void loadChunks()
}

function askDelete(): void {
  deleteAcknowledged.value = false
  deleteOpen.value = true
}

function closeDelete(): void {
  deleteOpen.value = false
  deleteAcknowledged.value = false
}

async function confirmDelete(): Promise<void> {
  if (!doc.value || deleting.value || !deleteAcknowledged.value) return
  deleting.value = true
  try {
    await knowledgeApi.remove(doc.value.id)
    closeDelete()
    toast.success('文档已删除')
    await router.push(knowledgePath.value)
  } catch (cause) {
    toast.error(teacherErrorMessage(cause, '删除失败，请稍后重试'))
  } finally {
    deleting.value = false
  }
}

watch(docId, () => void boot())

onMounted(() => {
  void boot()
})
</script>

<template>
  <div class="page doc-page">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">KNOWLEDGE · 文档详情</p>
        <h1 class="page-title">{{ doc?.title || '文档详情' }}</h1>
        <p class="page-sub">
          <template v-if="doc">
            {{ className }} · {{ doc.file_name }}
            <span class="doc-page__status" :class="`is-${statusTone}`">
              {{ knowledgeStatusLabel(doc.status) }}
            </span>
          </template>
          <template v-else>查看解析状态与切片内容，确认小芽能正确引用。</template>
        </p>
      </div>
      <div class="page-actions">
        <RouterLink :to="knowledgePath" class="btn btn--ghost btn--sm">
          <Icon name="arrowLeft" :size="13" />
          返回知识库
        </RouterLink>
        <button
          v-if="doc"
          type="button"
          class="btn btn--danger-ghost btn--sm"
          @click="askDelete"
        >
          <Icon name="trash" :size="13" />
          删除文档
        </button>
      </div>
    </header>

    <div v-if="booting" class="doc-page__skeleton" aria-label="文档加载中">
      <span class="sk-line" style="width: 32%; height: 20px" />
      <span class="sk-line" style="width: 70%" />
      <span class="sk-line" style="width: 100%; height: 120px" />
    </div>

    <div v-else-if="classError || errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">文档没有打开</p>
      <p class="state-card__sub">{{ classError || errorText }}</p>
      <div class="doc-page__state-actions">
        <RouterLink :to="knowledgePath" class="btn btn--ink btn--sm">返回知识库</RouterLink>
        <button type="button" class="btn btn--ghost btn--sm" @click="boot">
          <Icon name="refresh" :size="14" />
          重试
        </button>
      </div>
    </div>

    <template v-else-if="doc">
      <section class="doc-hero panel-glass reveal" aria-label="文档信息">
        <span class="doc-hero__ext">{{ extLabel }}</span>
        <div class="doc-hero__body">
          <p class="doc-hero__name">{{ doc.file_name }}</p>
          <dl class="doc-hero__facts">
            <div v-for="fact in facts" :key="fact.label">
              <dt>{{ fact.label }}</dt>
              <dd>{{ fact.value }}</dd>
            </div>
          </dl>
        </div>
      </section>

      <div v-if="doc.status === 3" class="doc-banner is-danger" role="alert">
        <Icon name="alert" :size="16" />
        <div>
          <p class="doc-banner__title">这份文档解析失败，暂时不能作为 AI 依据。</p>
          <p class="doc-banner__text">{{ doc.error_message || '请检查文件内容后重新上传。' }}</p>
        </div>
      </div>
      <div v-else-if="doc.status === 1" class="doc-banner is-warn" role="status">
        <Icon name="clock" :size="16" />
        <div>
          <p class="doc-banner__title">文档还在解析中。</p>
          <p class="doc-banner__text">解析完成后刷新本页，切片才会出现在下方。</p>
        </div>
      </div>

      <section class="chunks" aria-label="切片预览">
        <div class="chunks__head">
          <div>
            <p class="eyebrow">CHUNKS · 切片</p>
            <h2 class="chunks__title">AI 检索时实际看到的文本。</h2>
          </div>
          <span class="chunks__count mono">{{ chunkTotal }} 个切片</span>
        </div>

        <div v-if="chunksLoading" class="chunks__skeleton" aria-label="切片加载中">
          <span v-for="index in 3" :key="index" class="chunk-sk">
            <span class="sk-line" style="width: 24%" />
            <span class="sk-line" style="width: 86%; height: 9px" />
          </span>
        </div>

        <div v-else-if="chunksError" class="state-card" role="alert">
          <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
          <p class="state-card__title">切片没有加载出来</p>
          <p class="state-card__sub">{{ chunksError }}</p>
          <button type="button" class="btn btn--ink btn--sm" @click="loadChunks">
            <Icon name="refresh" :size="14" />
            重新加载
          </button>
        </div>

        <div v-else-if="!chunks.length" class="state-card">
          <span class="state-card__icon"><Icon name="file" :size="19" /></span>
          <p class="state-card__title">还没有可预览的切片。</p>
          <p class="state-card__sub">
            {{
              doc.status === 2
                ? '文档解析成功但没有切出内容，可能正文为空。'
                : '解析完成后，切片会自动出现在这里。'
            }}
          </p>
        </div>

        <template v-else>
          <ol class="chunk-list">
            <li v-for="chunk in chunks" :key="chunk.id" class="chunk">
              <div class="chunk__head">
                <span class="chunk__index mono">#{{ String(chunk.chunk_index + 1).padStart(2, '0') }}</span>
                <span v-if="chunk.chapter_title" class="chunk__chapter">{{ chunk.chapter_title }}</span>
                <span v-if="chunk.page_no" class="chunk__page">第 {{ chunk.page_no }} 页</span>
                <span class="chunk__chars mono">{{ chunk.char_count }} 字</span>
              </div>
              <p class="chunk__content" :class="{ 'is-clamped': !expanded.has(chunk.id) }">
                {{ chunk.content }}
              </p>
              <button
                v-if="chunk.content.length > 220"
                type="button"
                class="chunk__toggle"
                @click="toggleChunk(chunk.id)"
              >
                {{ expanded.has(chunk.id) ? '收起' : '展开全文' }}
                <Icon
                  :name="expanded.has(chunk.id) ? 'chevronDown' : 'chevronRight'"
                  :size="12"
                />
              </button>
            </li>
          </ol>

          <nav v-if="chunkPageCount > 1" class="doc-page__pager" aria-label="切片分页">
            <button
              type="button"
              class="btn btn--ghost btn--sm"
              :disabled="chunkPage <= 1 || chunksLoading"
              @click="gotoChunkPage(chunkPage - 1)"
            >
              <Icon name="arrowLeft" :size="13" />
              上一页
            </button>
            <span class="mono">{{ chunkPage }} / {{ chunkPageCount }}</span>
            <button
              type="button"
              class="btn btn--ghost btn--sm"
              :disabled="chunkPage >= chunkPageCount || chunksLoading"
              @click="gotoChunkPage(chunkPage + 1)"
            >
              下一页
              <Icon name="arrowRight" :size="13" />
            </button>
          </nav>
        </template>
      </section>
    </template>

    <AppModal v-model="deleteOpen" size="sm" title="删除这份文档？">
      <p class="doc-page__delete-text">
        《{{ doc?.title }}》的全文与所有切片都会被删除，小芽将不再引用它回答本班问题。
      </p>
      <label class="doc-page__delete-ack">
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
.doc-page {
  padding-bottom: 96px;
}

.doc-page__status {
  display: inline-flex;
  margin-left: 8px;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: var(--text-2xs);
  font-weight: 650;
}

.doc-page__status.is-ok {
  background: var(--color-success-wash);
  color: var(--color-success);
}

.doc-page__status.is-warn {
  background: var(--color-warn-wash);
  color: var(--color-warn);
}

.doc-page__status.is-danger {
  background: #fdf0ee;
  color: var(--color-danger);
}

.doc-page__status.is-muted {
  background: rgba(19, 26, 21, 0.05);
  color: var(--color-ink-3);
}

/* ---------- 文档信息 ---------- */
.doc-hero {
  display: flex;
  align-items: flex-start;
  gap: 18px;
  border-radius: 24px;
  padding: 22px;
}

.doc-hero__ext {
  display: grid;
  place-items: center;
  width: 62px;
  height: 62px;
  flex: none;
  border-radius: 16px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
  font-size: var(--text-xs);
  font-weight: 750;
  letter-spacing: 0.05em;
}

.doc-hero__body {
  min-width: 0;
  flex: 1;
}

.doc-hero__name {
  overflow: hidden;
  margin: 2px 0 0;
  font-size: var(--text-md);
  font-weight: 650;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-hero__facts {
  display: flex;
  flex-wrap: wrap;
  gap: 12px 32px;
  margin: 18px 0 0;
}

.doc-hero__facts dt {
  font-size: var(--text-2xs);
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.doc-hero__facts dd {
  margin: 4px 0 0;
  font-size: var(--text-base);
  font-weight: 550;
  color: var(--color-ink-2);
}

/* ---------- 状态横幅 ---------- */
.doc-banner {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  margin-top: 16px;
  border-radius: 14px;
  padding: 13px 16px;
}

.doc-banner.is-danger {
  background: #fdf0ee;
  color: var(--color-danger);
}

.doc-banner.is-warn {
  background: var(--color-warn-wash);
  color: var(--color-warn);
}

.doc-banner__title {
  margin: 0;
  font-size: var(--text-xs);
  font-weight: 650;
}

.doc-banner__text {
  margin: 3px 0 0;
  font-size: var(--text-2xs);
  line-height: 1.65;
  opacity: 0.9;
}

/* ---------- 切片 ---------- */
.chunks {
  margin-top: 28px;
}

.chunks__head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 14px;
}

.chunks__title {
  margin: 4px 0 0;
  font-size: var(--text-lg);
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.chunks__count {
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

.chunk-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.chunk {
  border-radius: 16px;
  padding: 15px 17px;
  background: rgba(255, 255, 255, 0.6);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.chunk__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.chunk__index {
  font-size: var(--text-2xs);
  font-weight: 700;
  color: var(--color-lime-deep);
}

.chunk__chapter {
  overflow: hidden;
  font-size: var(--text-xs);
  font-weight: 600;
  color: var(--color-ink-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chunk__page,
.chunk__chars {
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.chunk__chars {
  margin-left: auto;
}

.chunk__content {
  margin: 10px 0 0;
  font-size: var(--text-base);
  line-height: 1.75;
  color: var(--color-ink-2);
  white-space: pre-wrap;
  word-break: break-word;
}

.chunk__content.is-clamped {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 5;
}

.chunk__toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 8px;
  padding: 0;
  border: 0;
  background: transparent;
  font-size: var(--text-2xs);
  font-weight: 600;
  color: var(--color-lime-deep);
}

.doc-page__pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin-top: 22px;
}

.doc-page__pager .mono {
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

.doc-page__skeleton {
  display: flex;
  flex-direction: column;
  gap: 14px;
  border-radius: 24px;
  padding: 24px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.chunks__skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.chunk-sk {
  display: flex;
  flex-direction: column;
  gap: 10px;
  border-radius: 16px;
  padding: 18px 17px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.doc-page__state-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
}

.doc-page__delete-text {
  margin: 0;
  font-size: var(--text-base);
  line-height: 1.75;
  color: var(--color-ink-2);
}

.doc-page__delete-ack {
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

.doc-page__delete-ack input {
  margin-top: 2px;
  accent-color: var(--color-danger);
}

.btn--danger {
  background: var(--color-danger);
  color: #fff;
}

.btn--danger:hover:not(:disabled) {
  background: #961b12;
}

.btn--danger-ghost {
  background: transparent;
  color: var(--color-danger);
  box-shadow: inset 0 0 0 1px rgba(180, 35, 24, 0.24);
}

.btn--danger-ghost:hover {
  background: #fdf0ee;
}

.btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  transform: none;
}

@media (max-width: 640px) {
  .doc-hero {
    flex-direction: column;
    gap: 14px;
    padding: 18px;
  }

  .doc-hero__name {
    white-space: normal;
    word-break: break-all;
  }

  .doc-hero__facts {
    gap: 10px 22px;
  }

  .chunks__head {
    align-items: flex-start;
    flex-direction: column;
    gap: 6px;
  }

  .chunk {
    padding: 13px 14px;
  }
}
</style>
