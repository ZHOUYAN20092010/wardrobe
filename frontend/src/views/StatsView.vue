<script setup lang="ts">
import type { Stats } from '../types'

defineProps<{ stats: Stats | null; loading: boolean }>()
</script>

<template>
  <div>
    <div v-if="loading || !stats" class="empty">加载中…</div>
    <template v-else>
      <div class="stat-grid">
        <div class="stat-box"><div class="num">{{ stats.owned_count }}</div><div class="label">已拥有（件）</div></div>
        <div class="stat-box"><div class="num">{{ stats.wishlist_count }}</div><div class="label">心愿单（件）</div></div>
        <div class="stat-box"><div class="num">¥{{ stats.owned_value }}</div><div class="label">衣橱总价值</div></div>
        <div class="stat-box"><div class="num">¥{{ stats.wishlist_value }}</div><div class="label">心愿单预算</div></div>
        <div class="stat-box"><div class="num">{{ stats.total_wears }}</div><div class="label">累计穿着（次）</div></div>
        <div class="stat-box"><div class="num">{{ stats.never_worn }}</div><div class="label">还没穿过</div></div>
      </div>

      <div class="section-title">分类分布（已拥有）</div>
      <div class="card">
        <div v-if="!Object.keys(stats.by_category).length" class="empty" style="padding: 16px">暂无数据</div>
        <div v-for="(count, name) in stats.by_category" :key="name" class="bar-row">
          <span class="name">{{ name }}</span>
          <div class="bar-track">
            <div class="bar-fill" :style="{ width: `${(count / Math.max(1, stats.owned_count)) * 100}%` }"></div>
          </div>
          <span class="num">{{ count }}</span>
        </div>
      </div>

      <div class="section-title">存放地点分布（已拥有）</div>
      <div class="card">
        <div v-if="!Object.keys(stats.by_location || {}).length" class="empty" style="padding: 16px">暂无数据</div>
        <div v-for="(count, name) in stats.by_location" :key="name" class="bar-row">
          <span class="name">{{ name }}</span>
          <div class="bar-track">
            <div class="bar-fill" :style="{ width: `${(count / Math.max(1, stats.owned_count)) * 100}%` }"></div>
          </div>
          <span class="num">{{ count }}</span>
        </div>
      </div>

      <div class="section-title">季节分布（已拥有，可多季）</div>
      <div class="card">
        <div v-if="!Object.keys(stats.by_season).length" class="empty" style="padding: 16px">暂无数据</div>
        <div v-for="(count, name) in stats.by_season" :key="name" class="bar-row">
          <span class="name">{{ name }}</span>
          <div class="bar-track">
            <div class="bar-fill" :style="{ width: `${(count / Math.max(1, stats.owned_count)) * 100}%` }"></div>
          </div>
          <span class="num">{{ count }}</span>
        </div>
      </div>

      <div class="section-title">最想买</div>
      <div class="card" v-if="!stats.top_wishlist.length" style="color: var(--text-2)">心愿单还是空的</div>
      <div v-for="it in stats.top_wishlist" :key="it.id" class="card">
        <div class="item-title">{{ it.name }}</div>
        <div class="item-meta">
          <span v-if="it.brand">{{ it.brand }}</span>
          <span v-if="it.price">预期 ¥{{ it.price }}</span>
          <span>想要程度 {{ it.priority }}/5</span>
        </div>
      </div>
    </template>
  </div>
</template>
