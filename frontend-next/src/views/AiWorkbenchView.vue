<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { aiDraftsApi, aiKeysApi, buildConnectPrompt, classesApi, fetchMcpTools } from '@/api'
import type { AiKey, AiKeyLog, AiTool, ClassListItem } from '@/api/types'
import { formatDate, formatDateTime } from '@/lib/format'
import { toast } from '@/composables/useToast'

type GrantLevel = 'none' | 'read' | 'draft'

const keys = ref<AiKey[]>([])
const loadingKeys = ref(true)
const keysError = ref('')
const classes = ref<ClassListItem[]>([])
const pendingDrafts = ref<number | null>(null)

const logsKeyId = ref('')
const logs = ref<AiKeyLog[]>([])
const loadingLogs = ref(false)
const logsError = ref('')

const createOpen = ref(false)
const createError = ref('')
const creating = ref(false)
const form = reactive<{ label: string; grants: Record<number, GrantLevel> }>({
  label: '',
  grants: {},
})

const plaintext = ref<{
  key: string
  prefix: string
  scopes: string[]
  title: string
} | null>(null)
const plaintextOpen = computed({
  get: () => plaintext.value !== null,
  set: (value: boolean) => {
    if (!value) {
      plaintext.value = null
      tools.value = []
      toolsError.value = ''
    }
  },
})

const tools = ref<AiTool[]>([])
const toolsError = ref('')
const toolsLoading = ref(false)

const rotateTarget = ref<AiKey | null>(null)
const rotateOpen = computed({
  get: () => rotateTarget.value !== null,
  set: (value: boolean) => {
    if (!value) rotateTarget.value = null
  },
})
const revokeTarget = ref<AiKey | null>(null)
const revokeOpen = computed({
  get: () => revokeTarget.value !== null,
  set: (value: boolean) => {
    if (!value) revokeTarget.value = null
  },
})
const acting = ref(false)
const actionError = ref('')
const promptCopied = ref(false)

const host = computed(() =>
  typeof window === 'undefined' ? 'localhost' : window.location.hostname,
)
const connectDocUrl = computed(() => `http://${host.value}:8080/connect.html`)
const mcpUrl = computed(() => `http://${host.value}:8080/mcp`)

const activeKeys = computed(() => keys.value.filter((item) => isActive(item)))
const keyOptions = computed(() =>
  keys.value.map((item) => ({
    value: String(item.id),
    label: `${item.label}（${item.key_prefix}…）`,
  })),
)
const classNameById = computed(() => {
  const map: Record<number, string> = {}
  for (const item of classes.value) map[item.id] = item.course_name || item.class_name
  return map
})
const grantedClassCount = computed(() => {
  const ids = new Set<number>()
  for (const key of keys.value) {
    if (!isActive(key)) continue
    for (const scope of key.scopes ?? []) {
      const matched = /^class:(\d+)/.exec(scope)
      if (matched) ids.add(Number(matched[1]))
    }
  }
  return ids.size
})
const draftGrantCount = computed(
  () => Object.values(form.grants).filter((level) => level === 'draft').length,
)
const hasGrant = computed(() => Object.values(form.grants).some((level) => level !== 'none'))

function isActive(key: AiKey): boolean {
  if (key.status !== 1) return false
  const expires = new Date(key.expires_at).getTime()
  return !Number.isFinite(expires) || expires > Date.now()
}

function keyStatus(key: AiKey): { label: string; tone: string } {
  if (key.status !== 1) return { label: '已吊销', tone: 'tone--plain' }
  if (!isActive(key)) return { label: '已过期', tone: 'tone--warn' }
  return { label: '有效', tone: 'tone--lime' }
}

function scopeLabels(scopes: string[]): string[] {
  const labels: string[] = []
  for (const scope of scopes ?? []) {
    const matched = /^class:(\d+)(:draft)?$/.exec(scope)
    if (matched) {
      const classId = Number(matched[1])
      const name = classNameById.value[classId] ?? `课程 ${classId}`
      labels.push(`${name} · ${matched[2] ? '可起草稿' : '只读'}`)
      continue
    }
    labels.push(scope)
  }
  return labels
}

function statusOfLog(status: string): { label: string; tone: string } {
  if (status === 'ok') return { label: '成功', tone: 'tone--lime' }
  if (status === 'denied') return { label: '拒绝', tone: 'tone--warn' }
  return { label: '失败', tone: 'tone--danger' }
}

