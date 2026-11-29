<script setup lang="ts">
// M3「AI 工作台」：教师管理外部 AI 的 Key、查看调用留痕、复制接入指引。
// 明文 Key 只在创建 / 轮换时出现一次，关闭弹层后不再显示，也不写入任何存储。
import { computed, onMounted, reactive, ref, watch } from 'vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseCheckbox from '@/components/ui/BaseCheckbox.vue'
import BaseField from '@/components/ui/BaseField.vue'
import BaseModal from '@/components/ui/BaseModal.vue'
import BaseRadioGroup from '@/components/ui/BaseRadioGroup.vue'
import BaseSelect from '@/components/ui/BaseSelect.vue'
import ConfirmDialog from '@/components/ui/ConfirmDialog.vue'
import EmptyState from '@/components/ui/EmptyState.vue'
import {
  aiKeysApi,
  fetchMcpTools,
  type AiKey,
  type AiKeyLog,
  type AiTool,
} from '@/api/aiKeys'
import { classesApi } from '@/api/classes'
import { isApiError, toUserMessage } from '@/api/client'
import { ERROR_CODE } from '@/utils/constants'
import { formatDate, formatDateTime } from '@/utils/format'
import { CONNECT_DOC_URL, buildConnectPrompt } from '@/utils/connectPrompt'
import { useToast } from '@/composables/useToast'

const toast = useToast()

type GrantLevel = 'none' | 'read' | 'draft'

/** 勾选班级后默认「只读」，起草稿必须显式再选一次（任务包 39 C 段）。 */
const GRANT_LEVELS: Array<{ label: string; value: GrantLevel }> = [
  { label: '只读', value: 'read' },
  { label: '只读 + 起草稿', value: 'draft' },
]

const keys = ref<AiKey[]>([])
const loadingKeys = ref(true)
const keysError = ref('')

const classes = ref<Array<{ id: number; class_name: string }>>([])

const logsKeyId = ref('')
const logs = ref<AiKeyLog[]>([])
const loadingLogs = ref(false)
const logsError = ref('')

const createOpen = ref(false)
const creating = ref(false)
const createError = ref('')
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

const rotateTarget = ref<AiKey | null>(null)
const revokeTarget = ref<AiKey | null>(null)
const acting = ref(false)
const actionError = ref('')

const guideOpen = ref(true)
const promptCopied = ref(false)
const tools = ref<AiTool[]>([])
const toolsKey = ref('')
const toolsLoading = ref(false)
const toolsError = ref('')

const MCP_PUBLIC_URL = computed(() => {
  const configured = import.meta.env.VITE_MCP_PUBLIC_URL as string | undefined
  if (configured) return configured
  const host = typeof window === 'undefined' ? 'localhost' : window.location.hostname
  return `http://${host}:8080/mcp`
})

const activeKeys = computed(() => keys.value.filter((item) => isActive(item)))
const keyOptions = computed(() =>
  keys.value.map((item) => ({
    label: `${item.label}（${item.key_prefix}…）`,
    value: String(item.id),
  })),
)
const classNameById = computed(() => {
  const map: Record<number, string> = {}
  for (const item of classes.value) map[item.id] = item.class_name
  return map
})
const draftGrantCount = computed(
  () => Object.values(form.grants).filter((level) => level === 'draft').length,
)
const canCreate = computed(() => form.label.trim().length > 0)
/** 提交时未勾选任何班级的提示落在权限区，用来点亮自制控件的错误态。 */
const grantInvalid = computed(() => createError.value.includes('班级'))

function isActive(key: AiKey): boolean {
  if (key.status !== 1) return false
  const expires = new Date(key.expires_at).getTime()
  return !Number.isFinite(expires) || expires > Date.now()
}

function keyStatus(key: AiKey): { label: string; tone: 'lime' | 'amber' | 'plain' } {
  if (key.status !== 1) return { label: '已吊销', tone: 'plain' }
  if (!isActive(key)) return { label: '已过期', tone: 'amber' }
  return { label: '有效', tone: 'lime' }
}

