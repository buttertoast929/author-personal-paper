<script setup lang="ts">
import { onMounted, ref } from "vue";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type { Echo } from "@/api/types";
import {
  formatDateTime,
  lifecycleLabel,
  moderationLabel,
  statusTone,
  visibilityLabel,
} from "@/utils/format";

const items = ref<Echo[]>([]);
const total = ref(0);
const loading = ref(true);
const error = ref("");
const message = ref("");
const busyId = ref("");
const editingId = ref("");
const editBody = ref("");

async function load(): Promise<void> {
  try {
    const all = await fetchAllPages<Echo>("/echoes/mine", 50);
    items.value = all;
    total.value = all.length;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "我的回声加载失败。";
  } finally {
    loading.value = false;
  }
}

async function act(echo: Echo, action: "submit" | "archive"): Promise<void> {
  if (action === "archive" && !window.confirm("归档后这条回声不再公开展示。确定归档吗？")) return;
  busyId.value = echo.id;
  error.value = "";
  message.value = "";
  try {
    await apiRequest(`/echoes/${echo.id}/${action}`, { method: "POST" });
    message.value = action === "submit" ? "已重新提交审核。" : "回声已归档。";
    await load();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "操作没有完成。";
  } finally {
    busyId.value = "";
  }
}

function beginEdit(echo: Echo): void {
  editingId.value = echo.id;
  editBody.value = echo.body;
  error.value = "";
  message.value = "";
}

async function saveEdit(echo: Echo): Promise<void> {
  if (!editBody.value.trim()) {
    error.value = "回声正文不能为空。";
    return;
  }
  busyId.value = echo.id;
  try {
    await apiRequest(`/echoes/${echo.id}`, { method: "PATCH", body: { body: editBody.value.trim() } });
    editingId.value = "";
    message.value = "回声已修改并重新进入待审核，之前的公开状态已停止。";
    await load();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "修改保存失败。";
  } finally {
    busyId.value = "";
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page content-page--narrow">
    <header class="page-heading">
      <div>
        <p class="eyebrow">我的回声 · MY ECHOES</p>
        <h1>我的回声</h1>
        <p class="page-lead">这里显示你写下的所有回声，包括私有、待审核、被退回、已公开和已归档的。共 {{ total }} 条。</p>
      </div>
      <RouterLink class="button button--paper" :to="{ name: 'origins' }">去公开原声留下回声</RouterLink>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在整理你的回声……</p>
    <div v-else-if="items.length === 0" class="empty-state">
      <span aria-hidden="true">◌</span>
      <h2>还没有回声</h2>
      <p>去读一段公开原声，留下一段真实的回应；也可以把想说的话设成未来的时间胶囊。</p>
      <RouterLink class="button button--primary" :to="{ name: 'origins' }">寻找一段原声</RouterLink>
    </div>
    <div v-else class="stack-list">
      <article v-for="echo in items" :key="echo.id" class="list-card">
        <div class="list-card__head">
          <div>
            <p class="muted-text">
              第 {{ echo.depth + 1 }} 层 · {{ echo.parent_echo_id ? "回复回声" : "直接回应原声" }}
              · <RouterLink class="inline-link inline-link--small" :to="{ name: 'origin-detail', params: { id: echo.origin_id } }">查看所属原声</RouterLink>
            </p>
          </div>
          <div class="status-row">
            <span class="status-tag" :class="`status-tag--${statusTone(echo.management?.lifecycle_status ?? '')}`">{{ lifecycleLabel(echo.management?.lifecycle_status ?? "") }}</span>
            <span class="status-tag" :class="`status-tag--${statusTone(echo.management?.moderation_status ?? '')}`">{{ moderationLabel(echo.management?.moderation_status ?? "") }}</span>
            <span class="status-tag status-tag--neutral">{{ visibilityLabel(echo.management?.visibility ?? "") }}</span>
            <span v-if="echo.is_anonymous" class="status-tag status-tag--warm">匿名</span>
          </div>
        </div>

        <template v-if="editingId === echo.id">
          <div class="field">
            <label :for="`edit-echo-${echo.id}`">修改回声正文</label>
            <textarea :id="`edit-echo-${echo.id}`" v-model="editBody" rows="4" maxlength="10000"></textarea>
          </div>
          <div class="action-row">
            <button class="button button--primary button--small" type="button" :disabled="busyId === echo.id" @click="saveEdit(echo)">保存修改并重新审核</button>
            <button class="button button--quiet button--small" type="button" @click="editingId = ''">取消</button>
          </div>
        </template>
        <p v-else class="list-card__excerpt list-card__excerpt--body">{{ echo.body }}</p>

        <div class="list-card__footer">
          <div class="muted-text">
            写下 {{ formatDateTime(echo.created_at) }} ·
            {{ echo.is_due ? (echo.published_at ? `实际公开 ${formatDateTime(echo.published_at)}` : "已到计划时间") : `计划 ${formatDateTime(echo.publish_at)} 公开` }}
          </div>
          <div class="action-row">
            <template v-if="echo.management?.lifecycle_status === 'active'">
              <button v-if="['rejected', 'changes_requested'].includes(echo.management.moderation_status)" class="button button--primary button--small" type="button" :disabled="busyId === echo.id" @click="act(echo, 'submit')">重新提交审核</button>
              <button v-if="editingId !== echo.id" class="button button--paper button--small" type="button" @click="beginEdit(echo)">修改正文</button>
              <button class="button button--danger-quiet button--small" type="button" :disabled="busyId === echo.id" @click="act(echo, 'archive')">归档</button>
            </template>
            <span v-else class="muted-text">已归档，不再公开展示。</span>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>
