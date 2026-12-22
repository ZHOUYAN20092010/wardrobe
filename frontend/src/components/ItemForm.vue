<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { api } from '../api/client'
import type { Item, ItemStatus, Options } from '../types'
import OptionCombo from './OptionCombo.vue'
import TagPicker from './TagPicker.vue'

const props = defineProps<{
  item: Item | null
  status: ItemStatus
  options: Options
}>()
const emit = defineEmits<{
  save: [payload: Partial<Item>, imageFile: File | null, removeImage: boolean]
  close: []
  optionsChanged: [field: string, value: string | string[]]
}>()

function opts(key: string, fallback: string[] = []): string[] {
  return props.options.values?.[key] ?? (props.options as unknown as Record<string, string[]>)[key] ?? fallback
}

function onCreateOption(field: string, value: string | string[]) {
  emit('optionsChanged', field, value)
}

const form = reactive<Record<string, any>>({})
const imageFile = ref<File | null>(null)
const previewUrl = ref('')
const removeImage = ref(false)

const displayImage = computed(() => {
  if (imageFile.value) return previewUrl.value
  if (removeImage.value) return ''
  return props.item?.image_path ? api.imageUrl(props.item.image_path) : ''
})

function clearPreview() {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = ''
  imageFile.value = null
}

function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  clearPreview()
  removeImage.value = false
  if (file) {
    imageFile.value = file
    previewUrl.value = URL.createObjectURL(file)
  }
  input.value = ''
}

function clearImage() {
  clearPreview()
  removeImage.value = true
}

function reset() {
  clearPreview()
  removeImage.value = false
  const it = props.item
  Object.keys(form).forEach((k) => delete form[k])
  Object.assign(form, {
    name: it?.name ?? '',
    status: it?.status ?? props.status,
    category: it?.category ?? '',
    subcategory: it?.subcategory ?? '',
    brand: it?.brand ?? '',
    color: it?.color ?? '',
    size: it?.size ?? '',
    season: it?.season ?? '',
    occasion: it?.occasion ?? '',
    location: it?.location ?? '',
    price: it?.price ?? 0,
    currency: it?.currency ?? 'CNY',
    purchase_date: it?.purchase_date ?? '',
    source: it?.source ?? '',
    link: it?.link ?? '',
    tags: it?.tags ?? '',
    priority: it?.priority ?? 3,
    rating: it?.rating ?? 0,
    wear_count: it?.wear_count ?? 0,
    note: it?.note ?? '',
  })
}
reset()
watch(() => [props.item, props.status], reset)
onBeforeUnmount(clearPreview)

function seasons(): string[] {
  return String(form.season || '').split(',').map((s) => s.trim()).filter(Boolean)
}
function toggleSeason(season: string) {
  const list = seasons()
  const idx = list.indexOf(season)
  if (idx >= 0) list.splice(idx, 1)
  else list.push(season)
  form.season = list.join(',')
}
function submit() {
  if (!String(form.name || '').trim()) return
  emit('save', {
    ...form,
    price: Number(form.price) || 0,
    priority: Number(form.priority) || 3,
    rating: Number(form.rating) || 0,
    wear_count: Number(form.wear_count) || 0,
  }, imageFile.value, removeImage.value)
}
</script>

