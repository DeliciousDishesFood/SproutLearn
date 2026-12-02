<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import { botApi, classesApi, workbenchApi } from '@/api'
import type {
  BotConfig,
  BotConfigUpdatePayload,
  BotGroupCodeResult,
  BotTestResult,
  XpConfigItem,
} from '@/api/types'
import { teacherErrorMessage, useTeacherClass } from '@/composables/useTeacherClass'
import { formatDateTime } from '@/lib/format'
import { copyText } from '@/utils/clipboard'
import { toast } from '@/composables/useToast'

const route = useRoute()
const classId = computed(() => Number(route.params.classId))
const { detail, loadingClass, classError, className, archived, classPath, loadClass } =
  useTeacherClass(classId)

const invite = ref('')
const inviteLoading = ref(false)
const copying = ref(false)

const bot = ref<BotConfig | null>(null)
const botError = ref('')
const botDraft = ref<BotConfigUpdatePayload | null>(null)
const botSaving = ref(false)
const botSaveError = ref('')
const botTesting = ref(false)
const botTest = ref<BotTestResult | null>(null)
const botTestElapsed = ref<number | null>(null)
const botTestError = ref<{ message: string; code?: number } | null>(null)
const groupCode = ref<BotGroupCodeResult | null>(null)
const groupLoading = ref(false)
const groupError = ref('')
const groupCopying = ref(false)
let groupRequestedAt = 0

const xpItems = ref<XpConfigItem[]>([])
const xpDraft = ref<Record<string, boolean>>({})
const xpLoading = ref(false)
const xpSaving = ref(false)
const xpError = ref('')

const resetOpen = ref(false)
const resetting = ref(false)
const resetError = ref('')

const xpChanged = computed(() =>
  xpItems.value.some((item) => xpDraft.value[item.code] !== item.enabled),
)
const botStatus = computed(() => {
  if (!bot.value) return '—'
  if (!bot.value.enabled) return '未开启'
  if (bot.value.last_check_status === 'ok') return '连接正常'
  if (bot.value.last_check_status === 'failed') return '连接失败'
  return '已开启，未测试'
})
const gatewayLabel = computed(() => {
  const status = bot.value?.gateway_status?.status
  if (status === 'ready') return '网关在线'
  if (status === 'connecting') return '网关连接中'
  if (status === 'disconnected') return '网关离线'
  return '网关状态未知'
})

const chatModeOptions = [
  { value: 'strict', label: '严格 · 只答固定帮助' },
  { value: 'balanced', label: '平衡 · 优先班级资料' },
  { value: 'free', label: '自由 · 不检索班级资料' },
]

const botDraftChanged = computed(() => {
  const current = bot.value
  const draft = botDraft.value
  if (!current || !draft) return false
  return (
    current.enabled !== draft.enabled ||
    current.binding_enabled !== draft.binding_enabled ||
    current.notify_assignment !== draft.notify_assignment ||
    current.notify_due_soon !== draft.notify_due_soon ||
    current.mention_missing !== draft.mention_missing ||
    current.allow_query_assignments !== draft.allow_query_assignments ||
    current.allow_query_scores !== draft.allow_query_scores ||
    current.bot_chat_enabled !== draft.bot_chat_enabled ||
    current.bot_chat_mode !== draft.bot_chat_mode ||
    current.bot_chat_max_chars !== draft.bot_chat_max_chars
  )
})

const groupTail = computed(() => {
  const value = bot.value?.group_openid
  if (!value) return ''
  return value.slice(-6)
})

const lastCheckLabel = computed(() => {
  const status = bot.value?.last_check_status
  if (status === 'ok') return '成功'
  if (status === 'failed') return '失败'
  return '未测试'
})

const botTestTone = computed(() => {
  if (botTestError.value) return 'is-failed'
  if (!botTest.value) return ''
  return botTest.value.ok ? 'is-ok' : 'is-failed'
})

function messageOf(cause: unknown, fallback: string): string {
  return teacherErrorMessage(cause, fallback)
}

async function loadInvite(): Promise<void> {
  inviteLoading.value = true
  try {
    const result = await classesApi.inviteCode(classId.value)
    invite.value = result.invite_code
  } catch {
    invite.value = ''
  } finally {
    inviteLoading.value = false
  }
}

