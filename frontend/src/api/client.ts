import { apiUrl } from '../utils/base'
import type { Item, Options, Stats, WearLog } from '../types'

async function parseResponse<T>(resp: Response): Promise<T> {
  const text = await resp.text()
  let data: unknown = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    throw new Error(`服务器返回了非 JSON 响应（${resp.status}）`)
  }
  if (!resp.ok) {
    const message =
      data && typeof data === 'object' && 'error' in data
        ? String((data as { error: unknown }).error)
        : `请求失败（${resp.status}）`
    throw new Error(message)
  }
  return data as T
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { ...(init?.headers as Record<string, string>) }
  if (init?.body && !(init.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
  }
  const resp = await fetch(apiUrl(path), { ...init, headers })
  return parseResponse<T>(resp)
}

export const api = {
  options: () => request<Options>('/api/options'),
  addOptionValue: (field: string, value: string | string[]) =>
    request<{ field: string; values: string[] }>('/api/options/values', {
      method: 'POST',
      body: JSON.stringify({ field, value }),
    }),
  stats: () => request<Stats>('/api/stats'),

  listItems: (params: Record<string, string> = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString()
    return request<{ items: Item[]; total: number }>(`/api/items${qs ? `?${qs}` : ''}`)
  },
  getItem: (id: number) => request<Item>(`/api/items/${id}`),
  createItem: (payload: Partial<Item>) =>
    request<Item>('/api/items', { method: 'POST', body: JSON.stringify(payload) }),
  updateItem: (id: number, payload: Partial<Item>) =>
    request<Item>(`/api/items/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  markOwned: (id: number, payload: Partial<Item> = {}) =>
    request<Item>(`/api/items/${id}/mark-owned`, { method: 'POST', body: JSON.stringify(payload) }),
  deleteItem: (id: number) => request<{ deleted: boolean }>(`/api/items/${id}`, { method: 'DELETE' }),
  uploadImage: (id: number, file: File) => {
    const form = new FormData()
    form.append('image', file)
    return request<Item>(`/api/items/${id}/image`, { method: 'POST', body: form })
  },
  removeImage: (id: number) =>
    request<Item>(`/api/items/${id}/image`, { method: 'DELETE' }),
  imageUrl: (filename: string) => apiUrl(`/api/images/${encodeURIComponent(filename)}`),

  listWearLogs: (itemId = 0) =>
    request<WearLog[]>(`/api/wear-logs${itemId ? `?item_id=${itemId}` : ''}`),
  addWearLog: (itemId: number, note = '') =>
    request<WearLog>('/api/wear-logs', {
      method: 'POST',
      body: JSON.stringify({ item_id: itemId, note }),
    }),
  deleteWearLog: (id: number) =>
    request<{ deleted: boolean }>(`/api/wear-logs/${id}`, { method: 'DELETE' }),

  exportUrl: () => apiUrl('/api/export'),
  importBackup: (payload: unknown) =>
    request<{ imported_items: number; imported_wear_logs: number }>('/api/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}