/** scope 形如 class:95 或 class:95:draft；标签用班级名而不是原始 scope。 */
function scopeLabels(scopes: string[]): string[] {
  const labels: string[] = []
  for (const scope of scopes ?? []) {
    const matched = /^class:(\d+)(:draft)?$/.exec(scope)
    if (matched) {
      const classId = Number(matched[1])
      const name = classNameById.value[classId] ?? `课程 ${classId}`
      labels.push(`${name} ${matched[2] ? '可起草稿' : '只读'}`)
      continue
    }
    if (scope.startsWith('classes:[')) {
      const ids = scope
        .slice('classes:['.length)
        .replace(']', '')
        .split(',')
        .map((item) => Number(item.trim()))
        .filter((item) => Number.isFinite(item) && item > 0)
      for (const classId of ids) {
        labels.push(`${classNameById.value[classId] ?? `课程 ${classId}`} 只读`)
      }
      continue
    }
    labels.push(scope)
  }
  return labels
}

function isDraftTool(toolName: string): boolean {
  return toolName.startsWith('draft_')
}

function logStatus(status: string): { label: string; tone: 'lime' | 'amber' | 'danger' } {
  if (status === 'ok') return { label: '成功', tone: 'lime' }
  if (status === 'denied') return { label: '拒绝', tone: 'amber' }
  return { label: '失败', tone: 'danger' }
}

function toolParams(tool: AiTool): string {
  const required = new Set(tool.inputSchema?.required ?? [])
  const names = Object.keys(tool.inputSchema?.properties ?? {})
  if (!names.length) return '无参数'
  return names.map((name) => (required.has(name) ? `${name}*` : name)).join('、')
}

async function loadKeys(): Promise<void> {
  loadingKeys.value = true
  keysError.value = ''
  try {
    const result = await aiKeysApi.list()
    keys.value = result.list ?? []
    if (!logsKeyId.value && keys.value.length) logsKeyId.value = String(keys.value[0].id)
  } catch (error) {
    keysError.value = toUserMessage(error)
  } finally {
    loadingKeys.value = false
  }
}

async function loadClasses(): Promise<void> {
  try {
    const result = await classesApi.list({ page: 1, page_size: 50 })
    classes.value = result.list
      .filter((item) => item.status === 1)
      .map((item) => ({ id: item.id, class_name: item.class_name }))
  } catch {
    // 班级列表失败时创建表单保持空态，不影响 Key 列表
  }
}