async function loadBot(): Promise<void> {
  botError.value = ''
  try {
    applyBot(await botApi.get(classId.value))
  } catch (cause) {
    bot.value = null
    botDraft.value = null
    botError.value = messageOf(cause, '机器人配置加载失败')
  }
}

function applyBot(config: BotConfig): void {
  bot.value = config
  botDraft.value = draftFrom(config)
}

function draftFrom(config: BotConfig): BotConfigUpdatePayload {
  const mode = config.bot_chat_mode
  return {
    enabled: config.enabled,
    binding_enabled: config.binding_enabled,
    notify_assignment: config.notify_assignment,
    notify_due_soon: config.notify_due_soon,
    mention_missing: config.mention_missing,
    allow_query_assignments: config.allow_query_assignments,
    allow_query_scores: config.allow_query_scores,
    bot_chat_mode: mode === 'strict' || mode === 'free' ? mode : 'balanced',
    bot_chat_enabled: config.bot_chat_enabled,
    bot_chat_max_chars: config.bot_chat_max_chars || 1200,
  }
}

function setChatMode(value: string | number): void {
  if (!botDraft.value) return
  if (value === 'strict' || value === 'balanced' || value === 'free') {
    botDraft.value.bot_chat_mode = value
  }
}

/** 空值或非数字回落到默认 1200；数值越界钳制到 100–2000。 */
function clampChatChars(): void {
  const draft = botDraft.value
  if (!draft) return
  const raw = draft.bot_chat_max_chars
  const value = Number(raw)
  const empty = String(raw ?? '').trim() === ''
  const next = empty || !Number.isFinite(value) ? 1200 : Math.min(2000, Math.max(100, Math.round(value)))
  if (next !== raw) {
    draft.bot_chat_max_chars = next
    toast.warning(`单条回复字数需在 100–2000 之间，已调整为 ${next}`)
  }
}

async function saveBot(): Promise<void> {
  if (!bot.value || !botDraft.value || botSaving.value) return
  clampChatChars()
  if (!botDraftChanged.value) return
  botSaving.value = true
  botSaveError.value = ''
  try {
    const saved = await botApi.update(classId.value, { ...botDraft.value })
    bot.value = {
      ...saved,
      gateway_status: saved.gateway_status ?? bot.value.gateway_status,
    }
    botDraft.value = draftFrom(bot.value)
    toast.success('机器人设置已保存')
  } catch (cause) {
    botSaveError.value = messageOf(cause, '机器人设置保存失败')
  } finally {
    botSaving.value = false
  }
}

async function testBot(): Promise<void> {
  if (botTesting.value) return
  botTesting.value = true
  botTestError.value = null
  botTest.value = null
  botTestElapsed.value = null
  const started = performance.now()
  try {
    const result = await botApi.test(classId.value)
    botTestElapsed.value = Math.max(1, Math.round(performance.now() - started))
    botTest.value = result
    if (bot.value) {
      bot.value.last_check_at = result.last_check_at
      bot.value.last_check_status = result.last_check_status
      if (result.gateway_status) bot.value.gateway_status = result.gateway_status
    }
  } catch (cause) {
    const code = (cause as { code?: number })?.code
    botTestError.value = {
      message: messageOf(cause, '连通性测试失败'),
      ...(code !== undefined ? { code } : {}),
    }
  } finally {
    botTesting.value = false
  }
}

async function generateGroupBindCode(): Promise<void> {
  if (groupLoading.value) return
  if (Date.now() - groupRequestedAt < 1500) return
  groupRequestedAt = Date.now()
  groupLoading.value = true
  groupError.value = ''
  try {
    groupCode.value = await botApi.groupBindCode(classId.value)
  } catch (cause) {
    groupCode.value = null
    groupError.value = messageOf(cause, '群绑定码生成失败')
  } finally {
    groupLoading.value = false
  }
}

async function copyGroupCode(): Promise<void> {
  if (!groupCode.value?.code || groupCopying.value) return
  groupCopying.value = true
  try {
    if (await copyText(groupCode.value.code)) {
      toast.success('群绑定码已复制')
    } else {
      toast.error('复制失败，请手动选择绑定码')
    }
  } finally {
    groupCopying.value = false
  }
}

