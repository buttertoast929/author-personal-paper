<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import { apiRequest } from "@/api/client";
import type { Echo, EchoListResponse } from "@/api/types";
import {
  formatDateTime,
  moderationLabel,
  visibilityLabel,
} from "@/utils/format";

const items = ref<Echo[]>([]);
const loading = ref(true);
const error = ref("");
const now = ref(Date.now());

const capsules = computed(() =>
  items.value.filter(
    (echo) => new Date(echo.publish_at).getTime() > new Date(echo.created_at).getTime(),
  ),
);

function stateOf(echo: Echo): { label: string; tone: string; detail: string } {
  const due = new Date(echo.publish_at).getTime() <= now.value;
  const management = echo.management;
  if (management?.lifecycle_status !== "active") {
    return { label: "已停止", tone: "danger", detail: "回声已归档，不再进入公开判断。" };
  }
  if (!due) {
    return {
      label: "尚未到公开时间",
      tone: "warm",
      detail: `后端会等到 ${formatDateTime(echo.publish_at)} 之后才考虑公开。此前普通用户看不到正文。`,
    };
  }
  if (echo.published_at) {
    return {
      label: "已经公开",
      tone: "ok",
      detail: `已于 ${formatDateTime(echo.published_at)} 实际公开。`,
    };
  }
  if (management?.moderation_status !== "approved") {
    return {
      label: "已到时间 · 等待审核",
      tone: "warm",
      detail: "时间到了也不会自动公开：还需要管理员审核通过并满足授权/可见范围条件。",
    };
  }
  return {
    label: "已到时间 · 等待公开条件",
    tone: "warm",
    detail: "回声已到时间且审核通过，但所属原声的授权、审核、时间或范围条件尚未全部满足。",
  };
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  now.value = Date.now();
  try {
    items.value = (await apiRequest<EchoListResponse>("/echoes/mine?limit=50")).items;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "时间胶囊加载失败。";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page content-page--narrow">
    <header class="page-heading">
      <div>
        <p class="eyebrow">写给未来 · TIME CAPSULES</p>
        <h1>我的时间胶囊</h1>
        <p class="page-lead">
          把一段回声托付给未来的时刻。时间按 UTC 保存在后端；未到约定时间前，普通用户无法通过详情、公开列表或关系树读到正文。
          到达时间后，也仍需审核与权限条件全部满足才会公开。
        </p>
      </div>
      <RouterLink class="button button--paper" :to="{ name: 'origins' }">去留下一枚胶囊</RouterLink>
    </header>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在数着日子……</p>
    <div v-else-if="capsules.length === 0" class="empty-state">
      <span aria-hidden="true">⧗</span>
      <h2>还没有时间胶囊</h2>
      <p>在一段公开原声下写回声时，把“计划公开时间”选为将来的某一天，它就会成为时间胶囊。</p>
      <RouterLink class="button button--primary" :to="{ name: 'origins' }">去公开原声看看</RouterLink>
    </div>
    <div v-else class="stack-list">
      <article v-for="echo in capsules" :key="echo.id" class="capsule-card">
        <div class="capsule-card__top">
          <span class="capsule-card__icon" aria-hidden="true">⌛</span>
          <div>
            <p class="eyebrow">约定公开 · {{ formatDateTime(echo.publish_at) }}</p>
            <h2>{{ stateOf(echo).label }}</h2>
          </div>
          <span class="status-tag" :class="`status-tag--${stateOf(echo).tone}`">{{ stateOf(echo).label }}</span>
        </div>
        <p class="capsule-card__body">{{ echo.body }}</p>
        <p class="panel-note">{{ stateOf(echo).detail }}</p>
        <div class="list-card__footer">
          <div class="status-row">
            <span class="status-tag status-tag--neutral">可见范围：{{ visibilityLabel(echo.management?.visibility ?? "") }}</span>
            <span class="status-tag" :class="`status-tag--${echo.management?.moderation_status === 'approved' ? 'ok' : 'warm'}`">审核：{{ moderationLabel(echo.management?.moderation_status ?? "") }}</span>
            <span v-if="echo.is_anonymous" class="status-tag status-tag--warm">匿名</span>
          </div>
          <RouterLink class="inline-link inline-link--small" :to="{ name: 'origin-detail', params: { id: echo.origin_id } }">
            查看所属原声 <span aria-hidden="true">→</span>
          </RouterLink>
        </div>
      </article>
    </div>
  </section>
</template>
