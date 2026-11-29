<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Icon from '@/components/Icon.vue'
import { docsApi } from '@/api'
import type { DocDetail, DocSummary } from '@/api/types'
import { renderMarkdown } from '@/lib/markdown'
import { formatDateTime } from '@/lib/format'

const docs = ref<DocSummary[]>([])
const activeSlug = ref('')
const detail = ref<DocDetail | null>(null)
const loadingList = ref(true)
const loadingDetail = ref(false)
const errorText = ref('')
const detailError = ref('')

const activeDoc = computed(() => docs.value.find((item) => item.slug === activeSlug.value) ?? null)
const rendered = computed(() => {
  const source = detail.value?.content ?? detail.value?.markdown ?? ''
  // 页头已经展示标题；正文自带的第一个 H1 与它重复，渲染前去掉。
  const body = source.replace(/^\s*#\s+.*(?:\r?\n)+/, '').trim()
  if (!body) return '<p>这篇文档暂无正文。</p>'
  return renderMarkdown(body)
})

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40401) return '这篇文档不存在或已下线'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function openDoc(slug: string): Promise<void> {
  if (!slug) return
  activeSlug.value = slug
  loadingDetail.value = true
  detailError.value = ''
  try {
    detail.value = await docsApi.detail(slug)
  } catch (cause) {
    detail.value = null
    detailError.value = messageOf(cause, '正文加载失败')
  } finally {
    loadingDetail.value = false
  }
}

