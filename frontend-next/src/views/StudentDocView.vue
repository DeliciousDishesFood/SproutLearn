<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import { docsApi } from '@/api'
import type { DocDetail } from '@/api/types'
import { renderMarkdown } from '@/lib/markdown'

const route = useRoute()
const slug = computed(() => String(route.params.slug ?? ''))
const loading = ref(true)
const errorText = ref('')
const notFound = ref(false)
const doc = ref<DocDetail | null>(null)

let requestSeq = 0

const bodySource = computed(() => {
  const source = doc.value?.content ?? doc.value?.markdown ?? ''
  // 页头已经展示标题；正文自带的第一个 H1 与它重复，渲染前去掉。
  return source.replace(/^\s*#\s+.*(?:\r?\n)+/, '')
})
const html = computed(() => renderMarkdown(bodySource.value))
const hasBody = computed(() => html.value.trim().length > 0)

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40401) return '这篇文档不存在，或当前账号没有阅读权限'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  const current = ++requestSeq
  loading.value = true
  errorText.value = ''
  notFound.value = false
  doc.value = null
  if (!slug.value) {
    loading.value = false
    notFound.value = true
    errorText.value = '缺少文档标识'
    return
  }
  try {
    const result = await docsApi.detail(slug.value)
    if (current !== requestSeq) return
    doc.value = result
  } catch (cause) {
    if (current !== requestSeq) return
    notFound.value = (cause as { code?: number })?.code === 40401
    errorText.value = messageOf(cause, '文档加载失败')
  } finally {
    if (current === requestSeq) loading.value = false
  }
}

watch(slug, () => void load(), { immediate: true })
</script>

<template>
  <div class="page page-narrow doc">
    <nav class="doc__crumb reveal" aria-label="面包屑">
      <RouterLink to="/student/docs" class="doc__back">
        <Icon name="arrowLeft" :size="14" />
        文档中心
      </RouterLink>
    </nav>

    <header class="doc__head reveal" style="--i: 1">
      <p class="eyebrow">DOC · 使用说明</p>
      <h1 class="page-title">
        <template v-if="loading">正在读取文档…</template>
        <template v-else-if="errorText">
          {{ notFound ? '这篇文档不在这里' : '文档没有加载出来' }}
        </template>
        <template v-else>{{ doc?.title || '文档' }}</template>
      </h1>
      <p v-if="doc?.summary" class="page-sub">{{ doc.summary }}</p>
      <p v-if="doc" class="doc__meta mono">
        {{ doc.updated_at ? `更新于 ${doc.updated_at}` : '未标注更新时间' }}
        <span class="doc__dot" />
        {{ slug }}
      </p>
    </header>

    <div v-if="loading" class="doc__skeleton" aria-label="文档加载中">
      <span class="sk-line" style="width: 28%" />
      <span class="sk-line" style="width: 62%; height: 34px" />
      <span class="sk-line" style="width: 88%" />
      <span class="sk-line" style="width: 76%" />
      <span class="sk-line" style="width: 92%; height: 140px; border-radius: 18px" />
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">可以这样继续</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <div class="doc__error-actions">
        <RouterLink to="/student/docs" class="btn btn--ink btn--sm">
          回文档中心
          <Icon name="arrowRight" :size="13" />
        </RouterLink>
        <button v-if="!notFound" type="button" class="btn btn--ghost btn--sm" @click="load">
          <Icon name="refresh" :size="13" />
          重新加载
        </button>
      </div>
    </div>

    <div v-else-if="!hasBody" class="state-card">
      <span class="state-card__icon"><Icon name="file" :size="19" /></span>
      <p class="state-card__title">这篇文档还没有正文</p>
      <p class="state-card__sub">可以先回文档中心看其他说明，或向老师确认这篇文档的进度。</p>
      <RouterLink to="/student/docs" class="btn btn--ink btn--sm">
        回文档中心
        <Icon name="arrowRight" :size="13" />
      </RouterLink>
    </div>

    <article v-else class="doc__paper reveal" style="--i: 2">
      <div class="md" v-html="html" />
    </article>
  </div>
