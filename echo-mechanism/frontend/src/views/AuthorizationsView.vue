<script setup lang="ts">
import { onMounted, ref } from "vue";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  Authorization,
  AuthorizationListResponse,
  OriginDetail,
} from "@/api/types";
import {
  authorizationLabel,
  formatDateTime,
  moderationLabel,
  statusTone,
  visibilityLabel,
} from "@/utils/format";

const origins = ref<OriginDetail[]>([]);
const loading = ref(true);
const error = ref("");
const message = ref("");
const busyId = ref("");
const expandedId = ref("");
const histories = ref<Record<string, Authorization[]>>({});

async function load(): Promise<void> {
  try {
    origins.value = await fetchAllPages<OriginDetail>("/origins/mine", 100);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "授权信息加载失败。";
  } finally {
    loading.value = false;
  }
}

async function toggleHistory(origin: OriginDetail): Promise<void> {
  if (expandedId.value === origin.id) {
    expandedId.value = "";
    return;
  }
  expandedId.value = origin.id;
  try {
    const data = await apiRequest<AuthorizationListResponse>(`/origins/${origin.id}/authorizations`);
    histories.value = { ...histories.value, [origin.id]: data.items };
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "授权历史加载失败。";
  }
}

async function grant(origin: OriginDetail): Promise<void> {
  busyId.value = origin.id;
  error.value = "";
  message.value = "";
  try {
    await apiRequest(`/origins/${origin.id}/authorizations`, {
      method: "POST",
      body: { scope: "public_display", evidence_ref: "网页内作者明确确认" },
    });
    message.value = `已确认《${origin.title}》的公开授权。它仍需要审核通过并到达计划公开时间才可公开。`;
    await load();
    if (expandedId.value === origin.id) {
      const data = await apiRequest<AuthorizationListResponse>(`/origins/${origin.id}/authorizations`);
      histories.value = { ...histories.value, [origin.id]: data.items };
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "授权确认失败。";
  } finally {
    busyId.value = "";
  }
}

async function revoke(origin: OriginDetail): Promise<void> {
  if (!window.confirm(`撤回《${origin.title}》的公开授权后，它会立即停止公开展示。确定撤回吗？`)) return;
  busyId.value = origin.id;
  error.value = "";
  message.value = "";
  try {
    await apiRequest(`/origins/${origin.id}/authorizations/revoke`, {
      method: "POST",
      body: { scope: "public_display", reason: "作者在授权管理页面撤回" },
    });
    message.value = `《${origin.title}》的公开授权已撤回，公开访问已立即停止。`;
    await load();
    if (expandedId.value === origin.id) {
      const data = await apiRequest<AuthorizationListResponse>(`/origins/${origin.id}/authorizations`);
      histories.value = { ...histories.value, [origin.id]: data.items };
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "授权撤回失败。";
  } finally {
    busyId.value = "";
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page content-page--narrow">
    <p class="eyebrow">授权先于展示 · AUTHORIZATIONS</p>
    <h1>授权管理</h1>
    <p class="page-lead">
      公开授权是作者明确作出的同意，不是“文件存在”“已经上传”或“保存成功”。确认授权后仍需审核通过并到时间；
      撤回授权会立即停止公开展示，并保留撤回记录。
    </p>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在查看授权记录……</p>
    <div v-else-if="origins.length === 0" class="empty-state">
      <span aria-hidden="true">◇</span>
      <h2>还没有可以授权的原声</h2>
      <p>先写下一段自己的原声，再回来决定是否把它交给时间与读者。</p>
      <RouterLink class="button button--primary" :to="{ name: 'new-origin' }">留下我的原声</RouterLink>
    </div>
    <div v-else class="stack-list">
      <article v-for="origin in origins" :key="origin.id" class="list-card">
        <div class="list-card__head">
          <div>
            <h2><RouterLink :to="{ name: 'origin-detail', params: { id: origin.id } }">{{ origin.title }}</RouterLink></h2>
            <p class="muted-text">
              审核：{{ moderationLabel(origin.management?.moderation_status ?? "") }} ·
              范围：{{ visibilityLabel(origin.management?.visibility ?? "") }} ·
              <span class="status-tag" :class="`status-tag--${statusTone(origin.management?.authorization_status ?? '')}`">
                {{ authorizationLabel(origin.management?.authorization_status ?? "") }}
              </span>
            </p>
          </div>
          <div class="action-row">
            <button
              v-if="origin.management?.authorization_status !== 'granted'"
              class="button button--primary button--small"
              type="button"
              :disabled="busyId === origin.id || origin.management?.lifecycle_status !== 'active'"
              @click="grant(origin)"
            >
              确认公开授权
            </button>
            <button
              v-else
              class="button button--danger-quiet button--small"
              type="button"
              :disabled="busyId === origin.id"
              @click="revoke(origin)"
            >
              撤回公开授权
            </button>
            <button class="text-button" type="button" @click="toggleHistory(origin)">
              {{ expandedId === origin.id ? "收起历史" : "查看授权历史" }}
            </button>
          </div>
        </div>
        <p class="field-hint">
          授权用途：公开展示（public_display）。只有作者本人可确认/撤回，记录由后端与审计保存。
        </p>
        <div v-if="expandedId === origin.id" class="history-box">
          <p v-if="!histories[origin.id] || histories[origin.id].length === 0" class="muted-text">还没有授权记录。</p>
          <ul v-else class="plain-list">
            <li v-for="record in histories[origin.id]" :key="record.id">
              <strong>{{ authorizationLabel(record.status) }}</strong>
              · 授予 {{ formatDateTime(record.granted_at) }}
              <template v-if="record.revoked_at"> · 撤回 {{ formatDateTime(record.revoked_at) }}（{{ record.revocation_reason ?? "未说明原因" }}）</template>
              <span v-if="record.evidence_ref" class="muted-text"> · 说明：{{ record.evidence_ref }}</span>
            </li>
          </ul>
        </div>
      </article>
    </div>
  </section>
</template>