async function loadLogs(): Promise<void> {
  const keyId = Number(logsKeyId.value)
  if (!Number.isFinite(keyId) || keyId <= 0) {
    logs.value = []
    return
  }
  loadingLogs.value = true
  logsError.value = ''
  try {
    const result = await aiKeysApi.logs(keyId)
    logs.value = result.list ?? []
  } catch (error) {
    logsError.value = toUserMessage(error)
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

function setGrant(classId: number, checked: boolean): void {
  form.grants[classId] = checked ? 'read' : 'none'
  if (checked && grantInvalid.value) createError.value = ''
}

function setGrantLevel(classId: number, value: string | number): void {
  form.grants[classId] = value === 'draft' ? 'draft' : 'read'
}

async function submitCreate(): Promise<void> {
  if (!canCreate.value || creating.value) return
  const grants = classes.value
    .filter((item) => (form.grants[item.id] ?? 'none') !== 'none')
    .map((item) => ({
      class_id: item.id,
      allow_draft: form.grants[item.id] === 'draft',
    }))
  if (!grants.length) {
    createError.value = '请至少勾选一个班级'
    return
  }
  creating.value = true
  createError.value = ''
  try {
    const result = await aiKeysApi.create({ label: form.label.trim(), grants })
    createOpen.value = false
    plaintext.value = {
      key: result.key,
      prefix: result.key_prefix,
      scopes: result.scopes,
      title: 'Key 已创建',
    }
    // 新建的明文仅留在内存里，供本次会话拉取 tools/list。
    toolsKey.value = result.key
    await loadKeys()
    logsKeyId.value = String(result.id)
    toast.success('Key 已创建，请立即保存明文')
  } catch (error) {
    if (isApiError(error) && error.code === ERROR_CODE.RATE_LIMITED) {
      createError.value = '最多只能同时保留 5 个有效 Key，请先吊销不用的 Key'
    } else {
      createError.value = toUserMessage(error)
    }
  } finally {
    creating.value = false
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
    toolsKey.value = result.key
    await loadKeys()
    toast.success('已轮换，旧 Key 立即失效')
  } catch (error) {
    actionError.value = toUserMessage(error)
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
  } catch (error) {
    actionError.value = toUserMessage(error)
  } finally {
    acting.value = false
  }
}

async function copyText(value: string, label: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(value)
    toast.success(`${label}已复制`)
  } catch {
    toast.error('复制失败，请手动选择文本')
  }
}

/** 与 connect.html 顶部按钮同源：提示词只含 host 与占位符，不含真实 Key。 */
async function copyConnectPrompt(): Promise<void> {
  const host = typeof window === 'undefined' ? 'localhost' : window.location.hostname
  try {
    await navigator.clipboard.writeText(buildConnectPrompt(host))
    promptCopied.value = true
    toast.success('提示词已复制')
  } catch {
    toast.error('复制失败，请手动选择文本')
  }
}

function closePlaintext(): void {
  plaintext.value = null
  if (guideOpen.value && toolsKey.value) void loadTools()
}

async function loadTools(): Promise<void> {
  if (!toolsKey.value.trim()) {
    toolsError.value = '请填写一个有效 Key 后再拉取'
    return
  }
  toolsLoading.value = true
  toolsError.value = ''
  try {
    tools.value = await fetchMcpTools(toolsKey.value)
  } catch (error) {
    toolsError.value = error instanceof Error ? error.message : '工具清单拉取失败'
  } finally {
    toolsLoading.value = false
  }
}

watch(logsKeyId, () => {
  void loadLogs()
})

onMounted(async () => {
  await Promise.all([loadKeys(), loadClasses()])
  if (logsKeyId.value) await loadLogs()
})
</script>

<template>
  <header class="page-head">
    <div class="page-head__main">
      <p class="page-head__crumb">管理 · AI 工作台</p>
      <h1>AI 工作台</h1>
      <p class="page-head__lede">
        外部 AI 只能读取你授权的课程，或创建需要你在「AI 待办」确认的草稿；它永远不能直接写入。
      </p>
    </div>
    <div class="page-head__actions">
      <BaseButton variant="primary" @click="openCreate">创建 Key</BaseButton>
    </div>
  </header>

  <p v-if="keysError" class="notice notice--danger">{{ keysError }}</p>

  <section class="card">
    <header class="card__head">
      <h2>我的 Key</h2>
      <span class="card__meta">{{ activeKeys.length }}/5 个有效</span>
    </header>

    <p v-if="loadingKeys" class="loading-line">正在读取 Key…</p>
    <EmptyState
      v-else-if="keys.length === 0"
      title="还没有 AI Key"
      description="创建后，外部 AI 只能读取你勾选的课程，或创建需要你确认的草稿"
      action-label="创建 Key"
      @action="openCreate"
    />
    <div v-else class="ai-keys">
      <article v-for="key in keys" :key="key.id" class="ai-key">
        <div class="ai-key__main">
          <div class="ai-key__title">
            <code>{{ key.key_prefix }}…</code>
            <strong>{{ key.label }}</strong>
            <BaseBadge :tone="keyStatus(key).tone">{{ keyStatus(key).label }}</BaseBadge>
          </div>
          <div class="ai-key__scopes">
            <BaseBadge v-for="label in scopeLabels(key.scopes)" :key="label" tone="plain">
              {{ label }}
            </BaseBadge>
          </div>
          <p class="ai-key__meta">
            最后使用：{{ formatDateTime(key.last_used_at) }} · 到期：{{ formatDate(key.expires_at) }}
          </p>
        </div>
        <div class="ai-key__actions">
          <BaseButton size="sm" :disabled="!isActive(key)" @click="askRotate(key)">轮换</BaseButton>
          <BaseButton size="sm" variant="danger" :disabled="!isActive(key)" @click="askRevoke(key)">
            吊销
          </BaseButton>
        </div>
      </article>
    </div>
  </section>

  <section class="card">
    <header class="card__head">
      <h2>调用记录</h2>
      <div class="ai-logs__pick">
        <BaseSelect
          v-model="logsKeyId"
          :options="keyOptions"
          placeholder="选择 Key"
          aria-label="选择要查看的 Key"
        />
      </div>
    </header>

    <p v-if="!keyOptions.length" class="small tertiary">创建 Key 后，外部 AI 的每次调用都会记录在这里。</p>
    <template v-else>
      <p v-if="loadingLogs" class="loading-line">正在读取调用记录…</p>
      <p v-else-if="logsError" class="notice notice--danger">{{ logsError }}</p>
      <p v-else-if="logs.length === 0" class="small tertiary">
        暂无调用记录。外部 AI 每次调用都会留痕，审计写入失败时调用会直接失败。
      </p>
      <div v-else class="ai-logs">
        <details v-for="log in logs" :key="log.id" class="ai-log">
          <summary class="ai-log__row">
            <span class="ai-log__time">{{ formatDateTime(log.created_at) }}</span>
            <code class="ai-log__tool">{{ log.tool_name }}</code>
            <BaseBadge :tone="logStatus(log.status).tone">{{ logStatus(log.status).label }}</BaseBadge>
            <BaseBadge v-if="isDraftTool(log.tool_name)" tone="amber">草稿类</BaseBadge>
            <span class="ai-log__elapsed">{{ log.elapsed_ms != null ? `${log.elapsed_ms} ms` : '—' }}</span>
          </summary>
          <div class="ai-log__body">
            <p class="small tertiary">
              入口：{{ log.entry }} · 确认：{{ log.confirm_result || 'none' }} · 降级：{{ log.degraded ? '是' : '否' }}
              <template v-if="log.error_code"> · 错误码：{{ log.error_code }}</template>
            </p>
            <pre v-if="log.scope_snapshot" class="ai-log__scope">{{ log.scope_snapshot }}</pre>
            <p v-else class="small tertiary">暂无 scope_snapshot</p>
          </div>
        </details>
      </div>
    </template>
  </section>

  <section class="card">
    <header class="card__head">
      <h2>接入指引</h2>
      <button class="card__link" type="button" :aria-expanded="guideOpen" @click="guideOpen = !guideOpen">
        {{ guideOpen ? '收起' : '展开' }}
      </button>
    </header>

    <div v-if="guideOpen" class="ai-stack">
      <!-- 默认视图只讲老师三步，不出现端点/认证头等术语。 -->
      <div class="ai-teacher">
        <div class="ai-teacher__step">
          <span class="ai-teacher__no">1</span>
          <div class="ai-teacher__body">
            <strong>创建 Key</strong>
            <p>选择允许 AI 访问的班级；需要它帮你出题或组卷时，选「只读 + 起草稿」。</p>
            <BaseButton size="sm" @click="openCreate">创建 Key</BaseButton>
          </div>
        </div>
        <div class="ai-teacher__step">
          <span class="ai-teacher__no">2</span>
          <div class="ai-teacher__body">
            <strong>复制提示词</strong>
            <p>粘贴给 AI 之前，把 Key 填进提示词中的 <code>&lt;你的 Key&gt;</code> 处。</p>
            <BaseButton variant="primary" @click="copyConnectPrompt">复制接入提示词</BaseButton>
            <p v-if="promptCopied" class="ai-teacher__hint" role="status">
              已复制。请把 Key 粘贴到提示词中的 &lt;你的 Key&gt; 处。
            </p>
          </div>
        </div>
        <div class="ai-teacher__step">
          <span class="ai-teacher__no">3</span>
          <div class="ai-teacher__body">
            <strong>粘贴给你的 AI</strong>
            <p>发到 Claude、Cursor、Cline 或任意 AI 对话框，问一句班级情况即可验证。</p>
            <svg class="ai-teacher__art" viewBox="0 0 220 64" role="img" aria-label="把提示词粘贴到 AI 对话框">
              <rect x="1" y="8" width="86" height="48" rx="8" fill="var(--lime-soft)" stroke="var(--lime-line)" />
              <text x="44" y="30" text-anchor="middle" font-size="9" fill="#47690a">你的提示词</text>
              <text x="44" y="44" text-anchor="middle" font-size="8" fill="#6b7280">含 Key 占位</text>
              <path d="M92 32h26" stroke="#9aa1ac" stroke-width="1.4" stroke-dasharray="3 3" />
              <path d="M120 32l-6-4v8z" fill="#9aa1ac" />
              <rect x="124" y="8" width="94" height="48" rx="8" fill="#fff" stroke="var(--line)" />
              <text x="171" y="30" text-anchor="middle" font-size="9" fill="#151a20">AI 对话框</text>
              <text x="171" y="44" text-anchor="middle" font-size="8" fill="#6b7280">粘贴并发送</text>
            </svg>
          </div>
        </div>
      </div>

      <div class="ai-guide__open">
        <a class="btn btn--sm" :href="CONNECT_DOC_URL + '#接入步骤'" target="_blank" rel="noopener">
          打开完整文档 ↗
        </a>
        <span class="small tertiary">含图文教程、客户端配置与常见问题。</span>
      </div>

      <!-- 技术细节默认折叠。 -->
      <details class="ai-tech">
        <summary>我是技术人员 / 需要手动配置</summary>
        <div class="ai-stack">
          <div class="ai-guide__row">
            <span class="ai-guide__label">MCP 地址</span>
            <code class="ai-guide__value">{{ MCP_PUBLIC_URL }}</code>
            <BaseButton size="sm" @click="copyText(MCP_PUBLIC_URL, 'MCP 地址')">复制</BaseButton>
          </div>
          <div class="ai-guide__row">
            <span class="ai-guide__label">请求头</span>
            <code class="ai-guide__value">X-API-Key: sk_sl_…</code>
            <BaseButton size="sm" @click="copyText('X-API-Key', '请求头名')">复制</BaseButton>
          </div>

          <pre class="ai-guide__code">{"jsonrpc":"2.0","id":1,"method":"tools/list"}</pre>

          <div class="ai-guide__tools">
            <div class="ai-guide__tools-head">
              <span class="ai-guide__label">工具清单（来自 tools/list）</span>
              <BaseButton size="sm" :loading="toolsLoading" @click="loadTools">拉取</BaseButton>
            </div>
            <input
              v-model="toolsKey"
              class="input"
              type="password"
              autocomplete="off"
              placeholder="填入一个有效 Key 以拉取工具清单（仅本次会话使用，不保存）"
              aria-label="用于拉取工具清单的 Key"
            />
            <p v-if="toolsError" class="form-error" role="alert">{{ toolsError }}</p>
            <div v-if="tools.length" class="ai-tools">
              <div v-for="tool in tools" :key="tool.name" class="ai-tool">
                <div class="ai-tool__head">
                  <code>{{ tool.name }}</code>
                  <span>{{ tool.description }}</span>
                </div>
                <p class="small tertiary">参数：{{ toolParams(tool) }}</p>
              </div>
            </div>
            <p v-else-if="!toolsError" class="small tertiary">
              填入 Key 后点「拉取」；清单由服务端动态返回。
            </p>
          </div>

          <a :href="CONNECT_DOC_URL + '#客户端配置'" target="_blank" rel="noopener" class="small">
            完整客户端配置（Claude Desktop / Cursor / Cline / curl）↗
          </a>
        </div>
      </details>
    </div>
  </section>

  <!-- 创建 Key -->
  <BaseModal
    :open="createOpen"
    title="创建 AI Key"
    description="按班级授权。外部 AI 只能读取授权班级，勾选「只读 + 起草稿」才能提议写操作，且仍需你在 AI 待办确认。"
    :close-on-mask="!creating"
    @close="createOpen = false"
  >
    <div class="ai-stack">
      <BaseField label="备注" required hint="用于区分用途，例如「Claude Desktop 只读」">
        <input v-model="form.label" class="input" type="text" maxlength="64" placeholder="Key 备注" />
      </BaseField>

      <div class="ai-grants" role="group" aria-label="班级权限">
        <p class="ai-grants__title">班级权限</p>
        <p v-if="classes.length === 0" class="small tertiary">暂无可授权班级</p>
        <div v-for="item in classes" :key="item.id" class="ai-grant">
          <BaseCheckbox
            :model-value="(form.grants[item.id] ?? 'none') !== 'none'"
            :invalid="grantInvalid"
            :aria-label="`授权 ${item.class_name}`"
            @update:model-value="(checked) => setGrant(item.id, checked)"
          >
            {{ item.class_name }}
          </BaseCheckbox>
          <BaseRadioGroup
            :model-value="form.grants[item.id] ?? 'none'"
            :options="GRANT_LEVELS"
            size="sm"
            :aria-label="`${item.class_name} 的权限级别`"
            :invalid="grantInvalid"
            :disabled="(form.grants[item.id] ?? 'none') === 'none'"
            @update:model-value="(value) => setGrantLevel(item.id, value)"
          />
        </div>
        <p class="small tertiary">
          已选 {{ Object.values(form.grants).filter((level) => level !== 'none').length }} 个班级，其中
          {{ draftGrantCount }} 个可起草稿。
        </p>
      </div>

      <p v-if="createError" class="form-error" role="alert">{{ createError }}</p>
    </div>
    <template #footer>
      <BaseButton :disabled="creating" @click="createOpen = false">取消</BaseButton>
      <BaseButton variant="primary" :loading="creating" :disabled="!canCreate" @click="submitCreate">
        创建
      </BaseButton>
    </template>
  </BaseModal>

  <!-- 明文只显示一次 -->
  <BaseModal
    :open="Boolean(plaintext)"
    :title="plaintext?.title ?? 'Key'"
    description="明文只显示这一次，关闭后无法再次查看。"
    hide-close
    :close-on-mask="false"
    @close="closePlaintext"
  >
    <div class="ai-stack">
      <p class="notice notice--warn">请立即复制并保存到 MCP 客户端配置中，平台不会保存明文。</p>
      <div class="ai-secret">
        <code>{{ plaintext?.key }}</code>
        <BaseButton size="sm" @click="plaintext && copyText(plaintext.key, 'Key')">复制</BaseButton>
      </div>
      <p v-if="plaintext?.scopes?.length" class="small tertiary">
        权限：{{ scopeLabels(plaintext.scopes).join(' · ') }}
      </p>
    </div>
    <template #footer>
      <BaseButton size="sm" @click="copyConnectPrompt">复制接入提示词</BaseButton>
      <a class="btn btn--sm" :href="CONNECT_DOC_URL" target="_blank" rel="noopener">打开文档 ↗</a>
      <BaseButton variant="primary" @click="closePlaintext">我已保存，关闭后不再显示</BaseButton>
    </template>
  </BaseModal>

  <ConfirmDialog
    :open="Boolean(rotateTarget)"
    title="确认轮换 Key？"
    :target="rotateTarget ? `${rotateTarget.label}（${rotateTarget.key_prefix}…）` : ''"
    message="轮换后旧 Key 立即失效，所有外部接入需要替换为新 Key；新明文只显示一次。"
    confirm-label="确认轮换"
    tone="danger"
    :loading="acting"
    :error="actionError"
    @cancel="rotateTarget = null"
    @confirm="doRotate"
  />

  <ConfirmDialog
    :open="Boolean(revokeTarget)"
    title="确认吊销 Key？"
    :target="revokeTarget ? `${revokeTarget.label}（${revokeTarget.key_prefix}…）` : ''"
    message="吊销后该 Key 立即失效且不可恢复，外部 AI 的接入会中断。"
    confirm-label="确认吊销"
    tone="danger"
    :loading="acting"
    :error="actionError"
    @cancel="revokeTarget = null"
    @confirm="doRevoke"
  />
</template>

<style scoped>
.ai-keys {
  display: flex;
  flex-direction: column;
  margin-top: 6px;
}

.ai-key {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 13px 2px;
  border-top: 1px solid var(--line-soft);
}

.ai-key:first-child {
  border-top: 0;
}

.ai-key__main {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.ai-key__title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.ai-key__title code {
  color: var(--text-3);
  font-size: 12px;
}

.ai-key__title strong {
  font-size: 13.5px;
}

.ai-key__scopes {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.ai-key__meta {
  color: var(--text-3);
  font-size: 11.5px;
}

.ai-key__actions {
  display: flex;
  flex: 0 0 auto;
  gap: 8px;
}

.ai-logs__pick {
  min-width: 220px;
}

.ai-logs {
  display: flex;
  flex-direction: column;
  margin-top: 6px;
}

.ai-log {
  border-top: 1px solid var(--line-soft);
}

.ai-log:first-child {
  border-top: 0;
}

.ai-log__row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding: 11px 2px;
  font-size: 12.5px;
  cursor: pointer;
  list-style: none;
}

.ai-log__row::-webkit-details-marker {
  display: none;
}

.ai-log__time {
  color: var(--text-3);
  font-size: 11.5px;
}

.ai-log__tool {
  font-size: 12.5px;
  color: var(--text);
}

.ai-log__elapsed {
  margin-left: auto;
  color: var(--text-3);
  font-size: 11.5px;
}

.ai-log__body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 0 2px 12px;
}

.ai-log__scope {
  max-height: 180px;
  padding: 9px 10px;
  overflow: auto;
  border: 1px solid var(--line-soft);
  border-radius: 10px;
  background: var(--surface-alt);
  font-size: 11.5px;
  line-height: 1.55;
  white-space: pre-wrap;
  word-break: break-all;
}

.ai-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}

