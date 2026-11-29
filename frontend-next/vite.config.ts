import { fileURLToPath, URL } from 'node:url'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

// 设计 Demo：独立端口 5274，只读代理本机后端，不接主站路由。
const apiTarget = process.env.VITE_API_TARGET || 'http://127.0.0.1:8000'
const emptyDemo = fileURLToPath(new URL('./src/mocks/empty.ts', import.meta.url))

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const useMock = env.VITE_USE_MOCK === 'true' || process.env.VITE_USE_MOCK === 'true'

  return {
    plugins: [vue(), tailwindcss()],
    resolve: {
      alias: [
        // 生产构建且未开 mock：真实演示数据整块 tree-shake（裁决 §三-5）。
        ...(command === 'build' && !useMock
          ? [{ find: /^@\/lib\/demo$/, replacement: emptyDemo }]
          : []),
        { find: '@', replacement: '/src' },
      ],
    },
    server: {
      host: '0.0.0.0',
      port: 5274,
      strictPort: true,
      proxy: {
        '/api': {
          target: apiTarget,
          changeOrigin: true,
          // SSE 关键：反向代理不能缓冲/压缩事件流（补充包 §2.3）。
          configure: (proxy) => {
            proxy.on('proxyRes', (res) => {
              res.headers['cache-control'] = 'no-cache, no-transform'
            })
          },
        },
        '/health': { target: apiTarget, changeOrigin: true },
      },
    },
    build: { outDir: 'dist', target: 'es2020' },
  }
})