async function loadXp(): Promise<void> {
  xpLoading.value = true
  xpError.value = ''
  try {
    const result = await workbenchApi.xpConfig(classId.value)
    xpItems.value = result.items ?? []
    xpDraft.value = Object.fromEntries(xpItems.value.map((item) => [item.code, item.enabled]))
  } catch (cause) {
    xpItems.value = []
    xpError.value = messageOf(cause, '经验规则加载失败')
  } finally {
    xpLoading.value = false
  }
}

async function copyInvite(): Promise<void> {
  if (!invite.value) return
  copying.value = true
  try {
    if (await copyText(invite.value)) {
      toast.success('邀请码已复制')
    } else {
      toast.error('复制失败，请手动选择文本')
    }
  } finally {
    copying.value = false
  }
}

async function saveXp(): Promise<void> {
  if (xpSaving.value || !xpChanged.value) return
  xpSaving.value = true
  xpError.value = ''
  try {
    const items = xpItems.value.map((item) => ({
      code: item.code,
      enabled: Boolean(xpDraft.value[item.code]),
    }))
    const result = await workbenchApi.updateXpConfig(classId.value, items)
    xpItems.value = result.items ?? xpItems.value
    xpDraft.value = Object.fromEntries(xpItems.value.map((item) => [item.code, item.enabled]))
    toast.success('经验规则已保存')
  } catch (cause) {
    xpError.value = messageOf(cause, '经验规则保存失败')
  } finally {
    xpSaving.value = false
  }
}

async function resetInvite(): Promise<void> {
  if (resetting.value) return
  resetting.value = true
  resetError.value = ''
  try {
    const result = await classesApi.resetInviteCode(classId.value)
    invite.value = result.invite_code
    resetOpen.value = false
    toast.success('邀请码已重置，旧二维码立即失效')
  } catch (cause) {
    resetError.value = messageOf(cause, '邀请码重置失败')
  } finally {
    resetting.value = false
  }
}

onMounted(async () => {
  const ok = await loadClass()
  if (!ok) return
  await Promise.all([loadInvite(), loadBot(), loadXp()])
})
</script>

