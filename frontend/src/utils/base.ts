/**
 * HA ingress 路径工具。
 *
 * 后端会按 X-Ingress-Path 把 index.html 里的 <base href="/"> 改成
 * <base href="/api/hassio_ingress/<token>/">，这里直接读它作为前缀，
 * 于是所有 API 请求在 ingress 下自动带上前缀，直连时前缀为 "/"。
 */
export function basePath(): string {
  const href = document.querySelector('base')?.getAttribute('href') || '/'
  return href.endsWith('/') ? href : `${href}/`
}

export function apiUrl(path: string): string {
  return `${basePath()}${path.replace(/^\/+/, '')}`
}
