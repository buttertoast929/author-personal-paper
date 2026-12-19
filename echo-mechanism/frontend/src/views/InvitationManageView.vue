<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from "vue";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  Echo,
  Invitation,
  InvitationCreated,
  InvitationStatus,
  OriginDetail,
} from "@/api/types";
import { formatDateTime } from "@/utils/format";

const invitations = ref<Invitation[]>([]);
const origins = ref<OriginDetail[]>([]);
const echoes = ref<Echo[]>([]);
const loading = ref(true);
const error = ref("");
const message = ref("");
const selectedResource = ref("");
const creating = ref(false);
const busyId = ref("");
const created = ref<InvitationCreated | null>(null);
const linkInput = ref<HTMLInputElement | null>(null);

const statusLabels: Record<InvitationStatus, string> = {
  pending: "待接受",
  accepted: "已接受",
  expired: "已过期",
  revoked: "已撤销",
};
const statusTones: Record<InvitationStatus, string> = {
  pending: "warm",
  accepted: "ok",
  expired: "neutral",
  revoked: "danger",
};

const resourceOptions = computed(() => [
  ...origins.value.map((origin) => ({
    key: `origin:${origin.id}`,
    label: `原声 · ${origin.title}`,
  })),
  ...echoes.value.map((echo) => ({
    key: `echo:${echo.id}`,
    label: `回声 · ${echo.origin_id.slice(0, 8)}… · ${echo.body.slice(0, 32)}`,
  })),
]);
const createdLink = computed(() =>
  created.value ? `${window.location.origin}${created.value.invite_path}` : "",
);

function statusLabel(status: InvitationStatus): string {
  return statusLabels[status] ?? status;
}

async function loadInvitations(): Promise<void> {
  invitations.value = await fetchAllPages<Invitation>("/invitations/mine", 50);
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const [mineOrigins, mineEchoes] = await Promise.all([
      fetchAllPages<OriginDetail>("/origins/mine", 100),
      fetchAllPages<Echo>("/echoes/mine", 50),
    ]);
    origins.value = mineOrigins.filter(
      (item) =>
        item.can_manage &&
        item.management?.lifecycle_status === "active" &&
        item.management.visibility === "selected",
    );
    echoes.value = mineEchoes.filter(
      (item) =>
        item.can_manage &&
        item.management?.lifecycle_status === "active" &&
        item.management.visibility === "selected",
    );
    await loadInvitations();
    if (!selectedResource.value && resourceOptions.value.length) {
      selectedResource.value = resourceOptions.value[0].key;
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "邀请信息加载失败。";
  } finally {
    loading.value = false;
  }
}

async function createInvitation(): Promise<void> {
  error.value = "";
  message.value = "";
  const [resourceType, resourceId] = selectedResource.value.split(":");
  if (!resourceType || !resourceId) {
    error.value = "请选择一份指定成员可见的原声或回声。";
    return;
  }
  creating.value = true;
  try {
    const response = await apiRequest<InvitationCreated>("/invitations", {
      method: "POST",
      body: { resource_type: resourceType, resource_id: resourceId },
    });
    created.value = response;
    message.value = "邀请已经创建。链接和邀请码只在本次页面显示，请立即复制。";
    await loadInvitations();
    await nextTick();
    linkInput.value?.focus();
    linkInput.value?.select();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "创建邀请失败，请稍后重试。";
  } finally {
    creating.value = false;
  }
}

async function copyInviteLink(): Promise<void> {
  if (!createdLink.value) return;
  error.value = "";
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
      await navigator.clipboard.writeText(createdLink.value);
    } else {
      linkInput.value?.focus();
      linkInput.value?.select();
      document.execCommand("copy");
    }
    message.value = "邀请链接已复制。请通过可靠渠道发送给邀请对象。";
  } catch {
    error.value = "未能自动复制，请手动选择上方链接并复制。";
  }
}

