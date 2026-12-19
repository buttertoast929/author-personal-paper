<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { fetchAllPages } from "@/api/pagination";
import type { ArchiveCollection, ArchiveEntry } from "@/api/types";
import { archiveEntrySourceLabel, archiveEntryTypeLabel } from "@/utils/archiveEntries";
import {
  authorizationLabel,
  formatDateTime,
  formatHistoricalTime,
  moderationLabel,
} from "@/utils/format";

const route = useRoute();
const router = useRouter();
const collections = ref<ArchiveCollection[]>([]);
const entries = ref<ArchiveEntry[]>([]);
const loading = ref(true);
const error = ref("");
const selectedCollectionId = ref(String(route.query.collection_id ?? ""));
const newEntryLink = computed(() => ({
  name: "archive-entry-new",
  query: selectedCollectionId.value ? { collection_id: selectedCollectionId.value } : {},
}));

async function loadEntries(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const query = selectedCollectionId.value
      ? `?collection_id=${encodeURIComponent(selectedCollectionId.value)}`
      : "";
    entries.value = await fetchAllPages<ArchiveEntry>(`/admin/archive/entries${query}`);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "内容条目加载失败。";
  } finally {
    loading.value = false;
  }
}

async function applyFilter(): Promise<void> {
  await router.replace({
    name: "archive-entry-list",
    query: selectedCollectionId.value
      ? { collection_id: selectedCollectionId.value }
      : {},
  });
  await loadEntries();
}

onMounted(async () => {
  try {
    collections.value = await fetchAllPages<ArchiveCollection>("/admin/archive/collections");
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "漂流本列表加载失败。";
  }
  await loadEntries();
});

watch(
  () => route.query.collection_id,
  (value) => {
    const next = String(value ?? "");
    if (next !== selectedCollectionId.value) selectedCollectionId.value = next;
  },
);
</script>

<template>
  <section class="content-page archive-entries-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · CONTENT ENTRIES</p>
        <h1>内容条目管理</h1>
        <p class="page-lead">
          条目是整理单位，不是整页的机械拆行，也不是原声。可引用一页的一个分区、同页多分区或跨多页文字；
          每个条目的来源页、采用校对版本、作者显示名、审核与授权状态分别保留。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-library' }">返回档案工作台</RouterLink>
        <RouterLink class="button button--primary button--small" :to="newEntryLink">新建内容条目</RouterLink>
      </div>
    </header>

    <div class="form-card archive-entry-filter">
      <div class="field">
        <label for="entry-collection-filter">按漂流本筛选</label>
        <select id="entry-collection-filter" v-model="selectedCollectionId" @change="applyFilter">
          <option value="">全部漂流本</option>
          <option v-for="collection in collections" :key="collection.id" :value="collection.id">
            {{ collection.title }}（{{ collection.entry_count }} 条）
          </option>
        </select>
      </div>
      <p class="field-hint">显示 {{ entries.length }} 条。条目默认待审核、未授权；M2 不提供审核通过、授权登记或原声生成。</p>
    </div>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在读取内容条目……</p>
    <div v-else-if="entries.length === 0" class="empty-state">
      <h2>还没有内容条目</h2>
      <p>进入一本漂流本把档案页归入后，再新建条目并选择来源页/分区。</p>
      <RouterLink class="button button--primary button--small" :to="{ name: 'archive-library' }">去漂流本列表</RouterLink>
    </div>
    <div v-else class="archive-entry-cards">
      <article v-for="entry in entries" :key="entry.id" class="archive-entry-card">
        <div class="archive-entry-card__head">
          <div>
            <p class="eyebrow">{{ entry.entry_code }} · {{ archiveEntryTypeLabel(entry.entry_type) }}</p>
            <h3>{{ entry.author_display_name }}</h3>
            <p class="field-hint">漂流本：{{ entry.collection_title }} · 历史时间：{{ formatHistoricalTime(entry.historical_date) }}</p>
          </div>
          <div class="archive-entry-card__statuses">
            <span class="status-tag status-tag--warm">审核：{{ moderationLabel(entry.review_status) }}</span>
            <span class="status-tag status-tag--neutral">授权：{{ authorizationLabel(entry.authorization_status) }}</span>
          </div>
        </div>
        <p class="field-hint">来源：{{ archiveEntrySourceLabel(entry) }} · {{ entry.sources.length }} 个来源记录</p>
        <p class="archive-entry-card__excerpt">{{ entry.proofread_text || "（校对文字为空）" }}</p>
        <div class="action-row">
          <RouterLink class="button button--paper button--small" :to="{ name: 'archive-entry-edit', params: { id: entry.id } }">编辑条目与来源</RouterLink>
          <RouterLink class="button button--primary button--small" :to="{ name: 'archive-entry-origin', params: { id: entry.id } }">原声生成预览 / 关联</RouterLink>
          <span class="field-hint">更新于 {{ formatDateTime(entry.updated_at) }}</span>
        </div>
      </article>
    </div>
  </section>
</template>