</template>

<style scoped>
.doc {
  padding-bottom: 96px;
}

.doc__crumb {
  margin-bottom: 22px;
}

.doc__back {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink-3);
  transition: color var(--dur);
}

.doc__back:hover {
  color: var(--color-lime-deep);
}

.doc__head {
  padding-bottom: 26px;
}

.doc__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 16px 0 0;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.doc__dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: var(--color-lime);
}

.doc__paper {
  padding: 34px 40px 40px;
  border-radius: 26px;
  background: rgba(255, 255, 255, 0.68);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
}

.doc__skeleton {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 34px 40px;
  border-radius: 26px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.doc__error-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-top: 8px;
}

/* ---------- Markdown 正文 ---------- */
.md {
  font-size: 13.5px;
  line-height: 1.95;
  color: var(--color-ink-2);
}

.md :deep(> :first-child) {
  margin-top: 0;
}

.md :deep(h1),
.md :deep(h2),
.md :deep(h3),
.md :deep(h4) {
  color: var(--color-ink);
  font-weight: 650;
  letter-spacing: -0.025em;
  line-height: 1.35;
}

.md :deep(h1) {
  margin: 0 0 18px;
  font-size: 26px;
}

.md :deep(h2) {
  margin: 34px 0 12px;
  padding-top: 22px;
  border-top: 1px solid var(--color-line-soft);
  font-size: 18px;
}

.md :deep(h3) {
  margin: 26px 0 10px;
  font-size: 15px;
}

.md :deep(p) {
  margin: 0 0 14px;
}

.md :deep(strong) {
  font-weight: 650;
  color: var(--color-ink);
}

.md :deep(a) {
  color: var(--color-lime-deep);
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.md :deep(ul),
.md :deep(ol) {
  margin: 0 0 16px;
  padding-left: 22px;
}

.md :deep(li) {
  margin: 5px 0;
  padding-left: 2px;
}

.md :deep(li::marker) {
  color: var(--color-lime-deep);
  font-weight: 600;
}

.md :deep(code) {
  padding: 2px 6px;
  border-radius: 6px;
  background: rgba(19, 26, 21, 0.055);
  font-family: var(--font-mono, ui-monospace, SFMono-Regular, Menlo, Consolas, monospace);
  font-size: 0.92em;
  color: var(--color-ink);
}

.md :deep(pre) {
  overflow-x: auto;
  margin: 0 0 18px;
  padding: 18px 20px;
  border-radius: 16px;
  background: #131d16;
  color: #e8f1ea;
  line-height: 1.7;
}

.md :deep(pre code) {
  padding: 0;
  background: transparent;
  color: inherit;
  font-size: 12px;
}

.md :deep(blockquote) {
  margin: 0 0 18px;
  padding: 13px 17px;
  border-left: 3px solid var(--color-lime);
  border-radius: 0 12px 12px 0;
  background: var(--color-lime-wash);
}

.md :deep(blockquote p) {
  margin: 0;
  color: var(--color-ink-2);
}

.md :deep(.md-table) {
  overflow-x: auto;
  margin: 0 0 18px;
  border-radius: 14px;
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.md :deep(table) {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.md :deep(th) {
  padding: 10px 14px;
  background: rgba(19, 26, 21, 0.035);
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.06em;
  text-align: left;
  color: var(--color-ink-3);
  white-space: nowrap;
}

.md :deep(td) {
  padding: 10px 14px;
  border-top: 1px solid var(--color-line-soft);
  color: var(--color-ink-2);
  vertical-align: top;
}

@media (max-width: 720px) {
  .doc__paper {
    padding: 24px 18px 28px;
    border-radius: 20px;
  }

  .doc__skeleton {
    padding: 24px 18px;
  }

  .md {
    font-size: 13px;
  }

  .md :deep(h1) {
    font-size: 22px;
  }

  .md :deep(h2) {
    font-size: 16.5px;
  }
}
</style>
