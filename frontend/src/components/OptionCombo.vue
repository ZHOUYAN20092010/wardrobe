<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = defineProps<{
  modelValue: string
  options: string[]
  placeholder?: string
}>()
const emit = defineEmits<{
  'update:modelValue': [value: string]
  create: [value: string]
}>()

const text = ref(props.modelValue || '')
const open = ref(false)
const box = ref<HTMLElement | null>(null)

watch(
  () => props.modelValue,
  (v) => {
    if (v !== text.value) text.value = v || ''
  },
)

const kw = computed(() => text.value.trim().toLowerCase())
const candidates = computed(() => {
  const list = props.options || []
  return kw.value ? list.filter((o) => o.toLowerCase().includes(kw.value)) : list
})
const canCreate = computed(() => {
  const v = text.value.trim()
  return !!v && !(props.options || []).includes(v)
})

function onInput(event: Event) {
  text.value = (event.target as HTMLInputElement).value
  emit('update:modelValue', text.value)
  open.value = true
}

function select(value: string) {
  text.value = value
  emit('update:modelValue', value)
  open.value = false
}

function create(value?: string) {
  const v = (value ?? text.value).trim()
  if (!v) return
  const exists = (props.options || []).includes(v)
  text.value = v
  emit('update:modelValue', v)
  if (!exists) emit('create', v)
  open.value = false
}

function onEnter() {
  const match = candidates.value.find((o) => o.toLowerCase() === kw.value)
  if (match) select(match)
  else create()
}

function clear() {
  text.value = ''
  emit('update:modelValue', '')
  open.value = true
}

function onBlur() {
  window.setTimeout(() => {
    if (!box.value?.contains(document.activeElement)) open.value = false
  }, 120)
}
</script>

<template>
  <div ref="box" class="combo">
    <div class="combo-input">
      <input
        :value="text"
        :placeholder="placeholder || '选择或输入新建'"
        autocomplete="off"
        @focus="open = true"
        @input="onInput"
        @blur="onBlur"
        @keydown.enter.prevent="onEnter"
        @keydown.esc.stop="open = false"
      />
      <button v-if="text" type="button" class="combo-clear" title="清空" @mousedown.prevent="clear">×</button>
    </div>
    <div v-if="open && (candidates.length || canCreate)" class="combo-list">
      <button
        v-for="o in candidates"
        :key="o"
        type="button"
        class="combo-item"
        :class="{ on: o === text }"
        @mousedown.prevent="select(o)"
      >{{ o }}</button>
      <button
        v-if="canCreate"
        type="button"
        class="combo-item create"
        @mousedown.prevent="create()"
      >+ 新建「{{ text.trim() }}」</button>
    </div>
  </div>
</template>
