<script setup lang="ts">
import { computed, ref } from 'vue'
import Icon from './Icon.vue'
import type { TodoItem } from '@/lib/dashboard'

const props = defineProps<{ items: TodoItem[] }>()
const emit = defineEmits<{ ask: [question: string] }>()

const done = ref<Set<string>>(new Set())
const doneCount = computed(() => props.items.filter((item) => done.value.has(item.id)).length)
const ratio = computed(() => (props.items.length ? doneCount.value / props.items.length : 0))
const circumference = 2 * Math.PI * 21
const dashOffset = computed(() => (circumference * (1 - ratio.value)).toFixed(1))

function toggle(id: string): void {
  const next = new Set(done.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  done.value = next
}
</script>

<template>
  <section class="todo panel-glass" aria-labelledby="todo-title">
    <header class="todo__head">
      <div>
        <p class="eyebrow">TODAY · 今日待办</p>
        <h2 id="todo-title" class="todo__title">把今天，<br />一件件收掉。</h2>
      </div>
      <div class="todo__ring" role="img" :aria-label="`已完成 ${doneCount} / ${items.length}`">
        <svg viewBox="0 0 52 52" aria-hidden="true">
          <circle class="todo__ring-track" cx="26" cy="26" r="21" />
          <circle
            class="todo__ring-fill"
            cx="26"
            cy="26"
            r="21"
            :stroke-dasharray="circumference.toFixed(1)"
            :stroke-dashoffset="dashOffset"
          />
        </svg>
        <span>{{ doneCount }}<em>/{{ items.length }}</em></span>
      </div>
    </header>

    <ol class="todo__list">
      <li
        v-for="item in items"
        :key="item.id"
        class="todo__row"
        :class="[`is-${item.tone}`, { 'is-done': done.has(item.id) }]"
      >
        <button
          class="todo__check"
          type="button"
          :aria-label="done.has(item.id) ? `取消完成：${item.title}` : `标记完成：${item.title}`"
          :aria-pressed="done.has(item.id)"
          @click="toggle(item.id)"
        >
          <Icon v-if="done.has(item.id)" name="check" :size="12" :stroke="2.6" />
        </button>

        <div class="todo__main">
          <p class="todo__name">{{ item.title }}</p>
          <p class="todo__meta">
            {{ item.meta }}
            <span v-if="item.demo" class="todo__demo">DEMO</span>
          </p>
        </div>

        <span class="todo__tag">{{ item.tag }}</span>

        <RouterLink v-if="item.href" :to="item.href" class="todo__go" aria-label="前往课程">
          <Icon name="arrowUpRight" :size="14" />
        </RouterLink>
        <button
          v-else
          type="button"
          class="todo__go"
          :aria-label="`问小芽：${item.title}`"
          @click="emit('ask', `帮我拆一下：${item.title}`)"
        >
          <Icon name="sparkle" :size="14" />
        </button>
      </li>
    </ol>

    <footer class="todo__foot">
      <p>小芽可以按截止时间重排。</p>
      <button type="button" @click="emit('ask', '帮我排一下今天的顺序')">重排今天 →</button>
    </footer>
  </section>
</template>

<style scoped>
.todo {
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 100%;
  padding: 22px 22px 16px;
  background:
    radial-gradient(90% 80% at 100% 0%, rgba(154, 230, 0, 0.13), transparent 60%),
    linear-gradient(165deg, rgba(255, 255, 255, 0.82), rgba(255, 255, 255, 0.46));
}

.todo__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.todo__title {
  margin: 8px 0 0;
  font-size: 19px;
  font-weight: 650;
  line-height: 1.3;
  letter-spacing: -0.04em;
}

.todo__ring {
  position: relative;
  flex: none;
  width: 54px;
  height: 54px;
  margin-top: 2px;
}

.todo__ring svg {
  display: block;
  width: 54px;
  height: 54px;
  transform: rotate(-90deg);
}

.todo__ring circle {
  fill: none;
  stroke-width: 3.5;
}

.todo__ring-track {
  stroke: rgba(19, 26, 21, 0.09);
}

.todo__ring-fill {
  stroke: var(--color-lime);
  stroke-linecap: round;
  transition: stroke-dashoffset 520ms var(--ease-out);
}

.todo__ring span {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: baseline;
  justify-content: center;
  padding-top: 19px;
  font-size: 12px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--color-ink);
}