async function revokeInvitation(item: Invitation): Promise<void> {
  if (!window.confirm(`撤销对《${item.resource_title}》的这份邀请后，邀请码将立即失效。确定撤销吗？`)) {
    return;
  }
  error.value = "";
  message.value = "";
  busyId.value = item.id;
  try {
    const updated = await apiRequest<Invitation>(`/invitations/${item.id}/revoke`, {
      method: "POST",
    });
    message.value = `邀请已撤销，当前状态：${statusLabel(updated.status)}。`;
    await loadInvitations();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "撤销邀请失败，请稍后重试。";
  } finally {
    busyId.value = "";
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page">
    <p class="eyebrow">邀请有边界 · INVITATIONS</p>
    <h1>我的邀请</h1>
    <p class="page-lead">
      为“指定成员可见”的原声或回声邀请一位成员。邀请默认 72 小时有效、只能使用一次，并且只授予“查看”成员资格；
      它不改变账号角色，也不能通过邮箱或用户名查找用户。
    </p>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="loading" class="loading-line" role="status">正在整理你的邀请……</p>

    <template v-else>
      <section class="form-card form-stack" aria-labelledby="create-invitation-title">
        <div>
          <p class="eyebrow">创建邀请 · CREATE</p>
          <h2 id="create-invitation-title">创建一次性邀请</h2>
        </div>
        <form class="form-stack" @submit.prevent="createInvitation">
          <div class="field">
            <label for="invitation-resource">邀请对应哪一份内容</label>
            <select id="invitation-resource" v-model="selectedResource" :disabled="creating || !resourceOptions.length">
              <option value="" disabled>请选择指定成员可见的内容</option>
              <option v-for="option in resourceOptions" :key="option.key" :value="option.key">
                {{ option.label }}
              </option>
            </select>
            <p class="field-hint">
              只有你拥有、有效且当前为“指定成员可见”的原声或回声可以邀请。请先把内容保存为该范围。
            </p>
          </div>
          <div class="form-actions">
            <button class="button button--primary" type="submit" :disabled="creating || !selectedResource">
              {{ creating ? "正在创建……" : "创建邀请" }}
            </button>
          </div>
        </form>
        <p v-if="resourceOptions.length === 0" class="panel-note">
          暂时没有可邀请的内容。请先到“我的原声”或“我的回声”把一份有效内容设为“指定成员可见”并保存。
        </p>
      </section>

      <section v-if="created" class="notice notice--warm" aria-labelledby="invitation-created-title">
        <h2 id="invitation-created-title">邀请已创建，链接只显示这一次</h2>
        <p>
          请现在复制邀请链接发给对方；离开或刷新页面后，服务端只保留摘要，无法再次显示这个邀请码。
        </p>
        <div class="field">
          <label for="invitation-created-link">邀请链接</label>
          <input id="invitation-created-link" ref="linkInput" :value="createdLink" readonly />
        </div>
        <div class="action-row">
          <button class="button button--primary button--small" type="button" @click="copyInviteLink">
            复制邀请链接
          </button>
          <RouterLink
            class="button button--paper button--small"
            :to="{ name: 'invitation-accept', hash: `#code=${created.invite_code}` }"
          >
            打开接受页
          </RouterLink>
        </div>
        <p class="field-hint">邀请码（可手动发送给对方）：<code>{{ created.invite_code }}</code></p>
      </section>

      <h2>邀请记录</h2>
      <div v-if="invitations.length === 0" class="empty-state">
        <span aria-hidden="true">✉</span>
        <h3>还没有创建过邀请</h3>
        <p>先选择一份指定成员可见的内容，再创建一次性邀请。</p>
      </div>
      <div v-else class="stack-list">
        <article v-for="item in invitations" :key="item.id" class="list-card">
          <div class="list-card__head">
            <div>
              <h3>{{ item.resource_title }}</h3>
              <p class="muted-text">
                {{ item.resource_type === "echo" ? "回声" : "原声" }} · 权限：仅查看 ·
                已使用 {{ item.accepted_count }} / {{ item.max_uses }} 次
              </p>
            </div>
            <span class="status-tag" :class="`status-tag--${statusTones[item.status]}`">
              {{ statusLabel(item.status) }}
            </span>
          </div>
          <p class="field-hint">
            创建 {{ formatDateTime(item.created_at) }} · 到期 {{ formatDateTime(item.expires_at) }}
            <template v-if="item.accepted_at"> · 接受 {{ formatDateTime(item.accepted_at) }}</template>
            <template v-if="item.revoked_at"> · 撤销 {{ formatDateTime(item.revoked_at) }}</template>
          </p>
          <div class="list-card__footer">
            <p class="muted-text">
              {{ item.status === "pending" ? "等待接收者登录后主动确认加入。" : "该邀请已不再可用。" }}
            </p>
            <div class="action-row">
              <button
                v-if="item.status === 'pending'"
                class="button button--danger-quiet button--small"
                type="button"
                :disabled="busyId === item.id"
                @click="revokeInvitation(item)"
              >
                {{ busyId === item.id ? "正在撤销……" : "撤销邀请" }}
              </button>
              <RouterLink
                class="button button--quiet button--small"
                :to="{ name: 'origin-detail', params: { id: item.origin_id } }"
              >
                打开对应内容
              </RouterLink>
            </div>
          </div>
        </article>
      </div>
    </template>
  </section>
</template>
