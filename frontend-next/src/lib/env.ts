/**
 * 构建期开关：默认走真实接口，只有显式 VITE_USE_MOCK=true 才允许演示数据兜底。
 * 阶段 0 先固定约定，页面层的动态导入与生产 tree-shake 在阶段 2 随页面改写落地。
 */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
