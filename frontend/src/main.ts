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

/**
 * 是否嵌在 HA 的 ingress 面板（iframe）里。
 *
 * HA 侧边栏面板（ingress）里页面套在 HA 自己的 iframe 中，状态栏和 HA
 * 顶栏已由外层让开；但 iOS 在 iframe 里仍会把 env(safe-area-inset-top)
 * 报成刘海高度（约 59px），`.app-header` 照着留白顶部会多出一大块空白。
 * 打上 is-embedded 后，style.css 把 --safe-top 按 0 处理；普通浏览器
 * 直开（顶层页面）不受影响。
 */
if (window.self !== window.top) {
  document.documentElement.classList.add('is-embedded')
}

createApp(App).mount('#app')
