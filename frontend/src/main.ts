import { createApp } from 'vue'
import App from './App.vue'
import './style.css'

// 注册 manifest（PWA）。service worker 留待后续优化时接入，先保证基础可运行。
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => {
    const href = document.querySelector('base')?.getAttribute('href') || './'
    navigator.serviceWorker.register(`${href}sw.js`).catch(() => {
      // 没有 sw.js 时不阻塞主流程
    })
  })
}

createApp(App).mount('#app')
