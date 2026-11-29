<script setup lang="ts">
import { computed, ref } from 'vue'
import Icon from '@/components/Icon.vue'
import AppButton from '@/components/ui/AppButton.vue'
import AppInput from '@/components/ui/AppInput.vue'
import AppSelect from '@/components/ui/AppSelect.vue'
import AppRadio from '@/components/ui/AppRadio.vue'
import AppCheckbox from '@/components/ui/AppCheckbox.vue'
import AppModal from '@/components/ui/AppModal.vue'
import { useBreakpoint } from '@/composables/useBreakpoint'
import { useToast } from '@/composables/useToast'

const { width, breakpoint, isMobile } = useBreakpoint()
const toast = useToast()

const email = ref('')
const keyword = ref('第三次作业')
const selectedClass = ref<string | number>(104)
const delivery = ref<string | number>('immediate')
const remind = ref(true)
const showError = ref(false)
const loadingDemo = ref(false)
const modalOpen = ref(false)

const classOptions = [
  { value: 104, label: '开发测试班 · 计算机网络' },
  { value: 105, label: '开发测试班 · 数据结构（示例）' },
]

const colorTokens = [
  { name: '--color-lime', value: '#9ae600', label: '主色' },
  { name: '--color-lime-deep', value: '#557d00', label: '主色深' },
  { name: '--color-ink', value: '#131a15', label: '正文' },
  { name: '--color-ink-2', value: '#566159', label: '次级' },
  { name: '--color-ink-3', value: '#5f6d63', label: '弱化' },
  { name: '--color-success', value: '#1f7a3a', label: '成功' },
  { name: '--color-warn', value: '#8a5200', label: '警告' },
  { name: '--color-danger', value: '#b42318', label: '危险' },
  { name: '--color-info', value: '#1f5fbf', label: '信息' },
]

const typeTokens = [
  { name: '--text-2xs', size: '10px', sample: '辅助注释 · CAPTION' },
  { name: '--text-xs', size: '11px', sample: '标签 / 表头' },
  { name: '--text-sm', size: '12px', sample: '表格正文与辅助说明' },
  { name: '--text-base', size: '13px', sample: '界面默认正文' },
  { name: '--text-md', size: '15px', sample: '段落与表单输入' },
  { name: '--text-lg', size: '18px', sample: '卡片标题' },
  { name: '--text-xl', size: '22px', sample: '页面小标题' },
  { name: '--text-2xl', size: '28px', sample: '页面主标题' },
]

const spaceTokens = ['--space-1', '--space-2', '--space-3', '--space-4', '--space-6', '--space-8', '--space-12']

const radiusTokens = [
  { name: '--radius-sm', value: '9px' },
  { name: '--radius-md', value: '14px' },
  { name: '--radius-lg', value: '30px' },
  { name: '--radius-full', value: '999px' },
]

const breakpointLabel = computed(() => {
  const labels: Record<string, string> = {
    mobile: '手机 <768',
    tablet: '平板 768–1023',
    laptop: '小笔记本 1024–1439',
    desktop: '笔记本 1440–1919',
    wide: '大屏 ≥1920',
  }
  return labels[breakpoint.value] ?? breakpoint.value
})

function runLoading(): void {
  loadingDemo.value = true
  window.setTimeout(() => {
    loadingDemo.value = false
    toast.success('加载完成', '按钮状态已恢复')
  }, 1200)
}
</script>

