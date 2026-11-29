/**
 * 演示数据统一出口（裁决 §三-5）：唯一数据源在 `src/mocks/demo.ts`。
 * 现有页面继续从这里导入，阶段 2 改页面时再按 `VITE_USE_MOCK` 动态加载。
 */
export * from '@/mocks/demo'