<template>
  <div class="page page-narrow settings">
    <nav class="crumb reveal" aria-label="面包屑">
      <RouterLink to="/teacher/classes">我的班级</RouterLink>
      <span class="crumb__sep">/</span>
      <RouterLink :to="classPath">{{ className }}</RouterLink>
      <span class="crumb__sep">/</span>
      <span>设置</span>
    </nav>

    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">CLASS SETTINGS · 班级设置</p>
        <h1 class="page-title">邀请、机器人和成长规则。</h1>
        <p class="page-sub">这里只放会影响整个班级的设置；学生名单和试卷在班级详情里管理。</p>
      </div>
      <div class="page-actions">
        <RouterLink :to="classPath" class="btn btn--ghost btn--sm">
          返回班级
          <Icon name="arrowUpRight" :size="13" />
        </RouterLink>
      </div>
    </header>

    <div v-if="loadingClass" class="settings__loading" aria-label="班级设置加载中">
      <span class="sk-line" style="width: 30%; height: 18px" />
      <span class="settings__sk" />
      <span class="settings__sk" />
    </div>

    <div v-else-if="classError" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">班级设置没有加载出来</p>
      <p class="state-card__sub">{{ classError }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="loadClass">
        <Icon name="refresh" :size="14" />重新加载
      </button>
    </div>

    <template v-else-if="detail">
      <div v-if="archived" class="archived-banner reveal" role="status">
        <Icon name="alert" :size="15" />
        <span>这个班级已归档，邀请码与机器人停止使用；恢复班级后才能继续修改设置。</span>
        <RouterLink :to="classPath">去恢复班级</RouterLink>
      </div>

      <section class="panel reveal" style="--i: 1" aria-labelledby="facts-title">
        <div class="panel__head">
          <h2 id="facts-title" class="panel__title">班级概览</h2>
          <span class="tone" :class="archived ? 'tone--plain' : 'tone--lime'">
            {{ archived ? '已归档' : '进行中' }}
          </span>
        </div>
        <dl class="facts">
          <div>
            <dt>课程</dt>
            <dd>{{ detail.course_name || '—' }}</dd>
          </div>
          <div>
            <dt>班级</dt>
            <dd>{{ detail.class_name }}</dd>
          </div>
          <div>
            <dt>班级码</dt>
            <dd class="mono">{{ detail.class_code }}</dd>
          </div>
          <div>
            <dt>学生</dt>
            <dd>{{ detail.student_count ?? '—' }} 人</dd>
          </div>
          <div>
            <dt>知识库文档</dt>
            <dd>{{ detail.doc_count ?? '—' }} 份</dd>
          </div>
          <div>
            <dt>试卷</dt>
            <dd>{{ detail.paper_count ?? '—' }} 份</dd>
          </div>
          <div>
            <dt>创建时间</dt>
            <dd>{{ formatDateTime(detail.created_at) }}</dd>
          </div>
        </dl>
      </section>

      <section class="panel reveal" style="--i: 2" aria-labelledby="invite-title">
        <div class="panel__head">
          <div>
            <h2 id="invite-title" class="panel__title">邀请码</h2>
            <p class="panel__sub">学生用这 6 位码加入班级；二维码与通知里的入班链接也会用它。</p>
          </div>
        </div>

        <div class="invite">
          <p class="invite__code mono">{{ inviteLoading ? '读取中…' : invite || '—' }}</p>
          <div class="invite__actions">
            <button type="button" class="btn btn--ghost btn--sm" :disabled="!invite || copying" @click="copyInvite">
              <Icon name="copy" :size="13" />
              复制邀请码
            </button>
            <button
              type="button"
              class="btn btn--sm invite__reset"
              :disabled="archived"
              @click="resetOpen = true"
            >
              重置邀请码
            </button>
          </div>
        </div>
        <p class="panel__note">
          <Icon name="info" :size="13" />
          重置后旧邀请码和旧二维码立即失效；已入班的学生不受影响。
        </p>
      </section>

      <section class="panel reveal" style="--i: 3" aria-labelledby="bot-title">
        <div class="panel__head">
          <div>
            <h2 id="bot-title" class="panel__title">QQ 机器人</h2>
            <p class="panel__sub">AppID 与 Secret 由服务器环境变量管理；这里只调整开关、对话模式与群绑定。</p>
          </div>
          <span class="tone tone--plain">{{ gatewayLabel }}</span>
        </div>

        <p v-if="botError" class="panel__error" role="alert">{{ botError }}</p>
        <div v-else-if="!bot || !botDraft" class="settings__loading">
          <span class="sk-line" style="width: 100%" />
          <span class="sk-line" style="width: 76%" />
        </div>
        <template v-else>
          <!-- 只读凭证：不提供任何输入框，Secret 不回传 -->
          <div class="bot-cred" aria-label="机器人凭证（只读）">
            <div class="bot-cred__row">
              <span class="bot-cred__label">AppID</span>
              <code class="bot-cred__value">{{ bot.app_id || '未配置（由服务器 env 提供）' }}</code>
              <span class="tone tone--plain">只读</span>
            </div>
            <div class="bot-cred__row">
              <span class="bot-cred__label">AppSecret</span>
              <code class="bot-cred__value">••••••••</code>
              <span class="tone tone--plain">只读</span>
            </div>
            <div class="bot-cred__row">
              <span class="bot-cred__label">回调地址</span>
              <code class="bot-cred__value">{{ bot.callback_url || '未配置' }}</code>
            </div>
            <p class="bot-cred__note">
              <Icon name="lock" :size="12" />
              AppID / AppSecret 由服务器环境变量统一管理，页面不可修改；Secret 不会返回前端。
            </p>
          </div>

          <dl class="facts facts--bot">
            <div>
              <dt>状态</dt>
              <dd>{{ botStatus }}</dd>
            </div>
            <div>
              <dt>群号</dt>
              <dd>{{ bot.group_openid ? `已绑定 · …${groupTail}` : '未绑定' }}</dd>
            </div>
            <div>
              <dt>上次测试</dt>
              <dd>{{ lastCheckLabel }}</dd>
            </div>
            <div>
              <dt>测试时间</dt>
              <dd>{{ formatDateTime(bot.last_check_at) }}</dd>
            </div>
          </dl>

          <div class="bot-switches">
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>启用机器人</b>
                <small>关闭后群通知与问答整体停用</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.enabled" type="checkbox" :disabled="archived" aria-label="启用机器人" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>允许学生绑定</b>
                <small>学生可在群内绑定自己的账号</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.binding_enabled" type="checkbox" :disabled="archived" aria-label="允许学生绑定" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>作业发布通知</b>
                <small>新作业发布后推送到群</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.notify_assignment" type="checkbox" :disabled="archived" aria-label="作业发布通知" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>截止提醒</b>
                <small>作业临近截止时提醒未交学生</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.notify_due_soon" type="checkbox" :disabled="archived" aria-label="截止提醒" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>点名未交</b>
                <small>在群里 @ 未交作业的学生</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.mention_missing" type="checkbox" :disabled="archived" aria-label="点名未交" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>允许查询作业</b>
                <small>学生可问自己作业的提交状态</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.allow_query_assignments" type="checkbox" :disabled="archived" aria-label="允许查询作业" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>允许查询成绩</b>
                <small>学生可问自己的成绩与得分率</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.allow_query_scores" type="checkbox" :disabled="archived" aria-label="允许查询成绩" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
            <label class="bot-toggle">
              <span class="bot-toggle__text">
                <b>群内对话</b>
                <small>允许群聊里的学生向小芽提问</small>
              </span>
              <span class="switch">
                <input v-model="botDraft.bot_chat_enabled" type="checkbox" :disabled="archived" aria-label="群内对话" />
                <span class="switch__track" aria-hidden="true" />
              </span>
            </label>
          </div>

          <div class="bot-limit">
            <span class="bot-toggle__text">
              <b>单条回复字数上限</b>
              <small>群内回答最多输出多少字，越大越完整、响应越慢；服务器上限 2000</small>
            </span>
            <input
              v-model.number="botDraft.bot_chat_max_chars"
              class="bot-limit__input"
              type="number"
              min="100"
              max="2000"
              step="100"
              inputmode="numeric"
              :disabled="archived || !botDraft.bot_chat_enabled"
              aria-label="单条回复字数上限"
              @blur="clampChatChars"
            />
          </div>

          <div class="bot-chat">
            <AppSelect
              :model-value="botDraft.bot_chat_mode"
              :options="chatModeOptions"
              label="机器人对话模式"
              hint="严格：只返回固定帮助；平衡：优先检索班级资料；自由：不检索资料。"
              :disabled="archived"
              @update:model-value="setChatMode"
            />
          </div>

          <div class="bot-save">
            <button
              type="button"
              class="btn btn--ink btn--sm"
              :disabled="archived || botSaving || !botDraftChanged"
              :aria-busy="botSaving || undefined"
              @click="saveBot"
            >
              {{ botSaving ? '保存中…' : '保存机器人设置' }}
            </button>
            <span v-if="botDraftChanged" class="tone tone--warn">有未保存的修改</span>
            <span v-else class="bot-save__hint">只提交开关与对话模式，不提交 AppID / Secret</span>
          </div>
          <p v-if="botSaveError" class="panel__error" role="alert">{{ botSaveError }}</p>

          <div class="bot-test">
            <div class="bot-test__head">
              <div>
                <h3 class="bot-test__title">连通性测试</h3>
                <p class="bot-test__sub">测试后端用环境变量里的 AppID/Secret 获取 QQ access token，最长等待 8 秒。</p>
              </div>
              <button
                type="button"
                class="btn btn--ghost btn--sm"
                :disabled="botTesting || archived"
                :aria-busy="botTesting || undefined"
                @click="testBot"
              >
                <Icon name="refresh" :size="13" :class="{ 'is-spinning': botTesting }" />
                {{ botTesting ? '测试中…' : '测试连接' }}
              </button>
            </div>
            <p class="bot-test__note">测试使用服务器已保存的配置；修改开关后建议先保存再测试。</p>

            <div v-if="botTesting" class="bot-test__result is-pending" role="status">
              <span class="bot-test__spinner" aria-hidden="true" />
              <p>正在连接 QQ 开放平台…</p>
            </div>
            <div v-else-if="botTest" class="bot-test__result" :class="botTestTone" role="status">
              <div class="bot-test__line">
                <b>{{ botTest.ok ? '连接成功' : '连接失败' }}</b>
                <span class="mono">{{ botTestElapsed }}ms</span>
              </div>
              <p v-if="!botTest.ok" class="bot-test__message">{{ botTest.message }}</p>
              <p v-else-if="botTest.message && botTest.message !== '连接成功'" class="bot-test__message">
                {{ botTest.message }}
              </p>
              <p v-if="botTest.expires_in !== null" class="bot-test__meta">
                access_token 有效期 {{ botTest.expires_in }} 秒 · 网关 {{ botTest.gateway_status?.status || 'unknown' }}
              </p>
              <p v-if="botTest.reason" class="bot-test__meta">失败原因：{{ botTest.reason }}</p>
              <p v-if="botTest.active_message_status !== 'sent'" class="bot-test__hint">
                {{ botTest.active_message_hint }}
              </p>
            </div>
            <div v-else-if="botTestError" class="bot-test__result is-failed" role="alert">
              <div class="bot-test__line">
                <b>连接失败</b>
                <span v-if="botTestError.code !== undefined" class="mono">错误码 {{ botTestError.code }}</span>
              </div>
              <p class="bot-test__message">{{ botTestError.message }}</p>
            </div>
            <p v-else class="bot-test__empty">还没有测试记录。点“测试连接”验证 AppID/Secret 是否可用。</p>
          </div>

          <div class="bot-group">
            <div class="bot-test__head">
              <div>
                <h3 class="bot-test__title">群绑定</h3>
                <p class="bot-test__sub">生成 8 位绑定码，由群主在目标群里 @小芽 发送绑定指令。</p>
              </div>
              <button
                type="button"
                class="btn btn--ghost btn--sm"
                :disabled="groupLoading || archived"
                :aria-busy="groupLoading || undefined"
                @click="generateGroupBindCode"
              >
                <Icon name="refresh" :size="13" :class="{ 'is-spinning': groupLoading }" />
                {{ groupLoading ? '生成中…' : groupCode ? '重新生成' : '生成群绑定码' }}
              </button>
            </div>

            <div v-if="groupCode" class="group-code" role="status">
              <div class="group-code__value mono">{{ groupCode.code }}</div>
              <div class="group-code__main">
                <p class="group-code__usage">
                  群内 @小芽 发送「绑定 群 {{ groupCode.code }}」
                </p>
                <p class="group-code__expire">
                  有效至 {{ formatDateTime(groupCode.expires_at) }}（{{ groupCode.expires_in }} 秒）
                </p>
                <button type="button" class="btn btn--ghost btn--sm" :disabled="groupCopying" @click="copyGroupCode">
                  <Icon name="copy" :size="13" />
                  {{ groupCopying ? '复制中…' : '复制绑定码' }}
                </button>
              </div>
            </div>
            <p v-else class="bot-test__empty">
              {{ bot.group_openid ? `当前群已绑定（尾号 ${groupTail}），重新绑定会生成新的绑定码。` : '当前还没有绑定群。生成绑定码后按提示在群里发送即可。' }}
            </p>
            <p v-if="groupError" class="panel__error" role="alert">{{ groupError }}</p>
          </div>
        </template>
      </section>

      <section class="panel reveal" style="--i: 4" aria-labelledby="xp-title">
        <div class="panel__head">
          <div>
            <h2 id="xp-title" class="panel__title">成长经验规则</h2>
            <p class="panel__sub">全局等级定义不变，这里只控制本班是否发放对应经验。</p>
          </div>
          <span v-if="xpChanged" class="tone tone--warn">有未保存的修改</span>
        </div>

        <div v-if="xpLoading" class="settings__loading">
          <span class="sk-line" style="width: 100%" />
          <span class="sk-line" style="width: 82%" />
        </div>
        <p v-else-if="xpError" class="panel__error" role="alert">{{ xpError }}</p>
        <p v-else-if="!xpItems.length" class="panel__note">当前班级暂无经验规则。</p>
        <template v-else>
          <ul class="xp">
            <li v-for="item in xpItems" :key="item.code" class="xp__row">
              <div class="xp__text">
                <span class="xp__name">{{ item.name }}</span>
                <span class="xp__meta">
                  {{ item.code }} · 基础 {{ item.base_xp }} XP
                  <template v-if="item.overridden"> · 本班已覆盖</template>
                </span>
              </div>
              <label class="switch">
                <input
                  v-model="xpDraft[item.code]"
                  type="checkbox"
                  :aria-label="`${item.name} 经验开关`"
                />
                <span class="switch__track" aria-hidden="true" />
              </label>
            </li>
          </ul>
          <div class="xp__foot">
            <button
              type="button"
              class="btn btn--ink btn--sm"
              :disabled="xpSaving || !xpChanged || archived"
              @click="saveXp"
            >
              {{ xpSaving ? '保存中…' : '保存经验规则' }}
            </button>
            <span v-if="!xpChanged" class="xp__hint">当前没有修改</span>
          </div>
        </template>
      </section>
    </template>

    <AppModal
      v-model="resetOpen"
      title="重置邀请码？"
      description="旧邀请码和旧二维码会立即失效；已入班的学生不受影响。"
      size="sm"
    >
      <p v-if="resetError" class="panel__error" role="alert">{{ resetError }}</p>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="resetting" @click="resetOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--sm btn--danger" :disabled="resetting" @click="resetInvite">
          {{ resetting ? '重置中…' : '确认重置' }}
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.settings__loading {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.settings__sk {
  height: 180px;
  border-radius: 20px;
  background: var(--color-mist);
}

.archived-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
  border-radius: 14px;
  padding: 11px 14px;
  background: var(--color-warn-wash);
  font-size: 12px;
  line-height: 1.6;
  color: var(--color-warn);
}

.archived-banner a {
  margin-left: auto;
  font-weight: 650;
  color: inherit;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.panel {
  margin-bottom: 16px;
  border-radius: 22px;
  padding: 20px 22px;
  background: rgba(255, 255, 255, 0.58);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.panel__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 14px;
}

.panel__title {
  margin: 0;
  font-size: 16px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.panel__sub {
  max-width: 62ch;
  margin: 5px 0 0;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--color-ink-3);
}

.panel__note {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  margin: 12px 0 0;
  font-size: 11px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.panel__error {
  margin: 0 0 10px;
  border-radius: 10px;
  padding: 9px 11px;
  background: #fdf0ee;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--color-danger);
}

.facts {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 9px;
  margin: 0;
}

.facts--bot {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.bot-cred {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 12px;
  border-radius: 14px;
  padding: 10px 12px;
  background: rgba(19, 26, 21, 0.028);
}

.bot-cred__row {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.bot-cred__label {
  width: 74px;
  flex: none;
  font-size: 10px;
  font-weight: 600;
  color: var(--color-ink-3);
}

.bot-cred__value {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  font-family: var(--font-mono, ui-monospace, monospace);
  font-size: 11px;
  color: var(--color-ink-2);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bot-cred__note {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 4px 0 0;
  font-size: 10px;
  line-height: 1.55;
  color: var(--color-ink-3);
}

.bot-switches {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
  margin-top: 12px;
}

.bot-toggle {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-radius: 11px;
  padding: 9px 11px;
  background: rgba(19, 26, 21, 0.028);
}

.bot-toggle__text {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.bot-toggle__text b {
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink);
}

.bot-toggle__text small {
  font-size: 9.5px;
  line-height: 1.45;
  color: var(--color-ink-3);
}

.bot-toggle .switch {
  margin-left: 4px;
}

.bot-limit {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  max-width: 640px;
  margin-top: 12px;
  border-radius: 11px;
  padding: 9px 11px;
  background: rgba(19, 26, 21, 0.028);
}

.bot-limit__input {
  width: 92px;
  height: 34px;
  flex: none;
  border: 1px solid var(--color-line);
  border-radius: 9px;
  padding: 0 10px;
  background: #fff;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  color: var(--color-ink);
  text-align: right;
}

.bot-limit__input:focus {
  border-color: var(--color-lime-deep);
  outline: none;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.bot-limit__input:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.bot-chat {
  max-width: 420px;
  margin-top: 14px;
}

.bot-save {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 14px;
}

.bot-save__hint {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.bot-test,
.bot-group {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--color-line-soft);
}

.bot-test__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.bot-test__title {
  margin: 0;
  font-size: 13px;
  font-weight: 650;
  color: var(--color-ink);
}

.bot-test__sub {
  max-width: 62ch;
  margin: 3px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.bot-test__note {
  margin: 8px 0 0;
  font-size: 10px;
  color: var(--color-ink-3);
}

.bot-test__result {
  margin-top: 10px;
  border-radius: 13px;
  padding: 11px 13px;
  background: rgba(19, 26, 21, 0.035);
}

.bot-test__result.is-ok {
  background: var(--color-lime-wash);
}

.bot-test__result.is-failed {
  background: #fdf0ee;
}

.bot-test__result.is-pending {
  display: flex;
  align-items: center;
  gap: 9px;
  color: var(--color-ink-3);
}

.bot-test__result.is-pending p {
  margin: 0;
  font-size: 11px;
}

.bot-test__line {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.bot-test__line b {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--color-ink);
}

.bot-test__line span {
  font-size: 10px;
  color: var(--color-ink-3);
}

.bot-test__result.is-failed .bot-test__line b,
.bot-test__result.is-failed .bot-test__message {
  color: var(--color-danger);
}

.bot-test__message {
  margin: 4px 0 0;
  font-size: 11.5px;
  line-height: 1.6;
}

.bot-test__meta,
.bot-test__hint {
  margin: 5px 0 0;
  font-size: 10px;
  line-height: 1.55;
  color: var(--color-ink-3);
}

.bot-test__hint {
  color: var(--color-warn);
}

.bot-test__empty {
  margin: 10px 0 0;
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--color-ink-3);
}

.bot-test__spinner {
  width: 15px;
  height: 15px;
  flex: none;
  border: 2px solid var(--color-line-soft);
  border-top-color: var(--color-lime-deep);
  border-radius: 50%;
  animation: bot-spin 900ms linear infinite;
}

@keyframes bot-spin {
  to {
    transform: rotate(360deg);
  }
}

.is-spinning {
  animation: bot-spin 900ms linear infinite;
}

.group-code {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: 10px;
  border-radius: 14px;
  padding: 12px 14px;
  background: var(--color-lime-wash);
}

.group-code__value {
  font-size: 28px;
  font-weight: 650;
  letter-spacing: 0.16em;
  line-height: 1;
  color: var(--color-lime-deep);
  white-space: nowrap;
}

.group-code__main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

.group-code__usage {
  margin: 0;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--color-ink);
}

.group-code__expire {
  margin: 0 0 4px;
  font-size: 10px;
  color: var(--color-ink-3);
}

.facts div {
  border-radius: 11px;
  padding: 9px 11px;
  background: rgba(19, 26, 21, 0.03);
}

.facts dt {
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.facts dd {
  margin: 4px 0 0;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-ink);
  word-break: break-word;
}

.invite {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.invite__code {
  margin: 0;
  font-size: 25px;
  font-weight: 650;
  letter-spacing: 0.22em;
  color: var(--color-ink);
}

.invite__actions {
  display: flex;
  gap: 8px;
}

.invite__reset {
  border: 1px solid var(--color-line);
  background: transparent;
  color: var(--color-ink-2);
}

.invite__reset:hover {
  border-color: var(--color-danger);
  color: var(--color-danger);
}

.xp {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.xp__row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  border-radius: 11px;
  padding: 9px 12px;
  background: rgba(19, 26, 21, 0.028);
}

.xp__text {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.xp__name {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--color-ink);
}

.xp__meta {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.switch {
  position: relative;
  display: inline-flex;
  width: 38px;
  height: 22px;
  flex: none;
  cursor: pointer;
}

.switch input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.switch__track {
  width: 100%;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.16);
  transition: background var(--dur);
}

.switch__track::after {
  content: '';
  position: absolute;
  top: 3px;
  left: 3px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #fff;
  box-shadow: 0 1px 3px rgba(19, 26, 21, 0.25);
  transition: transform var(--dur) var(--ease-out);
}

.switch input:checked + .switch__track {
  background: var(--color-lime-deep);
}

.switch input:checked + .switch__track::after {
  transform: translateX(16px);
}

.switch input:focus-visible + .switch__track {
  outline: 2px solid var(--color-lime-deep);
  outline-offset: 2px;
}

.xp__foot {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 13px;
}

.xp__hint {
  font-size: 10.5px;
  color: var(--color-ink-3);
}

.btn--danger {
  background: var(--color-danger);
  color: #fff;
}

.btn--danger:hover {
  background: #a73226;
}

@media (max-width: 980px) {
  .facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .facts--bot {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .bot-switches {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 620px) {
  .panel {
    border-radius: 18px;
    padding: 16px;
  }

  .panel__head {
    flex-direction: column;
  }

  .facts,
  .facts--bot {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .invite {
    flex-direction: column;
    align-items: flex-start;
  }

  .invite__actions {
    width: 100%;
  }

  .invite__actions .btn {
    flex: 1;
  }

  .bot-cred__row {
    flex-wrap: wrap;
    gap: 4px 8px;
  }

  .bot-cred__value {
    flex-basis: calc(100% - 82px);
  }

  .bot-save,
  .bot-test__head {
    flex-direction: column;
    align-items: flex-start;
  }

  .group-code {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
