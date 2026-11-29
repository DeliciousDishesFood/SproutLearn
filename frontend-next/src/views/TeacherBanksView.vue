<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '@/components/Icon.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { questionsApi } from '@/api'
import type { QuestionBank } from '@/api/types'
import { teacherErrorMessage, useTeacherClass } from '@/composables/useTeacherClass'
import { toast } from '@/composables/useToast'
import { formatDate } from '@/lib/format'

const route = useRoute()
const router = useRouter()
const classId = computed(() => Number(route.params.classId))
const { detail, loadingClass, classError, className, archived, classPath, loadClass } =
  useTeacherClass(classId)

const loading = ref(true)
const errorText = ref('')
const banks = ref<QuestionBank[]>([])

const formOpen = ref(false)
const editing = ref<QuestionBank | null>(null)
const name = ref('')
const description = ref('')
const formError = ref('')
const saving = ref(false)

const deleteTarget = ref<QuestionBank | null>(null)
const deleteOpen = ref(false)
const deleting = ref(false)

const totalQuestions = computed(() =>
  banks.value.reduce((sum, bank) => sum + (bank.question_count || 0), 0),
)
const isEmpty = computed(() => !loading.value && !errorText.value && banks.value.length === 0)
const blockedDelete = computed(() => (deleteTarget.value?.question_count ?? 0) > 0)

async function load(): Promise<void> {
  loading.value = true
  errorText.value = ''
  try {
    const ok = await loadClass()
    if (!ok) {
      banks.value = []
      return
    }
    banks.value = (await questionsApi.banks(classId.value)) ?? []
  } catch (cause) {
    banks.value = []
    errorText.value = teacherErrorMessage(cause, '题库加载失败')
  } finally {
    loading.value = false
  }
}

function openCreate(): void {
  editing.value = null
  name.value = ''
  description.value = ''
  formError.value = ''
  formOpen.value = true
}

function openEdit(bank: QuestionBank): void {
  editing.value = bank
  name.value = bank.name
  description.value = bank.description ?? ''
  formError.value = ''
  formOpen.value = true
}

async function submitForm(): Promise<void> {
  if (saving.value) return
  const trimmed = name.value.trim()
  if (!trimmed) {
    formError.value = '题库名称不能为空'
    return
  }
  if (trimmed.length > 60) {
    formError.value = '题库名称最多 60 个字'
    return
  }
  saving.value = true
  formError.value = ''
  try {
    if (editing.value) {
      const updated = await questionsApi.updateBank(editing.value.id, {
        name: trimmed,
        description: description.value.trim() || null,
      })
      banks.value = banks.value.map((bank) => (bank.id === updated.id ? updated : bank))
      toast.success('题库已更新')
    } else {
      const created = await questionsApi.createBank(classId.value, {
        name: trimmed,
        description: description.value.trim() || null,
      })
      banks.value = [...banks.value, created]
      toast.success('题库已创建')
    }
    formOpen.value = false
  } catch (cause) {
    formError.value = teacherErrorMessage(cause, '保存失败，请稍后重试')
  } finally {
    saving.value = false
  }
}

function askDelete(bank: QuestionBank): void {
  deleteTarget.value = bank
  deleteOpen.value = true
}

function cancelDelete(): void {
  deleteOpen.value = false
  deleteTarget.value = null
}

function goFixQuestions(): void {
  const target = deleteTarget.value
  deleteOpen.value = false
  deleteTarget.value = null
  openQuestions(target ?? undefined)
}

async function confirmDelete(): Promise<void> {
  const target = deleteTarget.value
  if (!target || deleting.value || blockedDelete.value) return
  deleting.value = true
  try {
    await questionsApi.deleteBank(target.id)
    banks.value = banks.value.filter((bank) => bank.id !== target.id)
    deleteOpen.value = false
    deleteTarget.value = null
    toast.success('题库已删除')
  } catch (cause) {
    toast.error(teacherErrorMessage(cause, '删除失败，请稍后重试'))
  } finally {
    deleting.value = false
  }
}

