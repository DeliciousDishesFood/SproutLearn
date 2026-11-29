<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import Icon from '@/components/Icon.vue'
import { docsApi } from '@/api'
import type { DocSummary } from '@/api/types'

const loading = ref(true)
const errorText = ref('')
const docs = ref<DocSummary[]>([])

const title = computed(() => {
  if (loading.value) return '正在整理文档…'
  if (errorText.value) return '文档暂时没有加载出来。'
  if (!docs.value.length) return '这里还没有面向学生的文档。'
  return `共 ${docs.value.length} 篇使用说明。`
})

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return cause instanceof Error && cause.message ? cause.message : fallback
}

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    docs.value = (await docsApi.list()) ?? []
  } catch (cause) {
    errorText.value = messageOf(cause, '文档清单加载失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page page-narrow docs">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">DOCS · 文档中心</p>
        <h1 class="page-title">{{ title }}</h1>
        <p class="page-sub">
          文档由后端按当前角色过滤，只展示你有权限阅读的内容；更新后这里会同步显示。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink to="/student/me" class="btn btn--ghost">
          我的账号
          <Icon name="arrowRight" :size="14" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loading" class="docs__skeleton" aria-label="文档加载中">
      <div v-for="index in 3" :key="index" class="docs__sk-card">
        <span class="sk-line" style="width: 30%" />
        <span class="sk-line" style="width: 72%; height: 20px" />
        <span class="sk-line" style="width: 52%" />
      </div>
    </div>

    <div v-else-if="errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">文档清单没有加载出来</p>
      <p class="state-card__sub">{{ errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <div v-else-if="!docs.length" class="state-card">
      <span class="state-card__icon"><Icon name="file" :size="19" /></span>
      <p class="state-card__title">还没有面向学生的使用文档</p>
      <p class="state-card__sub">
        文档中心会随功能上线逐步补充。在这之前，待办和成绩在工作台与课程页，QQ 绑定在我的页完成。
      </p>
      <div class="docs__empty-actions">
        <RouterLink to="/student" class="btn btn--ink btn--sm">
          回工作台
          <Icon name="arrowRight" :size="13" />
        </RouterLink>
        <RouterLink to="/student/me" class="btn btn--ghost btn--sm">
          绑定 QQ
          <Icon name="arrowUpRight" :size="13" />
        </RouterLink>
      </div>
    </div>

    <div v-else class="docs__list">
      <RouterLink
        v-for="(doc, index) in docs"
        :key="doc.slug"
        :to="`/student/docs/${doc.slug}`"
        class="doc-card reveal"
        :style="{ '--i': index + 1 }"
      >
        <span class="doc-card__icon"><Icon name="file" :size="17" /></span>
        <span class="doc-card__main">
          <span class="doc-card__title">{{ doc.title }}</span>
          <span class="doc-card__summary">{{ doc.summary || '打开查看正文。' }}</span>
          <span class="doc-card__meta mono">
            {{ doc.updated_at ? `更新于 ${doc.updated_at}` : '未标注更新时间' }}
          </span>
        </span>
        <Icon name="arrowRight" :size="15" class="doc-card__arrow" />
      </RouterLink>
    </div>
  </div>
</template>

<style scoped>
.docs {
  padding-bottom: 96px;
}

.docs__list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.doc-card {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 20px 22px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.62);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line-soft),
    var(--shadow-card);
  transition:
    transform var(--dur) var(--ease-out),
    box-shadow var(--dur);
}

.doc-card:hover {
  transform: translateY(-2px);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line),
    var(--shadow-card);
}

.doc-card__icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.doc-card__main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.doc-card__title {
  font-size: 15px;
  font-weight: 650;
  letter-spacing: -0.015em;
  color: var(--color-ink);
}

.doc-card__summary {
  font-size: 12px;
  line-height: 1.65;
  color: var(--color-ink-2);
}

.doc-card__meta {
  margin-top: 4px;
  font-size: 10px;
  letter-spacing: 0.04em;
  color: var(--color-ink-3);
}

.doc-card__arrow {
  flex: none;
  align-self: center;
  color: var(--color-ink-3);
  transition:
    transform var(--dur) var(--ease-out),
    color var(--dur);
}

.doc-card:hover .doc-card__arrow {
  transform: translateX(3px);
  color: var(--color-lime-deep);
}

.docs__empty-actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-top: 8px;
}

.docs__skeleton {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.docs__sk-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 24px 22px;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

@media (max-width: 720px) {
  .doc-card {
    padding: 17px 16px;
    border-radius: 18px;
  }
}
</style>
