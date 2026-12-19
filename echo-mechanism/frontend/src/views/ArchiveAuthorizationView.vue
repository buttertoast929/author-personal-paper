<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  ArchiveAuthorization,
  ArchiveEntry,
  ArchivePageSummary,
  ArchivePermissions,
  ArchiveTargetType,
} from "@/api/types";
import {
  ARCHIVE_PERMISSION_OPTIONS,
  archiveAuthorizationStatusLabel,
  emptyArchivePermissions,
  enabledArchivePermissions,
} from "@/utils/archiveEntries";
import {
  authorizationLabel,
  formatDateTime,
  fromLocalInput,
  moderationLabel,
} from "@/utils/format";

const route = useRoute();
const loading = ref(true);
const recordsLoading = ref(false);
const saving = ref(false);
const error = ref("");
const message = ref("");
const pages = ref<ArchivePageSummary[]>([]);
const entries = ref<ArchiveEntry[]>([]);
const targetType = ref<ArchiveTargetType>("entry");
const targetId = ref("");
const records = ref<ArchiveAuthorization[]>([]);
const outcome = ref<"pending" | "granted" | "rejected">("granted");
const permissions = ref<ArchivePermissions>(emptyArchivePermissions());
const basisText = ref("");
const basisReference = ref("");
const expiresLocal = ref("");
const revokeReason = ref("");

const targetOptions = computed(() =>
  targetType.value === "entry"
    ? entries.value.map((entry) => ({
        id: entry.id,
        label: `内容条目 · ${entry.entry_code} · ${entry.author_display_name}`,
      }))
    : pages.value.map((page) => ({
        id: page.id,
        label: `档案页 · ${page.page_id} · ${page.source_file}`,
      })),
);
const selectedPage = computed(() =>
  targetType.value === "page" ? pages.value.find((item) => item.id === targetId.value) ?? null : null,
);
const selectedEntry = computed(() =>
  targetType.value === "entry" ? entries.value.find((item) => item.id === targetId.value) ?? null : null,
);
const targetCoarseStatus = computed(
  () => selectedPage.value?.authorization_status ?? selectedEntry.value?.authorization_status ?? "missing",
);
const latestRecord = computed(() => records.value[0] ?? null);
const latestActive = computed(() =>
  latestRecord.value &&
  (latestRecord.value.status === "granted" || latestRecord.value.status === "partially_granted")
    ? latestRecord.value
    : null,
);

function setDefaultTarget(): void {
  const requestedType = String(route.query.target_type ?? "");
  const requestedId = String(route.query.target_id ?? "");
  if (requestedType === "page" || requestedType === "entry") targetType.value = requestedType;
  const options = targetOptions.value;
  targetId.value =
    options.some((item) => item.id === requestedId) && requestedId
      ? requestedId
      : options[0]?.id ?? "";
}

async function loadTargets(): Promise<void> {
  const [pageList, entryList] = await Promise.all([
    fetchAllPages<ArchivePageSummary>("/admin/archive/pages"),
    fetchAllPages<ArchiveEntry>("/admin/archive/entries"),
  ]);
  pages.value = pageList;
  entries.value = entryList;
  const options = targetOptions.value;
  if (!options.some((item) => item.id === targetId.value)) {
    targetId.value = options[0]?.id ?? "";
  }
}

async function loadAuthorizations(): Promise<void> {
  if (!targetId.value) {
    records.value = [];
    return;
  }
  recordsLoading.value = true;
  error.value = "";
  try {
    records.value = await fetchAllPages<ArchiveAuthorization>(
      `/admin/archive/authorizations?target_type=${targetType.value}&target_id=${encodeURIComponent(targetId.value)}`,
    );
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "授权记录加载失败。";
  } finally {
    recordsLoading.value = false;
  }
}

async function handleTypeChange(): Promise<void> {
  targetId.value = targetOptions.value[0]?.id ?? "";
  records.value = [];
  await loadAuthorizations();
}

async function handleTargetChange(): Promise<void> {
  revokeReason.value = "";
  await loadAuthorizations();
}

async function registerAuthorization(): Promise<void> {
  if (saving.value || !targetId.value) return;
  error.value = "";
  message.value = "";
  if (!basisText.value.trim()) {
    error.value = "请填写授权依据说明；不能只登记一个状态而没有依据。";
    return;
  }
  const enabledCount = enabledArchivePermissions(permissions.value).length;
  if (outcome.value === "granted" && enabledCount === 0) {
    error.value = "选择授予时至少勾选一项权限；部分勾选会登记为部分授权。";
    return;
  }
  if (outcome.value !== "granted" && enabledCount > 0) {
    error.value = "待确认或已拒绝不能同时勾选权限；请改为授予，或取消所有权限。";
    return;
  }
  saving.value = true;
  try {
    await apiRequest<ArchiveAuthorization>("/admin/archive/authorizations", {
      method: "POST",
      body: {
        target_type: targetType.value,
        target_id: targetId.value,
        outcome: outcome.value,
        permissions: { ...permissions.value },
        basis_text: basisText.value.trim(),
        basis_reference: basisReference.value.trim() || null,
        expires_at: fromLocalInput(expiresLocal.value),
      },
    });
    permissions.value = emptyArchivePermissions();
    basisText.value = "";
    basisReference.value = "";
    expiresLocal.value = "";
    outcome.value = "granted";
    await loadTargets();
    await loadAuthorizations();
    message.value = "授权登记已保存为新版本。审核状态没有被改变，公开/原声/回应仍不会自动发生。";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "登记授权失败。";
  } finally {
    saving.value = false;
  }
}

