<script setup lang="ts">
import { computed, ref } from 'vue'

const props = defineProps<{
  modelValue: string
  options: string[]
  placeholder?: string
}>()
const emit = defineEmits<{
  'update:modelValue': [value: string]
  create: [values: string[]]
}>()

const text = ref('')
const open = ref(false)
const box = ref<HTMLElement | null>(null)

function split(value: string): string[] {
  return String(value || '')
    .split(/[,，]/)
    .map((s) => s.trim())
    .filter(Boolean)
}

const selected = computed(() => split(props.modelValue))
const kw = computed(() => text.value.trim().toLowerCase())
const candidates = computed(() => {
  const list = props.options || []
  return list.filter(
    (o) => !selected.value.includes(o) && (!kw.value || o.toLowerCase().includes(kw.value)),
  )
})
const canCreate = computed(() => {
  const v = text.value.trim()
  return !!v && !(props.options || []).includes(v)
})

function add(values: string[]) {
  const clean = Array.from(new Set(values.map((v) => v.trim()).filter(Boolean)))
  if (!clean.length) return
  const next = Array.from(new Set([...selected.value, ...clean]))
  if (next.join(',') !== props.modelValue) emit('update:modelValue', next.join(','))
  const fresh = clean.filter((v) => !(props.options || []).includes(v))
  if (fresh.length) emit('create', fresh)
  text.value = ''
  open.value = true
}

function remove(value: string) {
  emit('update:modelValue', selected.value.filter((v) => v !== value).join(','))
}

function onInput(event: Event) {
  text.value = (event.target as HTMLInputElement).value
  open.value = true
}

function onEnter() {
  const parts = split(text.value)
  if (parts.length) add(parts)
}

function onBlur() {
  window.setTimeout(() => {
    if (!box.value?.contains(document.activeElement)) open.value = false
  }, 120)
}
</script>

<template>
  <div ref="box" class="combo">
    <div class="tag-box" @click="open = true">
      <span v-for="tag in selected" :key="tag" class="tag-chip">
        {{ tag }}
        <button type="button" title="移除" @mousedown.prevent="remove(tag)">×</button>
      </span>
      <input
        :value="text"
        :placeholder="selected.length ? '' : placeholder || '选择或输入新标签'"
        autocomplete="off"
        @input="onInput"
        @blur="onBlur"
        @keydown.enter.prevent="onEnter"
        @keydown.esc.stop="open = false"
      />
    </div>
    <div v-if="open && (candidates.length || canCreate)" class="combo-list">
      <button
        v-for="o in candidates"
        :key="o"
        type="button"
        class="combo-item"
        @mousedown.prevent="add([o])"
      >{{ o }}</button>
      <button
        v-if="canCreate"
        type="button"
        class="combo-item create"
        @mousedown.prevent="add([text.trim()])"
      >+ 新建标签「{{ text.trim() }}」</button>
    </div>
  </div>
</template>