function openQuestions(bank?: QuestionBank): void {
  void router.push({
    path: `/teacher/classes/${classId.value}/questions`,
    query: bank ? { bank_id: String(bank.id) } : {},
  })
}

function goPapers(): void {
  void router.push(`/teacher/classes/${classId.value}/papers`)
}

watch(classId, () => void load())

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="page banks">
    <header class="page-head reveal">
      <div class="page-head__main">
        <p class="eyebrow">QUESTION BANKS · 题库</p>
        <h1 class="page-title">把题目分门别类，组卷时按库挑。</h1>
        <p class="page-sub">
          <template v-if="detail">
            {{ className }} · {{ banks.length }} 个题库 · {{ totalQuestions }} 道题
            <span v-if="archived" class="banks-archived">已归档</span>
          </template>
          <template v-else>按知识主题建库，出卷时整库抽题或逐题挑选。</template>
        </p>
      </div>
      <div class="page-actions">
        <button type="button" class="btn btn--ghost btn--sm" @click="goPapers">
          <Icon name="book" :size="14" />
          去组卷
        </button>
        <button type="button" class="btn btn--primary btn--sm" @click="openCreate">
          <Icon name="plus" :size="14" />
          新建题库
        </button>
      </div>
    </header>

    <div v-if="loading || loadingClass" class="banks-grid" aria-label="题库加载中">
      <span v-for="index in 4" :key="index" class="bank-sk">
        <span class="sk-line" style="width: 42%" />
        <span class="sk-line" style="width: 78%; height: 9px" />
        <span class="sk-line" style="width: 26%; height: 26px" />
      </span>
    </div>

    <div v-else-if="classError || errorText" class="state-card" role="alert">
      <span class="state-card__icon"><Icon name="alert" :size="19" /></span>
      <p class="state-card__title">题库没有加载出来</p>
      <p class="state-card__sub">{{ classError || errorText }}</p>
      <button type="button" class="btn btn--ink btn--sm" @click="load">
        <Icon name="refresh" :size="14" />
        重新加载
      </button>
    </div>

    <div v-else-if="isEmpty" class="state-card">
      <span class="state-card__icon"><Icon name="book" :size="19" /></span>
      <p class="state-card__title">还没有题库。</p>
      <p class="state-card__sub">
        先建一个题库，再把题目导进来；组卷时可以直接按题库范围抽题。
      </p>
      <div class="banks-empty-actions">
        <button type="button" class="btn btn--ink btn--sm" @click="openCreate">
          <Icon name="plus" :size="14" />
          新建第一个题库
        </button>
        <button type="button" class="btn btn--ghost btn--sm" @click="openQuestions()">
          查看全部题目
          <Icon name="arrowRight" :size="13" />
        </button>
      </div>
    </div>

    <template v-else>
      <div class="banks-grid">
        <article
          v-for="(bank, index) in banks"
          :key="bank.id"
          class="bank reveal"
          :style="{ '--i': index }"
        >
          <div class="bank__top">
            <span class="bank__icon"><Icon name="book" :size="16" /></span>
            <span class="bank__count mono">{{ bank.question_count }}</span>
          </div>
          <h2 class="bank__name">{{ bank.name }}</h2>
          <p class="bank__desc">{{ bank.description || '还没有写说明。' }}</p>
          <dl class="bank__meta">
            <div>
              <dt>题数</dt>
              <dd class="mono">{{ bank.question_count }} 道</dd>
            </div>
            <div>
              <dt>更新</dt>
              <dd>{{ formatDate(bank.updated_at) }}</dd>
            </div>
          </dl>
          <div class="bank__actions">
            <button type="button" class="bank__open" @click="openQuestions(bank)">
              查看题目
              <Icon name="arrowRight" :size="13" />
            </button>
            <button
              type="button"
              class="bank__icon-btn"
              aria-label="编辑题库"
              @click="openEdit(bank)"
            >
              <Icon name="edit" :size="14" />
            </button>
            <button
              type="button"
              class="bank__icon-btn bank__icon-btn--danger"
              aria-label="删除题库"
              @click="askDelete(bank)"
            >
              <Icon name="trash" :size="14" />
            </button>
          </div>
        </article>
      </div>

      <footer class="banks-foot">
        <p>题库只做归类和组卷范围，不直接出现在学生端。</p>
        <button type="button" class="btn btn--ghost btn--sm" @click="openQuestions()">
          查看全部题目
          <Icon name="arrowRight" :size="13" />
        </button>
      </footer>
    </template>

    <AppModal
      v-model="formOpen"
      :title="editing ? '编辑题库' : '新建题库'"
      :description="editing ? '改名或补充说明，不影响库内题目。' : '题库是组卷时的题目范围。'"
      size="sm"
    >
      <form class="bank-form" @submit.prevent="submitForm">
        <AppInput
          v-model="name"
          label="题库名称"
          placeholder="例如：TCP/IP 基础"
          :maxlength="60"
          required
        />
        <label class="bank-form__field">
          <span class="bank-form__label">说明（选填）</span>
          <textarea
            v-model="description"
            class="bank-form__textarea"
            rows="3"
            maxlength="200"
            placeholder="这个题库收什么题、给哪次组卷用。"
          />
          <span class="bank-form__hint">{{ description.length }} / 200</span>
        </label>
        <p v-if="formError" class="bank-form__error" role="alert">{{ formError }}</p>
      </form>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="saving" @click="formOpen = false">
          取消
        </button>
        <button type="button" class="btn btn--primary btn--sm" :disabled="saving" @click="submitForm">
          {{ saving ? '保存中…' : editing ? '保存修改' : '创建题库' }}
        </button>
      </template>
    </AppModal>

    <AppModal
      v-model="deleteOpen"
      title="删除题库？"
      size="sm"
    >
      <p class="bank-delete__text">
        <template v-if="blockedDelete">
          题库《{{ deleteTarget?.name }}》里还有 {{ deleteTarget?.question_count }} 道题，
          不能直接删除。请先移走或删除这些题目。
        </template>
        <template v-else>
          题库《{{ deleteTarget?.name }}》将被删除。此操作不会影响学生端。
        </template>
      </p>
      <template #footer>
        <button type="button" class="btn btn--ghost btn--sm" :disabled="deleting" @click="cancelDelete">
          {{
            blockedDelete ? '知道了' : '取消'
          }}
        </button>
        <button
          v-if="!blockedDelete"
          type="button"
          class="btn btn--danger btn--sm"
          :disabled="deleting"
          @click="confirmDelete"
        >
          {{ deleting ? '删除中…' : '确认删除' }}
        </button>
        <button
          v-else
          type="button"
          class="btn btn--ink btn--sm"
          @click="goFixQuestions"
        >
          去处理题目
        </button>
      </template>
    </AppModal>
  </div>