<template>
  <main class="ks">
    <header class="ks__head">
      <RouterLink to="/" class="ks__brand" aria-label="返回青芽首页">
        <span class="ks__mark"><Icon name="leaf" :size="19" :stroke="2" /></span>
        <span class="ks__wordmark">
          <b>青芽</b>
          <small>DESIGN SYSTEM · KITCHEN SINK</small>
        </span>
      </RouterLink>
      <div class="ks__meta">
        <span>{{ width }}px · {{ breakpointLabel }}</span>
        <span class="ks__stage">阶段 1 · 骨架</span>
      </div>
    </header>

    <section class="ks__intro">
      <p class="eyebrow">TOKENS FIRST · 先定规则再写页面</p>
      <h1>一套克制、可复用的青芽界面语言。</h1>
      <p>
        颜色、字号、间距、圆角与阴影都在 <code>styles.css</code> 中集中定义；组件只消费变量，
        不引入第二套视觉。下面所有控件都支持键盘操作与可见焦点。
      </p>
    </section>

    <div class="ks__grid">
      <section class="ks__card" aria-labelledby="ks-color">
        <header class="ks__card-head">
          <p class="eyebrow">01 · COLOR</p>
          <h2 id="ks-color">颜色</h2>
        </header>
        <div class="ks__swatches">
          <div v-for="token in colorTokens" :key="token.name" class="ks__swatch">
            <span class="ks__swatch-chip" :style="{ background: token.value }" aria-hidden="true" />
            <span class="ks__swatch-copy">
              <b>{{ token.label }}</b>
              <code>{{ token.name }}</code>
            </span>
          </div>
        </div>
      </section>

      <section class="ks__card" aria-labelledby="ks-type">
        <header class="ks__card-head">
          <p class="eyebrow">02 · TYPE</p>
          <h2 id="ks-type">字号</h2>
        </header>
        <ul class="ks__type">
          <li v-for="item in typeTokens" :key="item.name">
            <span class="ks__type-sample" :style="{ fontSize: item.size }">{{ item.sample }}</span>
            <code>{{ item.name }} · {{ item.size }}</code>
          </li>
        </ul>
      </section>

      <section class="ks__card" aria-labelledby="ks-space">
        <header class="ks__card-head">
          <p class="eyebrow">03 · SPACE / RADIUS</p>
          <h2 id="ks-space">间距与圆角</h2>
        </header>
        <div class="ks__space">
          <div v-for="token in spaceTokens" :key="token" class="ks__space-row">
            <code>{{ token }}</code>
            <span class="ks__space-bar" :style="{ width: `var(${token})` }" aria-hidden="true" />
          </div>
        </div>
        <div class="ks__radii">
          <div v-for="item in radiusTokens" :key="item.name" class="ks__radius">
            <span class="ks__radius-box" :style="{ borderRadius: `var(${item.name})` }" aria-hidden="true" />
            <code>{{ item.name }}</code>
          </div>
        </div>
      </section>

      <section class="ks__card" aria-labelledby="ks-shadow">
        <header class="ks__card-head">
          <p class="eyebrow">04 · ELEVATION</p>
          <h2 id="ks-shadow">阴影</h2>
        </header>
        <div class="ks__shadows">
          <div class="ks__shadow-box"><code>--shadow-card</code><span>卡片</span></div>
          <div class="ks__shadow-box is-pop"><code>--shadow-pop</code><span>浮层</span></div>
        </div>
        <p class="ks__note">单层、低透明度，不使用三层叠加的“悬浮大阴影”。</p>
      </section>

      <section class="ks__card ks__card--wide" aria-labelledby="ks-button">
        <header class="ks__card-head">
          <p class="eyebrow">05 · BUTTON</p>
          <h2 id="ks-button">按钮</h2>
        </header>
        <div class="ks__row">
          <AppButton><template #icon><Icon name="sparkle" :size="15" /></template>主要操作</AppButton>
          <AppButton variant="secondary">次要操作</AppButton>
          <AppButton variant="ghost">幽灵按钮</AppButton>
          <AppButton variant="danger">危险操作</AppButton>
          <AppButton variant="quiet">文字按钮</AppButton>
        </div>
        <div class="ks__row">
          <AppButton size="sm">小号</AppButton>
          <AppButton size="md">中号</AppButton>
          <AppButton size="lg">大号</AppButton>
          <AppButton loading>提交中</AppButton>
          <AppButton disabled>不可用</AppButton>
          <AppButton icon-only aria-label="添加"><template #icon><Icon name="plus" :size="16" /></template></AppButton>
        </div>
        <div class="ks__row">
          <AppButton :loading="loadingDemo" @click="runLoading">
            {{ loadingDemo ? '正在加载' : '点我演示加载' }}
          </AppButton>
          <AppButton variant="secondary" @click="modalOpen = true">打开弹窗</AppButton>
        </div>
      </section>

      <section class="ks__card ks__card--wide" aria-labelledby="ks-form">
        <header class="ks__card-head">
          <p class="eyebrow">06 · FORM</p>
          <h2 id="ks-form">表单</h2>
        </header>
        <div class="ks__form-grid">
          <AppInput
            v-model="email"
            label="邮箱"
            type="email"
            placeholder="name@example.com"
            hint="用于接收作业与复核通知。"
            autocomplete="email"
            required
          >
            <template #prefix><Icon name="mail" :size="15" /></template>
          </AppInput>

          <AppInput
            v-model="keyword"
            label="搜索"
            type="search"
            :error="showError ? '请输入至少 2 个字符' : undefined"
            hint="错误态会同时给出文字与边界颜色。"
          >
            <template #prefix><Icon name="target" :size="15" /></template>
          </AppInput>

          <AppSelect
            v-model="selectedClass"
            label="当前班级"
            :options="classOptions"
            hint="切换后由 ensureActiveClass 统一提交。"
          />

          <div class="ks__stack">
            <AppCheckbox
              v-model="showError"
              label="显示搜索错误态"
              description="用于检查 aria-invalid 与错误提示。"
            />
            <AppCheckbox v-model="remind" label="到期前一天提醒" description="本地偏好，不写入后端。" />
          </div>

          <AppRadio
            v-model="delivery"
            name="ks-delivery"
            legend="提醒方式"
            :options="[
              { value: 'immediate', label: '立即推送', description: '有新的待办时马上提醒。' },
              { value: 'digest', label: '每日汇总', description: '每天固定时间合并成一条。' },
            ]"
          />
        </div>
      </section>

      <section class="ks__card ks__card--wide" aria-labelledby="ks-toast">
        <header class="ks__card-head">
          <p class="eyebrow">07 · FEEDBACK</p>
          <h2 id="ks-toast">提示与弹窗</h2>
        </header>
        <div class="ks__row">
          <AppButton variant="secondary" @click="toast.success('已保存', '正确答案已记录。')">成功提示</AppButton>
          <AppButton variant="secondary" @click="toast.info('已刷新', '数据来自最近一次请求。')">信息提示</AppButton>
          <AppButton variant="secondary" @click="toast.warning('剩余 2 次', '今日 AI 配额即将用完。')">警告提示</AppButton>
          <AppButton variant="secondary" @click="toast.error('提交失败', '网络中断，答案已保留在本地。')">错误提示</AppButton>
        </div>
        <p class="ks__note">
          提示采用 <code>role="status"</code> / <code>role="alert"</code>；错误与警告为 assertive。
        </p>
      </section>
    </div>

    <footer class="ks__foot">
      <span>青芽 SproutLearn · frontend-next</span>
      <span>5274 · UI kit 随阶段 1 固化</span>
    </footer>

    <AppModal
      v-model="modalOpen"
      title="确认切换课程？"
      description="切换后当前页数据会按新班级重新拉取。"
      size="sm"
    >
      <p class="ks__modal-text">
        这里展示弹窗的焦点管理：打开时焦点进入容器，Tab 在内部循环，Esc 关闭，关闭后焦点回到触发按钮。
      </p>
      <template #footer>
        <AppButton variant="ghost" @click="modalOpen = false">取消</AppButton>
        <AppButton @click="modalOpen = false">确认切换</AppButton>
      </template>
    </AppModal>
  </main>