function messageOf(cause: unknown, fallback: string): string {
  const code = (cause as { code?: number })?.code
  if (code === 40301) return '当前账号不是教师，无法管理 AI Key'
  if (code === 40302) return '无权访问这个班级'
  if (code === 40401) return '资源不存在或已被删除'
  if (code === 42901) return '最多只能同时保留 5 个有效 Key，请先吊销不用的 Key'
  if (code === 43002) return '这个 Key 无效或已过期'
  if (code === 43007) return '调用太频繁，请稍后再试'
  if (code === -1) return '暂时连不上服务器，请确认后端已启动'
  return (cause as Error)?.message || fallback
}

async function loadKeys(): Promise<void> {
  loadingKeys.value = true
  keysError.value = ''
  try {
    const result = await aiKeysApi.list()
    keys.value = result.list ?? []
    if (!logsKeyId.value && keys.value.length) logsKeyId.value = String(keys.value[0].id)
  } catch (cause) {
    keysError.value = messageOf(cause, 'Key 列表加载失败')
  } finally {
    loadingKeys.value = false
  }
}

async function loadClasses(): Promise<void> {
  try {
    const result = await classesApi.list({ page: 1, page_size: 50 })
    classes.value = (result.list ?? []).filter((item) => item.status === 1)
  } catch {
    classes.value = []
  }
}

async function loadPending(): Promise<void> {
  try {
    const result = await aiDraftsApi.list('pending')
    pendingDrafts.value = (result.list ?? []).length
  } catch {
    pendingDrafts.value = null
  }
}

async function loadLogs(): Promise<void> {
  const keyId = Number(logsKeyId.value)
  if (!Number.isInteger(keyId) || keyId <= 0) {
    logs.value = []
    return
  }
  loadingLogs.value = true
  logsError.value = ''
  try {
    const result = await aiKeysApi.logs(keyId)
    logs.value = result.list ?? []
  } catch (cause) {
    logs.value = []
    logsError.value = messageOf(cause, '调用记录加载失败')
  } finally {
    loadingLogs.value = false
  }
}

function openCreate(): void {
  form.label = ''
  form.grants = {}
  for (const item of classes.value) form.grants[item.id] = 'none'
  createError.value = ''
  createOpen.value = true
}

function grantOf(classId: number): GrantLevel {
  return form.grants[classId] ?? 'none'
}

const grantOptions = [
  { value: 'read', label: '只读' },
  { value: 'draft', label: '只读 + 起草稿' },
]

function setGrant(classId: number, checked: boolean): void {
  form.grants[classId] = checked ? 'read' : 'none'
  if (createError.value) createError.value = ''
}

function setLevel(classId: number, value: string | number): void {
  form.grants[classId] = value === 'draft' ? 'draft' : 'read'
}

async function submitCreate(): Promise<void> {
  if (creating.value) return
  createError.value = ''
  if (!form.label.trim()) {
    createError.value = '请给这个 Key 起一个名字'
    return
  }
  const grants = classes.value
    .filter((item) => grantOf(item.id) !== 'none')
    .map((item) => ({ class_id: item.id, allow_draft: grantOf(item.id) === 'draft' }))
  if (!grants.length) {
    createError.value = '请至少勾选一个允许 AI 访问的班级'
    return
  }
  creating.value = true
  try {
    const result = await aiKeysApi.create({ label: form.label.trim(), grants })
    createOpen.value = false
    plaintext.value = {
      key: result.key,
      prefix: result.key_prefix,
      scopes: result.scopes,
      title: 'Key 已创建',
    }
    tools.value = []
    toolsError.value = ''
    await loadKeys()
    logsKeyId.value = String(result.id)
    toast.success('Key 已创建，请立即保存明文')
  } catch (cause) {
    createError.value = messageOf(cause, 'Key 创建失败')
  } finally {
    creating.value = false
  }
}

async function copyText(value: string, label: string): Promise<void> {
  try {
    // 局域网 http 不是安全上下文，navigator.clipboard 直接不可用，必须留退路。
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(value)
    } else {
      const area = document.createElement('textarea')
      area.value = value
      area.setAttribute('readonly', '')
      area.style.position = 'fixed'
      area.style.top = '-1000px'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      const copied = document.execCommand('copy')
      document.body.removeChild(area)
      if (!copied) throw new Error('execCommand copy failed')
    }
    toast.success(`${label}已复制`)
  } catch {
    toast.error('复制失败，请手动选择文本')
  }
}