<template>
  <div class="modal-mask" @click.self="emit('close')">
    <div class="modal">
      <div class="modal-head">
        <h2>{{ item ? '编辑衣物' : status === 'wishlist' ? '加入心愿单' : '添加衣物' }}</h2>
        <button class="modal-close" @click="emit('close')">×</button>
      </div>

      <div class="photo-row">
        <img v-if="displayImage" :src="displayImage" class="photo-preview" alt="衣物图片" />
        <div v-else class="photo-placeholder">暂无图片</div>
        <div class="photo-actions">
          <label class="btn small primary">
            选择图片
            <input type="file" accept="image/*" hidden @change="onFile" />
          </label>
          <button v-if="displayImage" type="button" class="btn small danger" @click="clearImage">移除</button>
          <div class="photo-hint">JPG / PNG / WebP / GIF，≤ 8MB</div>
        </div>
      </div>

      <div class="form-section">基本信息</div>
      <div class="form-grid">
        <div class="field full">
          <label>名称 *</label>
          <input v-model="form.name" placeholder="例如：优衣库 U 系列宽松衬衫" />
        </div>
        <div class="field">
          <label>类别</label>
          <OptionCombo
            v-model="form.category"
            :options="opts('categories', options.categories)"
            placeholder="选择或新建类别"
            @create="(v) => onCreateOption('category', v)"
          />
        </div>
        <div class="field">
          <label>子类</label>
          <OptionCombo
            v-model="form.subcategory"
            :options="opts('subcategories')"
            placeholder="衬衫 / T恤 / 牛仔裤"
            @create="(v) => onCreateOption('subcategory', v)"
          />
        </div>
        <div class="field">
          <label>品牌</label>
          <OptionCombo
            v-model="form.brand"
            :options="opts('brands')"
            placeholder="选择或新建品牌"
            @create="(v) => onCreateOption('brand', v)"
          />
        </div>
        <div class="field">
          <label>颜色</label>
          <OptionCombo
            v-model="form.color"
            :options="opts('colors')"
            placeholder="选择或新建颜色"
            @create="(v) => onCreateOption('color', v)"
          />
        </div>
        <div class="field">
          <label>尺码</label>
          <OptionCombo
            v-model="form.size"
            :options="opts('sizes')"
            placeholder="M / L / 42"
            @create="(v) => onCreateOption('size', v)"
          />
        </div>
        <div class="field">
          <label>场合</label>
          <OptionCombo
            v-model="form.occasion"
            :options="opts('occasions', options.occasions)"
            placeholder="选择或新建场合"
            @create="(v) => onCreateOption('occasion', v)"
          />
        </div>
        <div class="field">
          <label>存放地点</label>
          <OptionCombo
            v-model="form.location"
            :options="opts('locations', options.locations)"
            placeholder="选择或新建存放地点"
            @create="(v) => onCreateOption('location', v)"
          />
        </div>
        <div class="field full">
          <label>适合季节（可多选）</label>
          <div class="chips">
            <button
              v-for="s in options.seasons"
              :key="s"
              type="button"
              class="chip"
              :class="{ on: seasons().includes(s) }"
              @click="toggleSeason(s)"
            >{{ s }}</button>
          </div>
        </div>
      </div>

      <div class="form-section">{{ form.status === 'wishlist' ? '心愿单信息' : '购买与穿着' }}</div>
      <div class="form-grid">
        <div class="field">
          <label>{{ form.status === 'wishlist' ? '预期价格 (¥)' : '购入价格 (¥)' }}</label>
          <input v-model.number="form.price" type="number" min="0" step="0.01" />
        </div>
        <div class="field" v-if="form.status === 'wishlist'">
          <label>想要程度 1-5</label>
          <input v-model.number="form.priority" type="number" min="1" max="5" />
        </div>
        <div class="field full" v-if="form.status === 'wishlist'">
          <label>商品链接</label>
          <input v-model="form.link" placeholder="https://" />
        </div>
        <template v-else>
          <div class="field">
            <label>购入日期</label>
            <input v-model="form.purchase_date" type="date" />
          </div>
          <div class="field">
            <label>购买渠道</label>
            <OptionCombo
              v-model="form.source"
              :options="opts('sources')"
              placeholder="店铺 / 平台"
              @create="(v) => onCreateOption('source', v)"
            />
          </div>
          <div class="field">
            <label>满意度 0-5</label>
            <input v-model.number="form.rating" type="number" min="0" max="5" />
          </div>
          <div class="field">
            <label>穿着次数</label>
            <input v-model.number="form.wear_count" type="number" min="0" />
          </div>
        </template>
        <div class="field full">
          <label>标签（回车添加，可新建）</label>
          <TagPicker
            v-model="form.tags"
            :options="opts('tags')"
            placeholder="基础款 / 百搭 / 显瘦"
            @create="(vals) => onCreateOption('tags', vals)"
          />
        </div>
        <div class="field full">
          <label>备注</label>
          <textarea v-model="form.note" placeholder="搭配想法 / 面料 / 待补信息"></textarea>
        </div>
      </div>

      <div class="modal-foot">
        <button class="btn" @click="emit('close')">取消</button>
        <button class="btn primary" :disabled="!String(form.name || '').trim()" @click="submit">
          保存
        </button>
      </div>
    </div>
  </div>
</template>