.todo__ring em {
  font-style: normal;
  font-size: 8.5px;
  font-weight: 500;
  color: var(--color-ink-3);
}

.todo__list {
  display: flex;
  flex-direction: column;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.todo__row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 8px;
  border-top: 1px solid var(--color-line-soft);
  border-radius: 0;
  transition: background var(--dur);
}

.todo__row:first-child {
  border-top: 0;
}

.todo__row.is-focus {
  border-top-color: transparent;
  border-radius: 14px;
  background: linear-gradient(90deg, rgba(154, 230, 0, 0.14), rgba(154, 230, 0, 0.02));
}

.todo__check {
  display: grid;
  place-items: center;
  flex: none;
  width: 19px;
  height: 19px;
  border: 1px solid rgba(19, 26, 21, 0.2);
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.55);
  color: #1d2708;
  transition:
    background var(--dur),
    border-color var(--dur),
    transform var(--dur);
}

.todo__check:hover {
  border-color: var(--color-ink);
  transform: scale(1.08);
}

.todo__row.is-done .todo__check {
  border-color: var(--color-lime);
  background: var(--color-lime);
}

.todo__main {
  flex: 1;
  min-width: 0;
}

.todo__name {
  margin: 0;
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  font-size: 12.5px;
  font-weight: 550;
  line-height: 1.35;
  letter-spacing: -0.01em;
  color: var(--color-ink);
  word-break: keep-all;
  text-wrap: balance;
}

.todo__row.is-focus .todo__name {
  font-weight: 650;
}

.todo__meta {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 3px 0 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.todo__demo {
  flex: none;
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(154, 230, 0, 0.16);
  font-size: 7px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--color-lime-deep);
}

.todo__tag {
  flex: none;
  padding: 3px 7px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.34);
  box-shadow: inset 0 0 0 1px rgba(19, 26, 21, 0.08);
  font-size: 8.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: var(--color-ink-3);
}

.todo__row.is-focus .todo__tag {
  background: var(--color-lime-wash);
  box-shadow: inset 0 0 0 1px var(--color-lime-line);
  color: var(--color-lime-deep);
}

.todo__row.is-suggest .todo__tag {
  background: rgba(154, 230, 0, 0.13);
  box-shadow: none;
  color: var(--color-lime-deep);
}

.todo__go {
  display: grid;
  place-items: center;
  flex: none;
  width: 22px;
  height: 22px;
  border: 0;
  border-radius: 50%;
  background: transparent;
  color: var(--color-ink-3);
  transition:
    color var(--dur),
    background var(--dur),
    transform var(--dur);
}

.todo__go:hover {
  background: rgba(255, 255, 255, 0.6);
  color: var(--color-ink);
  transform: translateY(-1px);
}

.todo__row.is-done .todo__name {
  color: var(--color-ink-3);
  text-decoration: line-through;
  text-decoration-color: rgba(19, 26, 21, 0.28);
}

.todo__row.is-done {
  opacity: 0.62;
}

.todo__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--color-line-soft);
}

.todo__foot p {
  margin: 0;
  font-size: 9.5px;
  color: var(--color-ink-3);
}

.todo__foot button {
  flex: none;
  border: 0;
  background: transparent;
  font-size: 10.5px;
  font-weight: 600;
  color: var(--color-lime-deep);
  transition: color var(--dur);
}

.todo__foot button:hover {
  color: var(--color-ink);
}
</style>