</template>

<style scoped>
.banks {
  padding-bottom: 96px;
}

.banks-archived {
  display: inline-flex;
  margin-left: 8px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--color-warn-wash);
  color: var(--color-warn);
  font-size: var(--text-2xs);
  font-weight: 650;
}

.banks-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.bank-sk {
  display: flex;
  flex-direction: column;
  gap: 12px;
  border-radius: 24px;
  padding: 24px;
  background: rgba(255, 255, 255, 0.5);
  box-shadow: inset 0 0 0 1px var(--color-line-soft);
}

.bank {
  display: flex;
  flex-direction: column;
  border-radius: 24px;
  padding: 22px 22px 16px;
  background:
    radial-gradient(110% 80% at 100% 0%, rgba(154, 230, 0, 0.06), transparent 55%),
    rgba(255, 255, 255, 0.6);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.8),
    inset 0 0 0 1px var(--color-line-soft);
  transition:
    transform var(--dur) var(--ease-out),
    box-shadow var(--dur);
}

.bank:hover {
  transform: translateY(-2px);
  box-shadow:
    inset 0 0 0 1px rgba(255, 255, 255, 0.9),
    inset 0 0 0 1px var(--color-line),
    var(--shadow-card);
}

.bank__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.bank__icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 11px;
  background: var(--color-lime-wash);
  color: var(--color-lime-deep);
}