async function copyPrompt(): Promise<void> {
  await copyText(buildConnectPrompt(host.value), '接入提示词')
  promptCopied.value = true
}

async function verifyKey(): Promise<void> {
  if (!plaintext.value || toolsLoading.value) return
  toolsLoading.value = true
  toolsError.value = ''
  try {
    tools.value = await fetchMcpTools(plaintext.value.key)
    toast.success(`连接成功，共 ${tools.value.length} 个工具`)
  } catch (cause) {
    toolsError.value = cause instanceof Error ? cause.message : '连接验证失败'
  } finally {
    toolsLoading.value = false
  }
}

function askRotate(key: AiKey): void {
  actionError.value = ''
  rotateTarget.value = key
}

function askRevoke(key: AiKey): void {
  actionError.value = ''
  revokeTarget.value = key
}

async function doRotate(): Promise<void> {
  const target = rotateTarget.value
  if (!target || acting.value) return
  acting.value = true
  actionError.value = ''
  try {
    const result = await aiKeysApi.rotate(target.id)
    rotateTarget.value = null
    plaintext.value = {
      key: result.key,
      prefix: result.key_prefix,
      scopes: [],
      title: 'Key 已轮换',
    }
    tools.value = []
    await loadKeys()
    toast.success('已轮换，旧 Key 立即失效')
  } catch (cause) {
    actionError.value = messageOf(cause, '轮换失败')
  } finally {
    acting.value = false
  }
}

async function doRevoke(): Promise<void> {
  const target = revokeTarget.value
  if (!target || acting.value) return
  acting.value = true
  actionError.value = ''
  try {
    await aiKeysApi.revoke(target.id)
    revokeTarget.value = null
    await loadKeys()
    await loadLogs()
    toast.success('Key 已吊销')
  } catch (cause) {
    actionError.value = messageOf(cause, '吊销失败')
  } finally {
    acting.value = false
  }
}

watch(logsKeyId, () => {
  void loadLogs()
})

onMounted(async () => {
  await Promise.all([loadKeys(), loadClasses(), loadPending()])
  if (logsKeyId.value) await loadLogs()
})
</script>