</template>

<style scoped>
.ks {
  width: min(1240px, calc(100% - 40px));
  margin: 0 auto;
  padding: 26px 0 40px;
}

.ks__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 2px 24px;
}

.ks__brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.ks__mark {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: linear-gradient(145deg, #c9f86c, #9ae600 52%, #b9f046);
  color: #14210a;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 8px 16px -10px rgba(110, 170, 0, 0.8);
}

.ks__wordmark {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.ks__wordmark b {
  font-size: var(--text-md);
  font-weight: 650;
  letter-spacing: -0.03em;
}

.ks__wordmark small {
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.16em;
  color: var(--color-ink-3);
}

.ks__meta {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: var(--text-2xs);
  color: var(--color-ink-3);
}

.ks__stage {
  padding: 5px 10px;
  border: 1px solid var(--color-line);
  border-radius: var(--radius-full);
  background: rgba(255, 255, 255, 0.55);
  font-weight: 600;
}

.ks__intro {
  max-width: 780px;
  padding: 10px 2px 30px;
}

.ks__intro h1 {
  margin: 10px 0 0;
  font-size: clamp(30px, 5vw, 46px);
  font-weight: 650;
  line-height: 1.1;
  letter-spacing: -0.05em;
}

.ks__intro p:last-child {
  max-width: 64ch;
  margin: 14px 0 0;
  font-size: var(--text-base);
  line-height: 1.85;
  color: var(--color-ink-2);
}

.ks code {
  padding: 1px 5px;
  border-radius: 5px;
  background: rgba(19, 26, 21, 0.055);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.92em;
  color: var(--color-ink);
}

.ks__grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.ks__card {
  min-width: 0;
  padding: 22px;
  border: 1px solid rgba(255, 255, 255, 0.72);
  border-radius: var(--radius-lg);
  background: linear-gradient(165deg, rgba(255, 255, 255, 0.84), rgba(255, 255, 255, 0.62));
  box-shadow: var(--shadow-card);
}

.ks__card--wide {
  grid-column: 1 / -1;
}

.ks__card-head {
  margin-bottom: 18px;
}

.ks__card-head h2 {
  margin: 5px 0 0;
  font-size: var(--text-lg);
  font-weight: 650;
  letter-spacing: -0.03em;
}

.ks__swatches {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.ks__swatch {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.ks__swatch-chip {
  flex: none;
  width: 26px;
  height: 26px;
  border: 1px solid rgba(19, 26, 21, 0.08);
  border-radius: 8px;
}

.ks__swatch-copy {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}

.ks__swatch-copy b {
  font-size: var(--text-xs);
  font-weight: 600;
}

.ks__swatch-copy code {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 9px;
  background: none;
  padding: 0;
  color: var(--color-ink-3);
}

.ks__type {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.ks__type li {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 7px;
  border-bottom: 1px solid var(--color-line-soft);
}

.ks__type li:last-child {
  border-bottom: 0;
}

.ks__type-sample {
  min-width: 0;
  font-weight: 550;
  letter-spacing: -0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ks__type code {
  flex: none;
  font-size: 9px;
  color: var(--color-ink-3);
  background: none;
  padding: 0;
}

.ks__space {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ks__space-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ks__space-row code {
  width: 78px;
  flex: none;
  font-size: 9px;
  color: var(--color-ink-3);
  background: none;
  padding: 0;
}

.ks__space-bar {
  height: 9px;
  border-radius: var(--radius-full);
  background: linear-gradient(90deg, var(--color-lime), #d6f68f);
}

.ks__radii {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 20px;
}

.ks__radius {
  display: flex;
  align-items: center;
  gap: 7px;
}

.ks__radius-box {
  width: 30px;
  height: 30px;
  border: 1px solid var(--color-lime-line);
  background: var(--color-lime-wash);
}

.ks__radius code {
  font-size: 9px;
  color: var(--color-ink-3);
  background: none;
  padding: 0;
}

.ks__shadows {
  display: flex;
  gap: 14px;
}

.ks__shadow-box {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 120px;
  padding: 16px;
  border-radius: var(--radius-md);
  background: #fff;
  box-shadow: var(--shadow-card);
}

.ks__shadow-box.is-pop {
  box-shadow: var(--shadow-pop);
}

.ks__shadow-box code {
  font-size: 9px;
  background: none;
  padding: 0;
  color: var(--color-ink-3);
}

.ks__shadow-box span {
  font-size: var(--text-sm);
  font-weight: 600;
}

.ks__note {
  margin: 14px 0 0;
  font-size: var(--text-xs);
  line-height: 1.6;
  color: var(--color-ink-3);
}

.ks__row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.ks__row + .ks__row {
  margin-top: 12px;
}

.ks__form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px 20px;
}

.ks__stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 3px;
}

.ks__modal-text {
  margin: 0;
  font-size: var(--text-base);
  line-height: 1.75;
  color: var(--color-ink-2);
}

.ks__foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: 6px 18px;
  padding-top: 26px;
  font-size: var(--text-2xs);
  letter-spacing: 0.08em;
  color: var(--color-ink-3);
}

@media (max-width: 1023px) {
  .ks__grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 767px) {
  .ks {
    width: calc(100% - 28px);
    padding-top: 16px;
  }

  .ks__head {
    padding-bottom: 16px;
  }

  .ks__meta {
    flex-direction: column;
    align-items: flex-end;
    gap: 4px;
  }

  .ks__intro {
    padding-bottom: 22px;
  }

  .ks__intro h1 {
    font-size: clamp(28px, 9vw, 38px);
  }

  .ks__card {
    padding: 18px;
    border-radius: 24px;
  }

  .ks__swatches {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .ks__form-grid {
    grid-template-columns: 1fr;
  }

  .ks__type li {
    align-items: flex-start;
    flex-direction: column;
    gap: 2px;
  }
}
</style>