.bank__count {
  display: grid;
  place-items: center;
  min-width: 30px;
  height: 30px;
  padding: 0 9px;
  border-radius: 999px;
  background: rgba(19, 26, 21, 0.045);
  font-size: var(--text-sm);
  font-weight: 650;
  color: var(--color-ink-2);
}

.bank__name {
  margin: 16px 0 4px;
  font-size: var(--text-lg);
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.bank__desc {
  display: -webkit-box;
  min-height: 34px;
  margin: 0;
  overflow: hidden;
  color: var(--color-ink-3);
  font-size: var(--text-xs);
  line-height: 1.6;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.bank__meta {
  display: flex;
  gap: 28px;
  margin: 18px 0 0;
  padding-top: 14px;
  border-top: 1px solid var(--color-line-soft);
}

.bank__meta dt {
  font-size: var(--text-2xs);
  font-weight: 600;
  letter-spacing: 0.1em;
  color: var(--color-ink-3);
  text-transform: uppercase;
}

.bank__meta dd {
  margin: 4px 0 0;
  font-size: var(--text-base);
  font-weight: 550;
  color: var(--color-ink-2);
}

.bank__actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 16px;
}

.bank__open {
  display: inline-flex;
  flex: 1;
  align-items: center;
  justify-content: space-between;
  height: 38px;
  padding: 0 14px;
  border: 0;
  border-radius: 12px;
  background: rgba(19, 26, 21, 0.045);
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--color-ink);
  transition: background var(--dur), color var(--dur);
}

.bank__open:hover {
  background: var(--color-ink);
  color: var(--color-paper-2);
}

.bank__icon-btn {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: var(--color-ink-3);
  transition: background var(--dur), color var(--dur);
}

.bank__icon-btn:hover {
  background: rgba(19, 26, 21, 0.06);
  color: var(--color-ink);
}

.bank__icon-btn--danger:hover {
  background: #fdf0ee;
  color: var(--color-danger);
}

.banks-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-top: 26px;
  padding: 18px 22px;
  border-radius: 18px;
  background: rgba(19, 26, 21, 0.03);
}

.banks-foot p {
  margin: 0;
  font-size: var(--text-xs);
  color: var(--color-ink-3);
}

.banks-empty-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  justify-content: center;
}

.bank-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.bank-form__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.bank-form__label {
  font-size: var(--text-xs);
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--color-ink-2);
  text-transform: uppercase;
}

.bank-form__textarea {
  min-height: 88px;
  padding: 11px 12px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.72);
  font-size: var(--text-base);
  line-height: 1.6;
  resize: vertical;
}

.bank-form__textarea:focus {
  outline: 0;
  border-color: var(--color-lime-deep);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(154, 230, 0, 0.18);
}

.bank-form__hint {
  align-self: flex-end;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.bank-form__error {
  margin: 0;
  border-radius: 10px;
  padding: 9px 12px;
  background: #fdf0ee;
  color: var(--color-danger);
  font-size: var(--text-xs);
}

.bank-delete__text {
  margin: 0;
  font-size: var(--text-base);
  line-height: 1.75;
  color: var(--color-ink-2);
}

.btn--danger {
  background: var(--color-danger);
  color: #fff;
}

.btn--danger:hover:not(:disabled) {
  background: #961b12;
}

@media (max-width: 900px) {
  .banks-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .banks-foot {
    align-items: flex-start;
    flex-direction: column;
  }

  .bank {
    padding: 18px 18px 14px;
  }
}
</style>