async function revokeAuthorization(): Promise<void> {
  if (saving.value || !latestActive.value) return;
  if (!revokeReason.value.trim()) {
    error.value = "撤回授权必须填写撤回原因。";
    return;
  }
  if (!window.confirm(`确定撤回当前有效的第 ${latestActive.value.version_no} 版授权吗？会新建一个已撤回版本，历史记录不覆盖。`)) return;
  saving.value = true;
  error.value = "";
  message.value = "";
  try {
    await apiRequest<ArchiveAuthorization>(
      `/admin/archive/authorizations/${latestActive.value.id}/revoke`,
      { method: "POST", body: { reason: revokeReason.value.trim() } },
    );
    revokeReason.value = "";
    await loadTargets();
    await loadAuthorizations();
    message.value = "授权已撤回：已新建撤回版本和事件记录；审核状态没有被改变。";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "撤回授权失败。";
  } finally {
    saving.value = false;
  }
}

function statusClass(status: string): string {
  if (status === "granted") return "status-tag--ok";
  if (status === "rejected" || status === "revoked") return "status-tag--danger";
  return "status-tag--warm";
}

onMounted(async () => {
  loading.value = true;
  error.value = "";
  try {
    await loadTargets();
    setDefaultTarget();
    await loadAuthorizations();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "授权登记页加载失败。";
  } finally {
    loading.value = false;
  }
});
</script>

