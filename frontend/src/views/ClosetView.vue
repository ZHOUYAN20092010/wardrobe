<script setup lang="ts">
import { computed, ref } from 'vue'
import { api } from '../api/client'
import type { Item, Options } from '../types'

const props = defineProps<{ items: Item[]; options: Options; loading: boolean }>()
const emit = defineEmits<{
  edit: [item: Item]
  remove: [item: Item]
  wear: [item: Item]
  towish: [item: Item]
  uploadImage: [item: Item, file: File]
  removeImage: [item: Item]
}>()

function onImageChange(event: Event, item: Item) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) emit('uploadImage', item, file)
  input.value = ''
}
function onImgError(event: Event) {
  ;(event.target as HTMLElement).style.display = 'none'
}

const q = ref('')
const category = ref('')
const season = ref('')
const location = ref('')

const locations = computed(
  () => props.options.values?.locations ?? props.options.locations ?? [],
)

const filtered = computed(() => {
  const keyword = q.value.trim().toLowerCase()
  return props.items.filter((it) => {
    if (category.value && it.category !== category.value) return false
    if (season.value && !it.season.split(',').includes(season.value)) return false
    if (location.value && it.location !== location.value) return false
    if (keyword) {
      const hay = [it.name, it.brand, it.tags, it.note, it.subcategory, it.location]
        .join(' ')
        .toLowerCase()
      if (!hay.includes(keyword)) return false
    }
    return true
  })
})
</script>

<template>
  <div>
    <div class="search-row">
      <input v-model="q" placeholder="搜索名称 / 品牌 / 标签" />
      <select v-model="category">
        <option value="">全部类别</option>
        <option v-for="c in options.categories" :key="c" :value="c">{{ c }}</option>
      </select>
      <select v-model="season">
        <option value="">全部季节</option>
        <option v-for="s in options.seasons" :key="s" :value="s">{{ s }}</option>
      </select>
      <select v-model="location">
        <option value="">全部地点</option>
        <option v-for="l in locations" :key="l" :value="l">{{ l }}</option>
      </select>
    </div>

    <div v-if="loading" class="empty">加载中…</div>
    <div v-else-if="!filtered.length" class="empty">
      {{ items.length ? '没有符合条件的衣物' : '衣橱还是空的，点右下角 + 添加第一件吧' }}
    </div>

    <div v-for="it in filtered" :key="it.id" class="card item-card">
      <img v-if="it.image_path" :src="api.imageUrl(it.image_path)" class="item-thumb" @error="onImgError" />
      <div v-else class="item-thumb empty-thumb">▣</div>
      <div class="item-info">
        <div class="item-title">{{ it.name }}</div>
        <div class="item-meta">
          <span v-if="it.category">{{ it.category }}<template v-if="it.subcategory"> · {{ it.subcategory }}</template></span>
          <span v-if="it.brand">{{ it.brand }}</span>
          <span v-if="it.size">尺码 {{ it.size }}</span>
          <span v-if="it.price">¥{{ it.price }}</span>
          <span v-if="it.location">存放 · {{ it.location }}</span>
          <span>穿过 {{ it.wear_count }} 次</span>
        </div>
        <div class="item-tags" v-if="it.season || it.tags || it.note">
          {{ [it.season, it.tags, it.note].filter(Boolean).join(' · ') }}
        </div>
        <div class="item-actions">
          <button class="btn small primary" @click="emit('wear', it)">今日穿着 +1</button>
          <button class="btn small" @click="emit('edit', it)">编辑</button>
          <label class="btn small">换图<input type="file" accept="image/*" hidden @change="onImageChange($event, it)" /></label>
          <button v-if="it.image_path" class="btn small" @click="emit('removeImage', it)">移除图片</button>
          <button class="btn small" @click="emit('towish', it)">移到心愿单</button>
          <button class="btn small danger" @click="emit('remove', it)">删除</button>
        </div>
      </div>
    </div>
  </div>
</template>
