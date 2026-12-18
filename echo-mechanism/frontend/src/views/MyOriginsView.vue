<script setup lang="ts">
import { onMounted, ref } from "vue";

import { apiRequest } from "@/api/client";
import type { MyOriginListResponse, OriginDetail } from "@/api/types";
import {
  authorizationLabel,
  formatDateTime,
  formatHistoricalTime,
  lifecycleLabel,
  moderationLabel,
  statusTone,
  visibilityLabel,
} from "@/utils/format";

const items = ref<OriginDetail[]>([]);
const loading = ref(true);
const error = ref("");

function statusesFor(origin: OriginDetail) {
  const management = origin.management;
  if (!management) return [];
  return [
    {
      key: "lifecycle",
      label: `状态：${lifecycleLabel(management.lifecycle_status)}`,
      tone: statusTone(management.lifecycle_status),
    },
    {
      key: "moderation",
      label: `审核：${moderationLabel(management.moderation_status)}`,
      tone: statusTone(management.moderation_status),
    },
    {
      key: "authorization",
      label: `授权：${authorizationLabel(management.authorization_status)}`,
      tone: statusTone(management.authorization_status),
    },
  ];
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    items.value = (await apiRequest<MyOriginListResponse>("/origins/mine?limit=100")).items;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "我的原声加载失败。";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">我的回声档案 · MY ORIGINS</p>
        <h1>我的原声</h1>
        <p class="page-lead">这里包含你的私有、待审核、被退回、已公开与已归档原声。状态不同，是因为审核、授权与时间各自独立。</p>
      </div>
      <RouterLink class="button button--primary" :to="{ name: 'new-origin' }">＋ 留下新原声</RouterLink>
    </header>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在整理你的信笺……</p>
    <div v-else-if="items.length === 0" class="empty-state">
      <span aria-hidden="true">✎</span>
      <h2>还没有写下原声</h2>
      <p>从一段记住的文字开始。它默认只属于你，是否公开由你之后的授权和审核共同决定。</p>
      <RouterLink class="button button--primary" :to="{ name: 'new-origin' }">留下第一段原声</RouterLink>
    </div>
    <div v-else class="stack-list">
      <article v-for="origin in items" :key="origin.id" class="list-card">
        <div class="list-card__head">
          <div>
            <h2>
              <RouterLink :to="{ name: 'origin-detail', params: { id: origin.id } }">{{ origin.title }}</RouterLink>
            </h2>
            <p class="muted-text">写于历史 {{ formatHistoricalTime(origin.content_time) }} · 存入 {{ formatDateTime(origin.created_at) }}</p>
          </div>
          <div class="status-row">
            <span v-for="status in statusesFor(origin)" :key="status.key" class="status-tag" :class="`status-tag--${status.tone}`">{{ status.label }}</span>
          </div>
        </div>
        <p class="list-card__excerpt">{{ origin.excerpt }}</p>
        <div class="list-card__footer">
          <div class="status-row">
            <span class="status-tag status-tag--neutral">范围：{{ visibilityLabel(origin.management?.visibility ?? "") }}</span>
            <span v-if="origin.is_anonymous" class="status-tag status-tag--warm">匿名显示</span>
            <span class="muted-text">{{ origin.echo_count }} 条可见回声</span>
          </div>
          <div class="action-row">
            <RouterLink class="button button--paper button--small" :to="{ name: 'origin-detail', params: { id: origin.id } }">查看与管理</RouterLink>
            <RouterLink v-if="origin.can_manage && origin.management?.lifecycle_status === 'active'" class="button button--quiet button--small" :to="{ name: 'edit-origin', params: { id: origin.id } }">编辑</RouterLink>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>
