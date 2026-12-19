<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { apiRequest } from "@/api/client";
import type { InvitationAcceptResult, InvitationDeclineResult } from "@/api/types";

const route = useRoute();
const code = ref("");
const accepted = ref<InvitationAcceptResult | null>(null);
const message = ref("");
const error = ref("");
const busy = ref(false);
const declining = ref(false);

const acceptedLink = computed(() =>
  accepted.value
    ? { name: "origin-detail", params: { id: accepted.value.origin_id } }
    : null,
);

function codeFromHash(): string {
  const hash = route.hash.startsWith("#") ? route.hash.slice(1) : route.hash;
  if (!hash) return "";
  return new URLSearchParams(hash).get("code")?.trim() ?? "";
}

watch(
  () => route.hash,
  () => {
    if (!accepted.value && !code.value) code.value = codeFromHash();
  },
);
onMounted(() => {
  code.value = codeFromHash();
});

async function accept(): Promise<void> {
  error.value = "";
  message.value = "";
  const cleaned = code.value.trim();
  if (!cleaned) {
    error.value = "请输入邀请码，或打开包含邀请码的完整链接。";
    return;
  }
  busy.value = true;
  try {
    const result = await apiRequest<InvitationAcceptResult>("/invitations/accept", {
      method: "POST",
      body: { code: cleaned },
    });
    accepted.value = result;
    message.value = result.message;
    code.value = "";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "接受邀请失败，请稍后重试。";
  } finally {
    busy.value = false;
  }
}

async function decline(): Promise<void> {
  error.value = "";
  message.value = "";
  const cleaned = code.value.trim();
  if (!cleaned) {
    error.value = "请先输入邀请码。";
    return;
  }
  if (!window.confirm("拒绝这份邀请后，这个邀请码会立即失效。确定拒绝吗？")) return;
  declining.value = true;
  try {
    const result = await apiRequest<InvitationDeclineResult>("/invitations/decline", {
      method: "POST",
      body: { code: cleaned },
    });
    accepted.value = null;
    message.value = result.message;
    code.value = "";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "拒绝邀请失败，请稍后重试。";
  } finally {
    declining.value = false;
  }
}
</script>

<template>
  <section class="content-page content-page--narrow">
    <p class="eyebrow">选择是否回应 · INVITATION</p>
    <h1>接受成员邀请</h1>
    <p class="page-lead">
      这份邀请只让你查看它明确指向的原声或回声，不会公开内容，也不会授予管理员权限。
      你需要登录后主动确认；如果不想加入，也可以直接拒绝。
    </p>
    <p class="panel-note">
      邀请码只保存在邀请链接的 <code>#</code> 片段里，不会随网页请求发送给服务器。请只在可信设备上操作。
    </p>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>

    <div v-if="accepted" class="notice notice--warm">
      <h2>已加入</h2>
      <p>成员资格已经保存。内容仍需审核通过；如果内容尚未公开，审核通过后你就能查看。</p>
      <RouterLink v-if="acceptedLink" class="button button--primary" :to="acceptedLink">
        打开对应内容
      </RouterLink>
    </div>

    <form class="form-card form-stack" novalidate @submit.prevent="accept">
      <div class="field">
        <label for="invitation-code">邀请码</label>
        <input
          id="invitation-code"
          v-model="code"
          type="text"
          autocomplete="off"
          spellcheck="false"
          placeholder="粘贴邀请码，或打开邀请者给你的完整邀请链接"
          required
        />
        <p class="field-hint">邀请是一次性的，默认 72 小时内有效。接受成功后不能再次使用。</p>
      </div>
      <div class="form-actions">
        <button class="button button--primary" type="submit" :disabled="busy || declining">
          {{ busy ? "正在确认……" : "确认加入" }}
        </button>
        <button class="button button--danger-quiet" type="button" :disabled="busy || declining" @click="decline">
          {{ declining ? "正在拒绝……" : "拒绝邀请" }}
        </button>
      </div>
      <p class="field-hint">
        还没有账号？请先 <RouterLink class="inline-link" :to="{ name: 'register', query: { redirect: route.fullPath } }">注册</RouterLink>
        或 <RouterLink class="inline-link" :to="{ name: 'login', query: { redirect: route.fullPath } }">登录</RouterLink>
        后再来确认。邀请不会透露你的邮箱或用户名给邀请者以外的其他人。
      </p>
    </form>
  </section>
</template>