.ai-grants {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ai-grants__title {
  font-size: 12.5px;
  font-weight: 600;
}

.ai-grant {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 9px 10px;
  border: 1px solid var(--line-soft);
  border-radius: 10px;
  background: var(--surface-alt);
  font-size: 12.5px;
}

.ai-grant > .checkbox {
  flex: 1 1 150px;
  font-weight: 500;
}

.ai-secret {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface-sunken);
}

.ai-secret code {
  flex: 1;
  min-width: 0;
  overflow-x: auto;
  font-size: 12.5px;
  white-space: nowrap;
}

.ai-guide__row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.ai-guide__open {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

/* 老师三步走：默认视图，不承载技术字段。 */
.ai-teacher {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ai-teacher__step {
  display: flex;
  gap: 12px;
  padding: 13px 14px;
  border: 1px solid var(--line-soft);
  border-radius: 12px;
  background: var(--surface-alt);
}

.ai-teacher__no {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--lime-wash);
  color: var(--lime-text);
  font-size: 12px;
  font-weight: 600;
}

.ai-teacher__body {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.ai-teacher__body strong {
  font-size: 13.5px;
}

.ai-teacher__body p {
  margin: 0;
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.ai-teacher__body > .btn {
  align-self: flex-start;
}

.ai-teacher__hint {
  color: var(--lime-text) !important;
}

.ai-teacher__art {
  width: 220px;
  max-width: 100%;
  height: auto;
}

.ai-tech {
  border: 1px solid var(--line-soft);
  border-radius: 12px;
  background: var(--surface-alt);
}

.ai-tech > summary {
  padding: 11px 13px;
  color: var(--muted);
  font-size: 12.5px;
  cursor: pointer;
}

.ai-tech[open] > summary {
  border-bottom: 1px solid var(--line-soft);
}

.ai-tech .ai-stack {
  padding: 12px 13px 14px;
}

.ai-guide__label {
  color: var(--muted);
  font-size: 12.5px;
}

.ai-guide__value {
  flex: 1;
  min-width: 160px;
  padding: 7px 10px;
  border: 1px solid var(--line-soft);
  border-radius: 8px;
  background: var(--surface-alt);
  font-size: 12.5px;
  word-break: break-all;
}

.ai-guide__code {
  padding: 10px 12px;
  border: 1px solid var(--line-soft);
  border-radius: 10px;
  background: var(--surface-alt);
  font-size: 12px;
  overflow-x: auto;
}

.ai-guide__tools {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ai-guide__tools-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.ai-tools {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ai-tool {
  padding: 9px 10px;
  border: 1px solid var(--line-soft);
  border-radius: 10px;
  background: var(--surface-alt);
}

.ai-tool__head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12.5px;
  line-height: 1.5;
}

.ai-tool__head code {
  flex: 0 0 auto;
  color: var(--lime-text);
}

.ai-tool__head span {
  color: var(--muted);
}

@media (max-width: 640px) {
  .ai-key {
    flex-direction: column;
  }

  .ai-key__actions {
    width: 100%;
  }

  .ai-logs__pick {
    width: 100%;
    min-width: 0;
  }
}
</style>