<template>
  <div class="page aiw">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">AI WORKBENCH · AI 工作台</p>
        <h1 class="page-title">把钥匙交给 AI，但门由你开。</h1>
        <p class="page-sub">
          外部 AI 只能读取你授权的班级，或创建需要你确认的草稿；它永远不能直接写入。Key 明文只在创建或轮换时出现一次。
        </p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn--primary" @click="openCreate">
          <Icon name="plus" :size="15" />
          创建 Key
        </button>
      </div>
    </header>

    <section class="aiw__stats reveal" style="--i: 1" aria-label="AI Key 概要">
      <div class="aiw__stat">
        <span class="aiw__stat-value mono">{{ activeKeys.length }}<em>/5</em></span>
        <span class="aiw__stat-label">有效 Key</span>
      </div>
      <div class="aiw__stat">
        <span class="aiw__stat-value mono">{{ grantedClassCount }}</span>
        <span class="aiw__stat-label">授权班级</span>
      </div>
      <div class="aiw__stat">
        <span class="aiw__stat-value mono">{{ pendingDrafts ?? '—' }}</span>
        <span class="aiw__stat-label">待确认草稿</span>
      </div>
      <RouterLink to="/teacher/ai-drafts" class="aiw__stat aiw__stat--link">
        <span class="aiw__stat-value"><Icon name="arrowUpRight" :size="20" /></span>
        <span class="aiw__stat-label">去 AI 待办</span>
      </RouterLink>
    </section>

    <div v-if="keysError" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">Key 没有加载出来</p>
      <p class="state-card__sub">{{ keysError }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="loadKeys">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <template v-else>
      <section class="aiw__section reveal" style="--i: 2" aria-labelledby="keys-title">
        <div class="aiw__section-head">
          <div>
            <h2 id="keys-title" class="aiw__section-title">我的 Key</h2>
            <p class="aiw__section-sub">每个 Key 按班级授权；轮换或吊销后，旧 Key 立即失效。</p>
          </div>
          <span class="aiw__count mono">{{ keys.length }} 个</span>
        </div>

        <div v-if="loadingKeys" class="aiw__skeleton">
          <span v-for="index in 2" :key="index" class="aiw__sk-row" />
        </div>

        <div v-else-if="!keys.length" class="state-card">
          <span class="state-card__icon"><Icon name="sparkle" :size="19" /></span>
          <p class="state-card__title">还没有 AI Key</p>
          <p class="state-card__sub">
            创建后，Claude、Cursor 等外部 AI 才能真正读到你的班级数据；没有 Key 时只能看这一页。
          </p>
          <button type="button" class="btn btn--ink btn--sm" @click="openCreate">
            <Icon name="plus" :size="14" />创建第一个 Key
          </button>
        </div>

        <div v-else class="aiw__keys">
          <article v-for="key in keys" :key="key.id" class="keycard">
            <div class="keycard__top">
              <code class="keycard__prefix">{{ key.key_prefix }}…</code>
              <span class="tone" :class="keyStatus(key).tone">{{ keyStatus(key).label }}</span>
              <strong class="keycard__label">{{ key.label }}</strong>
            </div>

            <div class="keycard__scopes">
              <span v-for="label in scopeLabels(key.scopes)" :key="label" class="scope-chip">
                {{ label }}
              </span>
              <span v-if="!key.scopes?.length" class="scope-chip scope-chip--muted">无班级授权</span>
            </div>

            <div class="keycard__foot">
              <p class="keycard__meta">
                最后使用 {{ formatDateTime(key.last_used_at) }} · 到期 {{ formatDate(key.expires_at) }}
              </p>
              <div class="keycard__actions">
                <button
                  type="button"
                  class="btn btn--ghost btn--sm"
                  :disabled="!isActive(key)"
                  @click="askRotate(key)"
                >
                  轮换
                </button>
                <button
                  type="button"
                  class="btn btn--sm keycard__revoke"
                  :disabled="!isActive(key)"
                  @click="askRevoke(key)"
                >
                  吊销
                </button>
              </div>
            </div>
          </article>
        </div>
      </section>

      <section class="aiw__section reveal" style="--i: 3" aria-labelledby="logs-title">
        <div class="aiw__section-head">
          <div>
            <h2 id="logs-title" class="aiw__section-title">调用记录</h2>
            <p class="aiw__section-sub">外部 AI 每次调用都会留痕；失败和拒绝也会记录。</p>
          </div>
          <AppSelect
            v-if="keyOptions.length"
            v-model="logsKeyId"
            class="aiw__log-pick"
            :options="keyOptions"
            aria-label="选择要查看的 Key"
          />
        </div>

        <div v-if="!keyOptions.length" class="aiw__empty-line">
          创建 Key 后，这里会出现外部 AI 的调用记录。
        </div>
        <div v-else-if="loadingLogs" class="aiw__empty-line">正在读取调用记录…</div>
        <div v-else-if="logsError" class="state-card" role="alert">
          <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
          <p class="state-card__title">调用记录没有加载出来</p>
          <p class="state-card__sub">{{ logsError }}</p>
          <button type="button" class="btn btn--ink btn--sm" @click="loadLogs">
            <Icon name="refresh" :size="14" />重新加载
          </button>
        </div>
        <div v-else-if="!logs.length" class="aiw__empty-line">
          暂无调用记录。把接入提示词发给 AI，问一句班级情况就会出现在这里。
        </div>

        <div v-else class="logs">
          <details v-for="log in logs" :key="log.id" class="log">
            <summary class="log__row">
              <span class="log__time">{{ formatDateTime(log.created_at) }}</span>
              <code class="log__tool">{{ log.tool_name }}</code>
              <span class="tone" :class="statusOfLog(log.status).tone">
                {{ statusOfLog(log.status).label }}
              </span>
              <span v-if="log.tool_name.startsWith('draft_')" class="tone tone--warn">草稿类</span>
              <span class="log__elapsed mono">
                {{ log.elapsed_ms != null ? `${log.elapsed_ms} ms` : '—' }}
              </span>
            </summary>
            <div class="log__body">
              <p class="log__meta">
                入口 {{ log.entry }} · 确认 {{ log.confirm_result || 'none' }} · 降级
                {{ log.degraded ? '是' : '否' }}
                <template v-if="log.error_code"> · 错误码 {{ log.error_code }}</template>
              </p>
              <pre v-if="log.scope_snapshot" class="log__scope">{{ log.scope_snapshot }}</pre>
            </div>
          </details>
        </div>
      </section>

      <section class="aiw__section guide reveal" style="--i: 4" aria-labelledby="guide-title">
        <div class="aiw__section-head">
          <div>
            <h2 id="guide-title" class="aiw__section-title">三步接入</h2>
            <p class="aiw__section-sub">不需要懂 MCP：创建 Key，复制提示词，粘贴给 AI 即可。</p>
          </div>
          <a :href="connectDocUrl" target="_blank" rel="noopener" class="btn btn--ghost btn--sm">
            完整文档
            <Icon name="arrowUpRight" :size="13" />
          </a>
        </div>

        <ol class="steps">
          <li class="step">
            <span class="step__no mono">01</span>
            <div class="step__body">
              <h3 class="step__title">创建 Key</h3>
              <p class="step__text">勾选允许访问的班级。需要 AI 出题或组卷时，再加「可起草稿」。</p>
              <button type="button" class="btn btn--ghost btn--sm" @click="openCreate">
                创建 Key
              </button>
            </div>
          </li>
          <li class="step">
            <span class="step__no mono">02</span>
            <div class="step__body">
              <h3 class="step__title">复制提示词</h3>
              <p class="step__text">粘贴给 AI 之前，把 Key 填进提示词里的 <code>&lt;你的 Key&gt;</code> 处。</p>
              <button type="button" class="btn btn--ink btn--sm" @click="copyPrompt">
                <Icon name="copy" :size="13" />
                复制接入提示词
              </button>
              <p v-if="promptCopied" class="step__hint" role="status">
                已复制。把 Key 粘贴到提示词中的占位符处。
              </p>
            </div>
          </li>
          <li class="step">
            <span class="step__no mono">03</span>
            <div class="step__body">
              <h3 class="step__title">粘贴给 AI</h3>
              <p class="step__text">
                发到 Claude、Cursor、Cline 或任意支持 MCP 的客户端，然后问一句「我的班级最近怎么样」。
              </p>
              <p class="step__endpoint mono">MCP · {{ mcpUrl }}</p>
            </div>
          </li>
        </ol>

        <p class="guide__note">
          <Icon name="info" :size="13" />
          外部 AI 的写操作只会生成草稿，必须由你在
          <RouterLink to="/teacher/ai-drafts">AI 待办</RouterLink>
          确认后才会执行。
        </p>
      </section>
    </template>

    <!-- 创建 Key -->
    <AppModal
      v-model="createOpen"
      title="创建 AI Key"
      description="选择这个 Key 能访问的班级；创建后明文只显示一次。"
      size="md"
    >
      <div class="modal-form">
        <AppInput
          v-model="form.label"
          label="Key 名称"
          placeholder="例如：Claude 桌面端"
          :maxlength="64"
          hint="方便你在调用记录里分辨是哪一个客户端"
          required
        >
          <template #prefix><Icon name="sparkle" :size="15" /></template>
        </AppInput>

        <div class="grant">
          <div class="grant__head">
            <span class="grant__label">允许访问的班级</span>
            <span class="grant__hint">
              已选 {{ Object.values(form.grants).filter((level) => level !== 'none').length }} 个
              <template v-if="draftGrantCount"> · 其中 {{ draftGrantCount }} 个可起草稿</template>
            </span>
          </div>

          <p v-if="!classes.length" class="grant__empty">还没有可授权的班级，先去「我的班级」建班。</p>
          <ul v-else class="grant__list">
            <li v-for="item in classes" :key="item.id" class="grant__row">
              <label class="grant__check">
                <input
                  type="checkbox"
                  :checked="grantOf(item.id) !== 'none'"
                  @change="setGrant(item.id, ($event.target as HTMLInputElement).checked)"
                />
                <span class="grant__name">{{ item.course_name || item.class_name }}</span>
                <span class="grant__class">{{ item.class_name }}</span>
              </label>
              <AppSelect
                v-if="grantOf(item.id) !== 'none'"
                class="grant__select"
                :model-value="grantOf(item.id)"
                :options="grantOptions"
                :aria-label="`${item.class_name} 的权限`"
                @update:model-value="setLevel(item.id, $event)"
              />
            </li>
          </ul>
        </div>

        <p v-if="createError" class="form-error" role="alert">
          <Icon name="info" :size="14" />
          {{ createError }}
        </p>
      </div>

      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="creating" @click="createOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--primary btn--sm" :disabled="creating" @click="submitCreate">
          <span v-if="creating" class="auth-spinner" aria-hidden="true" />
          {{ creating ? '创建中…' : '创建 Key' }}
        </button>
      </template>
    </AppModal>

    <!-- 明文只出现一次 -->
    <AppModal
      v-model="plaintextOpen"
      :title="plaintext?.title || 'Key 已创建'"
      description="这是唯一一次显示明文。关闭后无法再查看；请立刻复制并妥善保存。"
      size="md"
      persistent
    >
      <div v-if="plaintext" class="plain">
        <div class="plain__warn">
          <Icon name="alert" :size="15" />
          <span>不要截图发到群里，也不要写进代码仓库。泄露后请立即轮换。</span>
        </div>
        <code class="plain__key">{{ plaintext.key }}</code>
        <div class="plain__actions">
          <button type="button" class="btn btn--ink btn--sm" @click="copyText(plaintext.key, 'Key')">
            <Icon name="copy" :size="13" />
            复制 Key
          </button>
          <button
            type="button"
            class="btn btn--ghost btn--sm"
            :disabled="toolsLoading"
            @click="verifyKey"
          >
            <span v-if="toolsLoading" class="auth-spinner" aria-hidden="true" />
            {{ toolsLoading ? '验证中…' : '验证连接' }}
          </button>
        </div>
        <p v-if="toolsError" class="form-error" role="alert">{{ toolsError }}</p>
        <div v-else-if="tools.length" class="plain__tools">
          <p class="plain__tools-title">连接成功，可用 {{ tools.length }} 个工具</p>
          <p class="plain__tools-list">{{ tools.map((tool) => tool.name).join(' · ') }}</p>
        </div>
        <p v-if="plaintext.scopes?.length" class="plain__scopes">
          授权范围：{{ plaintext.scopes.join(' · ') }}
        </p>
      </div>

      <template #footer>
        <button type="button" class="btn btn--primary btn--sm" @click="plaintextOpen = false">
          我已保存，关闭
        </button>
      </template>
    </AppModal>

    <!-- 轮换确认 -->
    <AppModal v-model="rotateOpen" title="轮换这个 Key？" size="sm">
      <p class="confirm-text">
        轮换后 <code>{{ rotateTarget?.key_prefix }}…</code> 立即失效，外部 AI 需要换用新 Key。新明文只显示一次。
      </p>
      <p v-if="actionError" class="form-error" role="alert">{{ actionError }}</p>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="acting" @click="rotateOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--primary btn--sm" :disabled="acting" @click="doRotate">
          {{ acting ? '轮换中…' : '确认轮换' }}
        </button>
      </template>
    </AppModal>

    <!-- 吊销确认 -->
    <AppModal v-model="revokeOpen" title="吊销这个 Key？" size="sm">
      <p class="confirm-text">
        吊销后 <code>{{ revokeTarget?.key_prefix }}…</code> 立即失效，使用它的 AI 会收到 43002。此操作不可撤销。
      </p>
      <p v-if="actionError" class="form-error" role="alert">{{ actionError }}</p>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="acting" @click="revokeOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--sm btn--danger" :disabled="acting" @click="doRevoke">
          {{ acting ? '吊销中…' : '确认吊销' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.aiw__stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 26px;
}

.aiw__stat {
  display: flex;
  min-height: 92px;
  flex-direction: column;
  justify-content: space-between;
  border-radius: 18px;
  padding: 16px 18px;
  background: rgba(255, 255, 255, 0.55);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.aiw__stat--link {
  color: inherit;
  transition:
    background var(--dur),
    box-shadow var(--dur);
}

.aiw__stat--link:hover {
  background: #fff;
  box-shadow: inset 0 0 0 1px var(--color-line);
}

.aiw__stat-value {
  display: flex;
  align-items: baseline;
  gap: 2px;
  font-size: 27px;
  font-weight: 650;
  letter-spacing: -0.03em;
  color: var(--color-ink);
}

.aiw__stat-value em {
  font-size: 13px;
  font-style: normal;
  font-weight: 550;
  color: var(--color-ink-3);
}

.aiw__stat-label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.aiw__section {
  margin-bottom: 24px;
  border-radius: 24px;
  padding: 22px;
  background: rgba(255, 255, 255, 0.52);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.aiw__section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.aiw__section-title {
  margin: 0;
  font-size: 17px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.aiw__section-sub {
  margin: 5px 0 0;
  font-size: 12px;
  line-height: 1.65;
  color: var(--color-ink-3);
}

.aiw__count {
  flex: none;
  font-size: 11.5px;
  color: var(--color-ink-3);
}

.aiw__skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.aiw__sk-row {
  height: 96px;
  border-radius: 16px;
  background: var(--color-mist);
}

.aiw__keys {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.keycard {
  border-radius: 18px;
  padding: 16px 18px;
  background: rgba(255, 255, 255, 0.66);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.keycard__top {
  display: flex;
  align-items: center;
  gap: 8px;
}

.keycard__prefix {
  border-radius: 7px;
  padding: 3px 7px;
  background: rgba(19, 26, 21, 0.055);
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--color-ink-2);
}

.keycard__label {
  min-width: 0;
  overflow: hidden;
  font-size: 14.5px;
  font-weight: 650;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.keycard__scopes {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 11px;
}

.scope-chip {
  border-radius: 999px;
  padding: 4px 9px;
  background: rgba(19, 26, 21, 0.04);
  font-size: 11px;
  color: var(--color-ink-2);
}

.scope-chip--muted {
  color: var(--color-ink-3);
}

.keycard__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-top: 12px;
}

.keycard__meta {
  margin: 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

.keycard__actions {
  display: flex;
  flex: none;
  gap: 7px;
}

.keycard__revoke {
  background: #fdf0ee;
  color: var(--color-danger);
}

.keycard__revoke:hover {
  background: var(--color-danger);
  color: #fff;
}

.keycard__revoke:disabled,
.keycard__actions .btn:disabled {
  cursor: not-allowed;
  opacity: 0.4;
}

.aiw__empty-line {
  border-radius: 14px;
  padding: 14px 16px;
  background: rgba(19, 26, 21, 0.03);
  font-size: 12px;
  color: var(--color-ink-3);
}

.aiw__log-pick {
  width: 220px;
  flex: none;
}

.logs {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.log {
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.55);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.log__row {
  display: grid;
  grid-template-columns: 118px minmax(0, 1fr) auto auto 62px;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  cursor: pointer;
  list-style: none;
}

.log__row::-webkit-details-marker {
  display: none;
}

.log__time {
  font-size: 11px;
  color: var(--color-ink-3);
}

.log__tool {
  overflow: hidden;
  font-family: var(--font-mono);
  font-size: 11.5px;
  color: var(--color-ink-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.log__elapsed {
  text-align: right;
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.log__body {
  border-top: 1px solid var(--color-line-soft);
  padding: 10px 12px 12px;
}

.log__meta {
  margin: 0;
  font-size: 11px;
  color: var(--color-ink-3);
}

.log__scope {
  overflow-x: auto;
  margin: 8px 0 0;
  border-radius: 8px;
  padding: 8px 10px;
  background: rgba(19, 26, 21, 0.035);
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--color-ink-2);
}

.steps {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.step {
  display: flex;
  gap: 12px;
  border-radius: 16px;
  padding: 16px;
  background: rgba(255, 255, 255, 0.6);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.step__no {
  font-size: 11px;
  font-weight: 650;
  color: var(--color-lime-deep);
}

.step__body {
  min-width: 0;
}

.step__title {
  margin: 0;
  font-size: 13.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.step__text {
  margin: 5px 0 10px;
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--color-ink-3);
}

.step__text code {
  border-radius: 4px;
  padding: 1px 4px;
  background: rgba(19, 26, 21, 0.06);
  font-family: var(--font-mono);
  font-size: 10.5px;
}

.step__hint {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--color-lime-deep);
}

.step__endpoint {
  overflow: hidden;
  margin: 0;
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--color-ink-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.guide__note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  margin: 14px 0 0;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--color-ink-3);
}

.guide__note a {
  font-weight: 650;
  color: var(--color-ink);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.modal-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.grant {
  border-top: 1px solid var(--color-line-soft);
  padding-top: 14px;
}

.grant__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 8px;
}

.grant__label {
  font-size: 12px;
  font-weight: 650;
  color: var(--color-ink-2);
}

.grant__hint {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.grant__empty {
  margin: 0;
  border-radius: 10px;
  padding: 12px;
  background: rgba(19, 26, 21, 0.03);
  font-size: 12px;
  color: var(--color-ink-3);
}

.grant__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.grant__row {
  display: flex;
  align-items: center;
  gap: 10px;
  border-radius: 10px;
  padding: 8px 10px;
  background: rgba(19, 26, 21, 0.03);
}

.grant__check {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 9px;
  cursor: pointer;
}

.grant__check input {
  width: 15px;
  height: 15px;
  flex: none;
  accent-color: var(--color-lime-deep);
}

.grant__name {
  overflow: hidden;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--color-ink);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.grant__class {
  overflow: hidden;
  font-size: 10.5px;
  color: var(--color-ink-3);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.grant__select {
  width: 142px;
  flex: none;
}

.grant__select :deep(.ui-select__control) {
  min-height: 30px;
  border-radius: 8px;
  background: #fff;
}

.grant__select :deep(.ui-select__button) {
  height: 28px;
  padding: 0 26px 0 8px;
  font-size: 11px;
  color: var(--color-ink-2);
}

.grant__select :deep(.ui-select__chevron) {
  right: 8px;
}

.grant__select :deep(.ui-select__list) {
  min-width: 142px;
}

.grant__select :deep(.ui-select__option) {
  padding: 7px 8px;
  font-size: 11px;
}

.plain {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.plain__warn {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--color-warn-wash);
  color: var(--color-warn);
  font-size: 11.5px;
  line-height: 1.6;
}

.plain__key {
  overflow-x: auto;
  border-radius: 12px;
  padding: 14px;
  background: var(--color-ink);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.6;
  color: var(--color-lime);
  word-break: break-all;
}

.plain__actions {
  display: flex;
  gap: 8px;
}

.plain__tools {
  border-radius: 12px;
  padding: 10px 12px;
  background: var(--color-success-wash);
}

.plain__tools-title {
  margin: 0;
  font-size: 12px;
  font-weight: 650;
  color: var(--color-success);
}

.plain__tools-list {
  margin: 4px 0 0;
  font-family: var(--font-mono);
  font-size: 10.5px;
  line-height: 1.7;
  color: var(--color-ink-2);
  word-break: break-all;
}

.plain__scopes {
  margin: 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--color-ink-3);
  word-break: break-all;
}

.confirm-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--color-ink-2);
}

.confirm-text code {
  border-radius: 4px;
  padding: 1px 5px;
  background: rgba(19, 26, 21, 0.06);
  font-family: var(--font-mono);
  font-size: 11.5px;
}

.form-error {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 0;
  border-radius: 10px;
  padding: 8px 10px;
  background: #fdf0ee;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-danger);
}

.btn--danger {
  background: var(--color-danger);
  color: #fff;
}

.btn--danger:hover {
  background: #a73226;
}

.auth-spinner {
  width: 12px;
  height: 12px;
  border: 1.5px solid currentColor;
  border-right-color: transparent;
  border-radius: 50%;
  animation: aiw-spin 0.7s linear infinite;
}

@keyframes aiw-spin {
  to {
    transform: rotate(360deg);
  }
}

@media (max-width: 900px) {
  .aiw__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .steps {
    grid-template-columns: 1fr;
  }

  .log__row {
    grid-template-columns: minmax(0, 1fr) auto auto;
    grid-template-areas:
      'tool time elapsed'
      'tool status draft';
    row-gap: 4px;
  }

  .log__tool {
    grid-area: tool;
  }

  .log__time {
    grid-area: time;
    text-align: right;
  }

  .log__elapsed {
    grid-area: elapsed;
  }
}

@media (max-width: 620px) {
  .aiw__section {
    border-radius: 18px;
    padding: 16px;
  }

  .aiw__section-head {
    flex-direction: column;
  }

  .aiw__log-pick {
    width: 100%;
  }

  .keycard__foot {
    flex-direction: column;
    align-items: flex-start;
  }

  .keycard__actions {
    width: 100%;
  }

  .keycard__actions .btn {
    flex: 1;
  }

  .plain__actions {
    flex-direction: column;
  }

  .plain__actions .btn {
    width: 100%;
  }

  .grant__row {
    flex-wrap: wrap;
  }

  .grant__select {
    width: 100%;
  }
}
</style>
