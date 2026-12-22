<script setup lang="ts">
defineProps<{ exportUrl: string; busy: boolean }>()
const emit = defineEmits<{ importFile: [file: File] }>()

function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) emit('importFile', file)
  input.value = ''
}
</script>

<template>
  <div>
    <div class="section-title">Home Assistant 同步</div>
    <div class="card">
      <div class="item-title">汇总传感器</div>
      <div class="item-meta">
        写入 sensor.wardrobe_owned / wishlist / owned_value / total_wears，
        只同步统计汇总，不同步衣物明细，避免撑爆 recorder。
      </div>
      <div class="item-tags">在 HA 加载项配置里填 ha_url 与 ha_token，或授权 homeassistant_api 后自动走 Supervisor 代理。</div>
    </div>

    <div class="section-title">数据备份</div>
    <div class="card">
      <div class="item-title">导出 / 导入 JSON</div>
      <div class="item-meta">数据保存在加载项 /data/wardrobe.db。导入会全量替换现有衣物与打卡记录，请先导出备份。</div>
      <div class="item-actions">
        <a class="btn primary" :href="exportUrl" download="wardrobe-backup.json">导出备份</a>
        <label class="btn" :class="{ disabled: busy }">
          {{ busy ? '导入中…' : '选择备份文件导入' }}
          <input type="file" accept="application/json,.json" hidden :disabled="busy" @change="onFile" />
        </label>
      </div>
    </div>

    <div class="section-title">关于</div>
    <div class="card">
      <div class="item-meta">我的衣橱 · 0.1.0（框架版）</div>
      <div class="item-tags">Vue 3 PWA + aiohttp + SQLite · Home Assistant Add-on</div>
    </div>
  </div>
</template>