<template>
  <section class="content-page archive-authorization-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · ARCHIVE AUTHORIZATION</p>
        <h1>档案授权登记</h1>
        <p class="page-lead">
          在这里登记权利人真实授权依据与 8 项独立权限，或记录待确认/已拒绝及撤回。
          授权与审核彼此独立：管理员的审核通过不是授权，登记授权也不会审核通过、公开或生成原声。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-library' }">返回档案工作台</RouterLink>
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-review-view' }">档案审核</RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在读取授权登记与目标……</p>

    <template v-else>
      <section class="form-card archive-authorization-target" aria-labelledby="auth-target-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">授权对象 · TARGET</p>
            <h2 id="auth-target-title">选择要登记授权的页面或条目</h2>
          </div>
          <p class="section-heading__note">这是一项登记，不是“一键公开”。是否需要公开/生成原声/推荐/回应，都由各自的权限布尔值独立控制。</p>
        </div>
        <div class="archive-entry-form-grid">
          <div class="field">
            <label for="auth-target-type">对象类型</label>
            <select id="auth-target-type" v-model="targetType" @change="handleTypeChange">
              <option value="entry">内容条目</option>
              <option value="page">档案页</option>
            </select>
          </div>
          <div class="field">
            <label for="auth-target">目标</label>
            <select id="auth-target" v-model="targetId" @change="handleTargetChange">
              <option v-for="option in targetOptions" :key="option.id" :value="option.id">{{ option.label }}</option>
            </select>
          </div>
        </div>
        <div class="archive-authorization-target-summary">
          <span class="field-hint">当前版权限的粗粒度状态：{{ authorizationLabel(targetCoarseStatus) }}（详细状态与历史以下方最新授权版本为准）</span>
          <span v-if="latestRecord" class="status-tag" :class="statusClass(latestRecord.status)">最新第 {{ latestRecord.version_no }} 版：{{ archiveAuthorizationStatusLabel(latestRecord.status, latestRecord.permissions) }}</span>
          <span v-else class="status-tag status-tag--neutral">尚无授权登记（未知/未授权）</span>
          <span v-if="selectedEntry" class="status-tag status-tag--neutral">审核：{{ moderationLabel(selectedEntry.review_status) }}</span>
          <span v-if="selectedPage" class="status-tag status-tag--neutral">审核：{{ moderationLabel(selectedPage.review_status) }}</span>
        </div>
      </section>

      <div class="archive-authorization-layout">
        <section class="form-card archive-authorization-form" aria-labelledby="auth-form-title">
          <p class="eyebrow">新登记版本 · RECORD</p>
          <h2 id="auth-form-title">登记新授权状态</h2>
          <form class="form-stack" @submit.prevent="registerAuthorization">
            <div class="field">
              <label for="auth-outcome">登记结论</label>
              <select id="auth-outcome" v-model="outcome" :disabled="saving">
                <option value="pending">待确认（暂不授予权限）</option>
                <option value="rejected">已拒绝（不授予权限）</option>
                <option value="granted">授予所选权限（全选=已授权，部分=部分授权）</option>
              </select>
            </div>
            <fieldset class="archive-auth-permission-fieldset">
              <legend>8 项独立权限（只勾选权利人明确同意的项目）</legend>
              <label v-for="option in ARCHIVE_PERMISSION_OPTIONS" :key="option.key" class="archive-auth-permission">
                <input v-model="permissions[option.key]" type="checkbox" :disabled="saving" />
                <span><strong>{{ option.label }}</strong><small>{{ option.hint }}</small></span>
              </label>
            </fieldset>
            <div v-if="outcome === 'granted'" class="notice">
              已勾选 {{ enabledArchivePermissions(permissions).length }} / 8 项：
              {{ enabledArchivePermissions(permissions).join("、") || "还未勾选任何权限" }}。
              {{ enabledArchivePermissions(permissions).length === 8 ? "全部勾选会登记为「已授权」。" : "少于 8 项会登记为「部分授权」。" }}
            </div>
            <div class="field">
              <label for="auth-basis">授权依据说明（必填）</label>
              <textarea id="auth-basis" v-model="basisText" rows="4" maxlength="4000" :disabled="saving" placeholder="例如：虚构授权声明的主要内容、权利人同意的范围/时间、对不确定部分的说明。不要写真实凭证影像内容。"></textarea>
            </div>
            <div class="field">
              <label for="auth-reference">依据凭证/记录编号（可选）</label>
              <input id="auth-reference" v-model="basisReference" type="text" maxlength="500" :disabled="saving" placeholder="例如：虚构记录编号 AUTH-2026-01" />
            </div>
            <div class="field">
              <label for="auth-expires">有效期至（可选，按本地时区输入）</label>
              <input id="auth-expires" v-model="expiresLocal" type="datetime-local" :disabled="saving" />
              <p class="field-hint">留空表示当前没有登记到期时间；到期后读取时显示“已过期”，过期版本的权限快照仍保留但不能再撤回。</p>
            </div>
            <button class="button button--primary" type="submit" :disabled="saving || !targetId">{{ saving ? "正在登记……" : "登记授权状态" }}</button>
          </form>

          <div v-if="latestActive" class="archive-revoke-box">
            <h3>撤回当前有效授权</h3>
            <p class="field-hint">撤回会追加一个新版本和事件，不覆盖历史。旧版本/已到期/已撤回不能重复撤回。</p>
            <div class="field">
              <label for="auth-revoke-reason">撤回原因（必填）</label>
              <textarea id="auth-revoke-reason" v-model="revokeReason" rows="2" maxlength="2000" :disabled="saving" placeholder="例如：虚构权利人撤回公开展示与回应许可。"></textarea>
            </div>
            <button class="button button--danger-quiet" type="button" :disabled="saving" @click="revokeAuthorization">撤回第 {{ latestActive.version_no }} 版授权</button>
          </div>
          <p class="field-hint">
            本页只登记授权与撤回。审核状态不因此改变；M3 尚未实现公开出口与转原声，已登记的权限不会自动执行公开/推荐/生成原声/外部 AI。
          </p>
        </section>

        <section class="archive-authorization-history" aria-labelledby="auth-history-title">
          <div class="section-heading">
            <div>
              <p class="eyebrow">当前目标 · VERSIONS</p>
              <h2 id="auth-history-title">授权版本与依据</h2>
            </div>
          </div>
          <p v-if="recordsLoading" class="loading-line" role="status">正在读取授权版本……</p>
          <p v-else-if="!targetId" class="empty-state">先选择要查看的内容条目或档案页。</p>
          <p v-else-if="records.length === 0" class="empty-state">这个目标还没有授权登记；状态为未知/未授权，不是默认同意。</p>
          <div v-else class="archive-auth-records">
            <article v-for="record in records" :key="record.id" class="archive-auth-record">
              <div class="archive-auth-record__head">
                <strong>第 {{ record.version_no }} 版</strong>
                <span class="status-tag" :class="statusClass(record.status)">{{ archiveAuthorizationStatusLabel(record.status, record.permissions) }}</span>
              </div>
              <p class="field-hint">{{ formatDateTime(record.created_at) }} · 登记人：{{ record.recorded_by?.display_name ?? "操作人已删除" }}</p>
              <div class="archive-auth-record__permissions">
                <span v-for="label in enabledArchivePermissions(record.permissions)" :key="label" class="status-tag status-tag--neutral">{{ label }}</span>
                <span v-if="enabledArchivePermissions(record.permissions).length === 0" class="field-hint">没有授予任何权限</span>
              </div>
              <p class="archive-auth-record__basis"><strong>依据说明：</strong>{{ record.basis_text }}</p>
              <p v-if="record.basis_reference" class="field-hint">凭证/记录编号：{{ record.basis_reference }}</p>
              <p class="field-hint">有效期至：{{ record.expires_at ? formatDateTime(record.expires_at) : "未登记到期时间" }}</p>
              <div v-if="record.status === 'revoked' && record.revoked_at" class="notice">
                <strong>撤回于 {{ formatDateTime(record.revoked_at) }}</strong>
                <span> · {{ record.revoked_by?.display_name ?? "操作人已删除" }}</span>
                <p v-if="record.revocation_reason">撤回原因：{{ record.revocation_reason }}</p>
              </div>
            </article>
          </div>
        </section>
      </div>
    </template>
  </section>
</template>
