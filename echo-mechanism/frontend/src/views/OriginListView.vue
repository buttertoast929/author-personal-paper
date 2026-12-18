<script setup lang="ts">
import { onMounted, ref } from "vue";

import { apiRequest } from "@/api/client";
import type { OriginListResponse, OriginSummary } from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import { authorLabel, formatDateTime, formatHistoricalTime } from "@/utils/format";

const auth = useAuthStore();
const items = ref<OriginSummary[]>([]);
const total = ref(0);
const offset = ref(0);
const limit = 12;
const loading = ref(true);
const error = ref("");

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const data = await apiRequest<OriginListResponse>(`/origins?limit=${limit}&offset=${offset.value}`);
    items.value = data.items;
    total.value = data.total;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "公开原声加载失败。";
  } finally {
    loading.value = false;
  }
}

async function go(delta: number): Promise<void> {
  offset.value = Math.max(0, offset.value + delta);
  await load();
}

onMounted(load);
</script>

<template>
  <section class="content-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">寻找一段回声 · PUBLIC ORIGINS</p>
        <h1>公开的原声</h1>
        <p class="page-lead">
          只有同时获得作者明确授权、通过人工审核、已经抵达计划公开时间，并且仍处于有效状态的原声，
          才会出现在这里。私有与指定成员可见的内容不会进入公开列表。
        </p>
      </div>
      <RouterLink
        v-if="auth.isAuthenticated"
        class="button button--primary"
        :to="{ name: 'new-origin' }"
      >
        留下我的原声
      </RouterLink>
      <RouterLink
        v-else
        class="button button--paper"
        :to="{ name: 'login', query: { redirect: '/origins/new' } }"
      >
        登录后留下原声
      </RouterLink>
    </header>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在翻找公开的原声……</p>

    <div v-else-if="items.length === 0" class="empty-state">
      <span aria-hidden="true">✉</span>
      <h2>这里还没有公开的原声</h2>
      <p>一段文字要经过授权、审核与公开时间，才会被放在这里。你可以成为第一个留下声音的人。</p>
    </div>

    <div v-else class="origin-grid">
      <article v-for="origin in items" :key="origin.id" class="origin-card">
        <div class="origin-card__meta">
          <span>{{ formatHistoricalTime(origin.content_time) }}</span>
          <span v-if="origin.is_anonymous" class="status-tag status-tag--warm">匿名</span>
        </div>
        <h2>
          <RouterLink :to="{ name: 'origin-detail', params: { id: origin.id } }">
            {{ origin.title }}
          </RouterLink>
        </h2>
        <p class="origin-card__excerpt">{{ origin.excerpt }}</p>
        <div v-if="origin.tags.length" class="tag-row">
          <span v-for="tag in origin.tags" :key="tag" class="tag-chip">#{{ tag }}</span>
        </div>
        <div class="origin-card__footer">
          <span>{{ authorLabel(origin.author, origin.is_anonymous) }}</span>
          <span>{{ origin.echo_count }} 条回声</span>
        </div>
        <div class="origin-card__bottom">
          <span>公开于 {{ formatDateTime(origin.published_at) }}</span>
          <RouterLink class="inline-link inline-link--small" :to="{ name: 'origin-detail', params: { id: origin.id } }">
            读这封信 <span aria-hidden="true">→</span>
          </RouterLink>
        </div>
      </article>
    </div>

    <div v-if="!loading && total > limit" class="pagination">
      <button class="button button--paper" type="button" :disabled="offset === 0" @click="go(-limit)">
        ← 上一页
      </button>
      <span>第 {{ Math.floor(offset / limit) + 1 }} 页 · 共 {{ total }} 段原声</span>
      <button class="button button--paper" type="button" :disabled="offset + limit >= total" @click="go(limit)">
        下一页 →
      </button>
    </div>
  </section>
</template>
