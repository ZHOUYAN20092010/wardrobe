import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 资源全部用相对路径，由后端按 X-Ingress-Path 注入 <base href> 适配 HA ingress
export default defineConfig({
  base: './',
  plugins: [vue()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8103',
        changeOrigin: true,
      },
      '/health': 'http://127.0.0.1:8103',
    },
  },
})