async function load(): Promise<void> {
  loadingList.value = true
  errorText.value = ''
  try {
    docs.value = (await docsApi.list()) ?? []
    if (docs.value.length) await openDoc(docs.value[0].slug)
  } catch (cause) {
    docs.value = []
    errorText.value = messageOf(cause, '文档清单加载失败')
  } finally {
    loadingList.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page tdocs">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">DOCS · 文档中心</p>
        <h1 class="page-title">把机器人、题库和批改说明放在一起。</h1>
        <p class="page-sub">文档由后端按当前角色过滤；新功能上线后会自动出现在左侧目录。</p>
      </div>
      <div class="page-actions">
        <RouterLink to="/teacher/settings" class="btn btn--ghost btn--sm">
          账号设置
          <Icon name="arrowRight" :size="13" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loadingList" class="tdocs__loading" aria-label="文档加载中">
      <span class="tdocs__sk" />
      <span class="tdocs__sk tdocs__sk--body" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">文档清单没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <div v-else-if="!docs.length" class="state-card">
      <span class="state-card__icon"><Icon name="file" :size="19" /></span>
      <p class="state-card__title">还没有面向教师的文档</p>
      <p class="state-card__sub">文档中心会随功能上线补充；先回工作台继续建班和组卷。</p>
      <RouterLink to="/teacher" class="btn btn--ink btn--sm">
        回工作台
        <Icon name="arrowRight" :size="13" />
      </RouterLink>
    </div>

    <div v-else class="tdocs__layout">
      <aside class="tdocs__nav reveal" style="--i: 1" aria-label="文档目录">
        <p class="tdocs__nav-title mono">目录 · {{ docs.length }}</p>
        <button
          v-for="item in docs"
          :key="item.slug"
          type="button"
          class="doc-nav"
          :class="{ 'is-active': item.slug === activeSlug }"
          :aria-current="item.slug === activeSlug ? 'true' : undefined"
          @click="openDoc(item.slug)"
        >
          <span class="doc-nav__title">{{ item.title }}</span>
          <span class="doc-nav__meta">{{ item.summary || '打开查看正文' }}</span>
        </button>
      </aside>

      <section class="tdocs__body reveal" style="--i: 2" aria-live="polite">
        <div v-if="loadingDetail" class="tdocs__detail-loading">
          <span class="sk-line" style="width: 40%; height: 22px" />
          <span class="sk-line" style="width: 100%" />
          <span class="sk-line" style="width: 92%" />
          <span class="sk-line" style="width: 76%" />
        </div>

        <div v-else-if="detailError" class="state-card tdocs__detail-state" role="alert">
          <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
          <p class="state-card__title">正文没有加载出来</p>
          <p class="state-card__sub">{{ detailError }}</p>
          <button type="button" class="btn btn--ink btn--sm" @click="openDoc(activeSlug)">
            <Icon name="refresh" :size="14" />重试
          </button>
        </div>

        <template v-else-if="detail">
          <header class="tdocs__head">
            <p class="eyebrow">DOC · {{ activeDoc?.slug }}</p>
            <h2 class="tdocs__title">{{ detail.title }}</h2>
            <p class="tdocs__summary">{{ detail.summary }}</p>
            <p class="tdocs__meta mono">
              {{ detail.updated_at ? `更新于 ${formatDateTime(detail.updated_at)}` : '未标注更新时间' }}
            </p>
          </header>
          <article class="doc-body" v-html="rendered" />
        </template>

        <div v-else class="state-card tdocs__detail-state">
          <span class="state-card__icon"><Icon name="file" :size="19" /></span>
          <p class="state-card__title">选择一篇文档</p>
          <p class="state-card__sub">左侧目录里点开任意一篇，正文会显示在这里。</p>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.tdocs__loading {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 14px;
}

.tdocs__sk {
  height: 220px;
  border-radius: 20px;
  background: var(--color-mist);
}

.tdocs__sk--body {
  height: 520px;
}

.tdocs__layout {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.tdocs__nav {
  position: sticky;
  top: 24px;
  border-radius: 20px;
  padding: 16px;
  background: rgba(255, 255, 255, 0.58);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.tdocs__nav-title {
  margin: 0 0 9px;
  font-size: 10px;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.doc-nav {
  display: flex;
  width: 100%;
  flex-direction: column;
  gap: 3px;
  border: 0;
  border-radius: 11px;
  padding: 10px 11px;
  background: transparent;
  text-align: left;
  transition:
    background var(--dur),
    box-shadow var(--dur);
}

.doc-nav:hover {
  background: rgba(19, 26, 21, 0.035);
}

.doc-nav.is-active {
  background: #fff;
  box-shadow: inset 0 0 0 1px var(--color-line);
}

.doc-nav__title {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.doc-nav__meta {
  overflow: hidden;
  font-size: 10.5px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tdocs__body {
  min-height: 420px;
  border-radius: 22px;
  padding: 28px 30px;
  background: rgba(255, 255, 255, 0.66);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.tdocs__detail-loading {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.tdocs__detail-state {
  min-height: 340px;
  background: transparent;
  box-shadow: none;
}

.tdocs__head {
  border-bottom: 1px solid var(--color-line-soft);
  padding-bottom: 18px;
}

.tdocs__title {
  margin: 7px 0 0;
  font-size: 24px;
  font-weight: 650;
  letter-spacing: -0.03em;
  color: var(--color-ink);
}

.tdocs__summary {
  margin: 8px 0 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.tdocs__meta {
  margin: 9px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.doc-body {
  margin-top: 18px;
  font-size: 13.5px;
  line-height: 1.85;
  color: var(--color-ink-2);
}

.doc-body :deep(h1),
.doc-body :deep(h2),
.doc-body :deep(h3) {
  margin: 1.35em 0 0.5em;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.35;
  color: var(--color-ink);
}

.doc-body :deep(h1) {
  font-size: 20px;
}

.doc-body :deep(h2) {
  font-size: 17px;
}

.doc-body :deep(h3) {
  font-size: 15px;
}

.doc-body :deep(p) {
  margin: 0.7em 0;
}

.doc-body :deep(ul),
.doc-body :deep(ol) {
  margin: 0.7em 0;
  padding-left: 1.4em;
}

.doc-body :deep(li) {
  margin: 0.3em 0;
}

.doc-body :deep(code) {
  border-radius: 5px;
  padding: 1px 5px;
  background: rgba(19, 26, 21, 0.06);
  font-family: var(--font-mono);
  font-size: 0.9em;
  color: var(--color-ink);
}

.doc-body :deep(pre) {
  overflow-x: auto;
  border-radius: 12px;
  padding: 13px 15px;
  background: var(--color-graphite);
  color: #e8f4ea;
}

.doc-body :deep(pre code) {
  padding: 0;
  background: transparent;
  color: inherit;
  font-size: 11.5px;
  line-height: 1.7;
}

.doc-body :deep(blockquote) {
  margin: 0.9em 0;
  border-left: 3px solid var(--color-lime);
  border-radius: 0 8px 8px 0;
  padding: 8px 13px;
  background: var(--color-lime-wash);
  color: var(--color-ink-2);
}

.doc-body :deep(table) {
  width: 100%;
  border-collapse: collapse;
  margin: 1em 0;
  font-size: 12px;
}

.doc-body :deep(th),
.doc-body :deep(td) {
  border: 1px solid var(--color-line-soft);
  padding: 7px 9px;
  text-align: left;
  vertical-align: top;
}

.doc-body :deep(th) {
  background: rgba(19, 26, 21, 0.04);
  font-weight: 650;
}

.doc-body :deep(a) {
  color: var(--color-lime-deep);
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (max-width: 900px) {
  .tdocs__layout,
  .tdocs__loading {
    grid-template-columns: 1fr;
  }

  .tdocs__nav {
    position: static;
    display: flex;
    gap: 6px;
    overflow-x: auto;
    padding: 10px;
  }

  .tdocs__nav-title {
    display: none;
  }

  .doc-nav {
    width: auto;
    min-width: 150px;
    flex: none;
  }

  .tdocs__body {
    padding: 20px 18px;
  }
}
</style>
