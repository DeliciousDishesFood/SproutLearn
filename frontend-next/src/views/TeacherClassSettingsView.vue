<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { botApi, classesApi, workbenchApi } from '@/api'
import type { BotConfig, XpConfigItem } from '@/api/types'
import { teacherErrorMessage, useTeacherClass } from '@/composables/useTeacherClass'
import { formatDateTime } from '@/lib/format'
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
    bot.value = await botApi.get(classId.value)
  } catch (cause) {
    bot.value = null
    botError.value = messageOf(cause, '机器人配置加载失败')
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
    await navigator.clipboard.writeText(invite.value)
    toast.success('邀请码已复制')
  } catch {
    toast.error('复制失败，请手动选择文本')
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
            <p class="panel__sub">群通知与绑定能力；AppID 和 Secret 由服务器环境统一托管，不在网页里填写。</p>
          </div>
          <span class="tone tone--plain">{{ gatewayLabel }}</span>
        </div>

        <p v-if="botError" class="panel__error" role="alert">{{ botError }}</p>
        <template v-else>
          <dl class="facts facts--bot">
            <div>
              <dt>状态</dt>
              <dd>{{ botStatus }}</dd>
            </div>
            <div>
              <dt>群绑定</dt>
              <dd>{{ bot?.group_openid ? '已绑定' : '未绑定' }}</dd>
            </div>
            <div>
              <dt>最近检测</dt>
              <dd>{{ formatDateTime(bot?.last_check_at) }}</dd>
            </div>
            <div>
              <dt>学生绑定</dt>
              <dd>{{ bot?.binding_enabled ? '允许' : '关闭' }}</dd>
            </div>
            <div>
              <dt>作业通知</dt>
              <dd>{{ bot?.notify_assignment ? '开启' : '关闭' }}</dd>
            </div>
            <div>
              <dt>截止提醒</dt>
              <dd>{{ bot?.notify_due_soon ? '开启' : '关闭' }}</dd>
            </div>
          </dl>
          <p class="panel__note">
            <Icon name="info" :size="13" />
            机器人配置需要运维环境配合；需要修改时从文档中心查看 QQ 机器人接入说明。
          </p>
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
  grid-template-columns: repeat(6, minmax(0, 1fr));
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
    grid-template-columns: repeat(3, minmax(0, 1fr));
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
}
</style>
