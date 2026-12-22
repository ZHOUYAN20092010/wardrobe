<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from './api/client'
import type { Item, ItemStatus, Options, Stats } from './types'
import ItemForm from './components/ItemForm.vue'
import ClosetView from './views/ClosetView.vue'
import WishlistView from './views/WishlistView.vue'
import StatsView from './views/StatsView.vue'
import SettingsView from './views/SettingsView.vue'

type Tab = 'closet' | 'wishlist' | 'stats' | 'settings'

const tab = ref<Tab>('closet')
const items = ref<Item[]>([])
const stats = ref<Stats | null>(null)
const options = ref<Options>({
  statuses: [],
  categories: [],
  seasons: [],
  occasions: [],
  locations: [],
  values: {},
})
const loading = ref(true)
const busy = ref(false)
const toast = ref('')

const formOpen = ref(false)
const editingItem = ref<Item | null>(null)
const formStatus = ref<ItemStatus>('owned')

const ownedItems = computed(() => items.value.filter((i) => i.status === 'owned'))
const wishItems = computed(() => items.value.filter((i) => i.status === 'wishlist'))

let toastTimer: number | undefined
function notify(msg: string) {
  toast.value = msg
  window.clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => (toast.value = ''), 2200)
}

async function reload() {
  loading.value = true
  try {
    const [list, s, o] = await Promise.all([api.listItems(), api.stats(), api.options()])
    items.value = list.items
    stats.value = s
    options.value = o
  } catch (err) {
    notify((err as Error).message)
  } finally {
    loading.value = false
  }
}

async function onOptionCreate(field: string, value: string | string[]) {
  try {
    await api.addOptionValue(field, value)
    options.value = await api.options()
  } catch (err) {
    notify((err as Error).message)
  }
}

function openCreate(status: ItemStatus) {
  editingItem.value = null
  formStatus.value = status
  formOpen.value = true
}
function openEdit(item: Item) {
  editingItem.value = item
  formStatus.value = item.status
  formOpen.value = true
}

async function onSave(payload: Partial<Item>, imageFile: File | null, removeImage: boolean) {
  try {
    let saved: Item
    if (editingItem.value) {
      saved = await api.updateItem(editingItem.value.id, payload)
      notify('已保存')
    } else {
      saved = await api.createItem(payload)
      notify('已添加')
    }
    if (imageFile) {
      await api.uploadImage(saved.id, imageFile)
      notify('已保存并上传图片')
    } else if (removeImage && editingItem.value) {
      await api.removeImage(saved.id)
      notify('已移除图片')
    }
    formOpen.value = false
    await reload()
  } catch (err) {
    notify((err as Error).message)
  }
}

async function onUploadImage(item: Item, file: File) {
  try {
    await api.uploadImage(item.id, file)
    notify('图片已更新')
    await reload()
  } catch (err) {
    notify((err as Error).message)
  }
}

async function onRemoveImage(item: Item) {
  try {
    await api.removeImage(item.id)
    notify('已移除图片')
    await reload()
  } catch (err) {
    notify((err as Error).message)
  }
}

async function onRemove(item: Item) {
  if (!window.confirm(`确定删除「${item.name}」吗？`)) return
  try {
    await api.deleteItem(item.id)
    notify('已删除')
    await reload()
  } catch (err) {
    notify((err as Error).message)
  }
}

async function onWear(item: Item) {
  try {
    await api.addWearLog(item.id)
    notify(`已记录穿着：${item.name}`)
    await reload()
  } catch (err) {
    notify((err as Error).message)
  }
}

async function onTowish(item: Item) {
  try {
    await api.updateItem(item.id, { status: 'wishlist' })
    notify('已移到心愿单')
    await reload()
  } catch (err) {
    notify((err as Error).message)
  }
}

async function onMarkOwned(item: Item) {
  try {
    await api.markOwned(item.id)
    notify(`已转入衣橱：${item.name}`)
    await reload()
  } catch (err) {
    notify((err as Error).message)
  }
}

async function onImportFile(file: File) {
  busy.value = true
  try {
    const data = JSON.parse(await file.text())
    const result = await api.importBackup(data)
    notify(`已导入 ${result.imported_items} 件衣物`)
    await reload()
  } catch (err) {
    notify(`导入失败：${(err as Error).message}`)
  } finally {
    busy.value = false
  }
}

onMounted(reload)
</script>

<template>
  <div class="app-shell">
    <header class="app-header">
      <h1>{{ tab === 'closet' ? '我的衣橱' : tab === 'wishlist' ? '心愿单' : tab === 'stats' ? '统计' : '设置' }}</h1>
      <span class="sub">{{ ownedItems.length }} 件已拥有 · {{ wishItems.length }} 件想买</span>
    </header>

    <main class="app-main">
      <ClosetView
        v-if="tab === 'closet'"
        :items="ownedItems"
        :options="options"
        :loading="loading"
        @edit="openEdit"
        @remove="onRemove"
        @wear="onWear"
        @towish="onTowish"
        @upload-image="onUploadImage"
        @remove-image="onRemoveImage"
      />
      <WishlistView
        v-else-if="tab === 'wishlist'"
        :items="wishItems"
        :options="options"
        :loading="loading"
        @edit="openEdit"
        @remove="onRemove"
        @mark-owned="onMarkOwned"
        @upload-image="onUploadImage"
        @remove-image="onRemoveImage"
      />
      <StatsView v-else-if="tab === 'stats'" :stats="stats" :loading="loading" />
      <SettingsView
        v-else
        :export-url="api.exportUrl()"
        :busy="busy"
        @import-file="onImportFile"
      />
    </main>

    <button
      v-if="tab === 'closet' || tab === 'wishlist'"
      class="fab"
      :title="tab === 'wishlist' ? '添加想买的衣物' : '添加衣物'"
      @click="openCreate(tab === 'wishlist' ? 'wishlist' : 'owned')"
    >+</button>

    <nav class="tabbar">
      <button :class="{ active: tab === 'closet' }" @click="tab = 'closet'">
        <span class="ico">▣</span><span>衣橱</span>
      </button>
      <button :class="{ active: tab === 'wishlist' }" @click="tab = 'wishlist'">
        <span class="ico">♡</span><span>心愿单</span>
      </button>
      <button :class="{ active: tab === 'stats' }" @click="tab = 'stats'">
        <span class="ico">▤</span><span>统计</span>
      </button>
      <button :class="{ active: tab === 'settings' }" @click="tab = 'settings'">
        <span class="ico">⚙</span><span>设置</span>
      </button>
    </nav>

    <ItemForm
      v-if="formOpen"
      :item="editingItem"
      :status="formStatus"
      :options="options"
      @save="onSave"
      @close="formOpen = false"
      @options-changed="onOptionCreate"
    />

    <div v-if="toast" class="toast">{{ toast }}</div>
  </div>
</template>
