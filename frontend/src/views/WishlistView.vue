<script setup lang="ts">
import { computed, ref } from 'vue'
import { api } from '../api/client'
import type { Item, Options } from '../types'

const props = defineProps<{ items: Item[]; options: Options; loading: boolean }>()
const emit = defineEmits<{
  edit: [item: Item]
  remove: [item: Item]
  markOwned: [item: Item]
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
const filtered = computed(() => {
  const keyword = q.value.trim().toLowerCase()
  return props.items
    .filter((it) => !keyword || [it.name, it.brand, it.tags, it.note].join(' ').toLowerCase().includes(keyword))
    .sort((a, b) => b.priority - a.priority || b.price - a.price)
})
</script>

<template>
  <div>
    <div class="search-row">
      <input v-model="q" placeholder="搜索心愿单" />
    </div>

    <div v-if="loading" class="empty">加载中…</div>
    <div v-else-if="!filtered.length" class="empty">
      {{ items.length ? '没有符合条件的愿望' : '还没有想买的衣物，点右下角 + 记下来' }}
    </div>

    <div v-for="it in filtered" :key="it.id" class="card item-card">
      <img v-if="it.image_path" :src="api.imageUrl(it.image_path)" class="item-thumb" @error="onImgError" />
      <div v-else class="item-thumb empty-thumb">▣</div>
      <div class="item-info">
        <div class="item-title">{{ it.name }}</div>
        <div class="item-meta">
          <span v-if="it.category">{{ it.category }}</span>
          <span v-if="it.brand">{{ it.brand }}</span>
          <span v-if="it.price">预期 ¥{{ it.price }}</span>
          <span v-if="it.location">计划存放 · {{ it.location }}</span>
          <span>想要程度 {{ it.priority }}/5</span>
        </div>
        <div class="item-tags" v-if="it.link || it.note">
          {{ [it.link, it.note].filter(Boolean).join(' · ') }}
        </div>
        <div class="item-actions">
          <button class="btn small success" @click="emit('markOwned', it)">已购入</button>
          <button class="btn small" @click="emit('edit', it)">编辑</button>
          <label class="btn small">换图<input type="file" accept="image/*" hidden @change="onImageChange($event, it)" /></label>
          <button v-if="it.image_path" class="btn small" @click="emit('removeImage', it)">移除图片</button>
          <button class="btn small danger" @click="emit('remove', it)">删除</button>
        </div>
      </div>
    </div>
  </div>
</template>
