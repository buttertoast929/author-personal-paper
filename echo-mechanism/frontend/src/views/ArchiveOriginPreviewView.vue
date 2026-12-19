<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  ArchiveEntry,
  ArchiveEntryOriginLink,
  ArchiveOriginCandidate,
  ArchiveOriginPreview,
} from "@/api/types";
import {
  archiveEntrySourceLabel,
  archiveEntryTypeLabel,
  archiveAuthorizationStatusLabel,
  enabledArchivePermissions,
  originAuthorizationCoarseLabel,
} from "@/utils/archiveEntries";
import {
  formatDateTime,
  formatHistoricalTime,
  moderationLabel,
  visibilityLabel,
} from "@/utils/format";

const route = useRoute();
const entryId = computed(() => String(route.params.id ?? ""));
const entry = ref<ArchiveEntry | null>(null);
const preview = ref<ArchiveOriginPreview | null>(null);
const candidates = ref<ArchiveOriginCandidate[]>([]);
const loading = ref(true);
const busy = ref(false);
const error = ref("");
const message = ref("");
const title = ref("");
const isAnonymous = ref(true);
const selectedOriginId = ref("");

const eligible = computed(() => preview.value?.eligible === true && !preview.value.linked);
const archiveGateMet = computed(() => {
  const value = preview.value;
  if (!value?.linked) return false;
  const authorization = value.authorization;
  return (
    value.review_status === "approved" &&
    authorization !== null &&
    ["granted", "partially_granted"].includes(authorization.status) &&
    authorization.permissions.public_display
  );
});
const availableCandidates = computed(() =>
  candidates.value.filter((candidate) => !candidate.linked_to_entry),
);

function applyPreview(value: ArchiveOriginPreview): void {
  preview.value = value;
  if (!title.value) title.value = value.default_title;
  if (!value.linked) isAnonymous.value = value.default_is_anonymous;
  if (!candidates.value.some((item) => item.id === selectedOriginId.value)) {
    selectedOriginId.value = availableCandidates.value[0]?.id ?? "";
  }
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const [entryData, previewData, candidateData] = await Promise.all([
      apiRequest<ArchiveEntry>(`/admin/archive/entries/${entryId.value}`),
      apiRequest<ArchiveOriginPreview>(
        `/admin/archive/entries/${entryId.value}/origin-preview`,
      ),
      fetchAllPages<ArchiveOriginCandidate>("/admin/archive/origin-candidates"),
    ]);
    entry.value = entryData;
    candidates.value = candidateData;
    applyPreview(previewData);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "原声生成预览加载失败。";
  } finally {
    loading.value = false;
  }
}

async function generate(): Promise<void> {
  if (busy.value || !eligible.value) return;
  if (!title.value.trim()) {
    error.value = "请填写原声标题。";
    return;
  }
  if (
    !window.confirm(
      "将生成一条私有的待审核原声草稿，不会自动公开。继续吗？",
    )
  )
    return;
  busy.value = true;
  error.value = "";
  message.value = "";
  try {
    const result = await apiRequest<ArchiveEntryOriginLink>(
      `/admin/archive/entries/${entryId.value}/generate-origin`,
      {
        method: "POST",
        body: { title: title.value.trim(), is_anonymous: isAnonymous.value },
      },
    );
    preview.value = { ...(preview.value as ArchiveOriginPreview), linked: result, eligible: false };
    message.value = "已生成私有的待审核原声草稿，并保存来源与授权快照；不会自动公开或进入回声池。";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "生成原声失败。";
  } finally {
    busy.value = false;
  }
}

async function linkExisting(): Promise<void> {
  if (busy.value || !eligible.value) return;
  if (!selectedOriginId.value) {
    error.value = "请选择一条尚未关联的现有原声。";
    return;
  }
  if (
    !window.confirm(
      "将把这条档案条目关联到已有原声，不会生成重复原声；关联会为该原声加上档案审核与授权检查。继续吗？",
    )
  )
    return;
  busy.value = true;
  error.value = "";
  message.value = "";
  try {
    const result = await apiRequest<ArchiveEntryOriginLink>(
      `/admin/archive/entries/${entryId.value}/link-origin`,
      { method: "POST", body: { origin_id: selectedOriginId.value } },
    );
    preview.value = { ...(preview.value as ArchiveOriginPreview), linked: result, eligible: false };
    message.value = "已关联已有原声并保存来源与授权快照；未重复生成原声。";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "关联已有原声失败。";
  } finally {
    busy.value = false;
  }
}

watch(entryId, () => void load());
onMounted(load);
</script>

<template>
  <section class="content-page archive-origin-preview-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · ORIGIN PREVIEW</p>
        <h1>原声生成预览</h1>
        <p class="page-lead">
          预览档案条目转为原声后的文字、作者署名默认值、来源与授权依据。可以把条目生成一条**私有、待审核**的原声草稿，
          也可以关联一条已有原声避免重复。审核、授权、原声审核/授权与公开仍是分开的步骤。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-entry-list' }">返回内容条目管理</RouterLink>
        <RouterLink v-if="preview?.linked" class="button button--primary button--small" :to="{ name: 'origin-detail', params: { id: preview.linked.origin_id } }">查看已关联原声</RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在准备原声生成预览……</p>
    <template v-else-if="entry && preview">
      <div class="archive-origin-preview-grid">
        <section class="form-card">
          <p class="eyebrow">来源条目 · ENTRY</p>
          <h2>{{ entry.entry_code }} · {{ archiveEntryTypeLabel(entry.entry_type) }}</h2>
          <div class="archive-entry-card__statuses">
            <span class="status-tag" :class="entry.review_status === 'approved' ? 'status-tag--ok' : 'status-tag--warm'">审核：{{ moderationLabel(entry.review_status) }}</span>
            <span class="status-tag status-tag--neutral">档案授权：{{ preview.authorization ? archiveAuthorizationStatusLabel(preview.authorization.status, preview.authorization.permissions) : "未登记" }}</span>
          </div>
          <p class="field-hint">作者显示名：{{ entry.author_display_name }} · 历史时间：{{ formatHistoricalTime(entry.historical_date) }} · 所属漂流本：{{ entry.collection_title }}</p>
          <p class="field-hint">来源：{{ archiveEntrySourceLabel(entry) }}（{{ entry.sources.length }} 个来源记录）</p>
          <h3 class="archive-governance-subtitle">校对文字（将作为原声正文）</h3>
          <pre class="proofread-history-text archive-origin-body">{{ preview.default_body || "（校对文字为空）" }}</pre>

          <div class="notice">
            <strong>当前授权（用于生成前置校验）</strong>
            <template v-if="preview.authorization">
              <p>第 {{ preview.authorization.version_no }} 版 · {{ archiveAuthorizationStatusLabel(preview.authorization.status, preview.authorization.permissions) }}</p>
              <p>依据：{{ preview.authorization.basis_text }}</p>
              <p v-if="preview.authorization.basis_reference">凭证/记录编号：{{ preview.authorization.basis_reference }}</p>
              <p>已登记权限：{{ enabledArchivePermissions(preview.authorization.permissions).join("、") || "未勾选任何权限" }}</p>
              <p v-if="preview.authorization.expires_at">有效期至：{{ formatDateTime(preview.authorization.expires_at) }}</p>
            </template>
            <p v-else>尚无授权登记；生成前需先完成独立审核与「生成原声」授权。</p>
          </div>
          <div class="action-row">
            <RouterLink class="button button--paper button--small" :to="{ name: 'archive-review-view', query: { target_type: 'entry', target_id: entry.id } }">去档案审核</RouterLink>
            <RouterLink class="button button--paper button--small" :to="{ name: 'archive-authorization-view', query: { target_type: 'entry', target_id: entry.id } }">去授权登记</RouterLink>
            <RouterLink class="button button--paper button--small" :to="{ name: 'archive-entry-edit', params: { id: entry.id } }">编辑条目</RouterLink>
          </div>
        </section>

        <section class="form-card">
          <p class="eyebrow">前置检查 · ELIGIBILITY</p>
          <h2>{{ preview.linked ? "已经关联原声" : preview.eligible ? "可以生成私有原声草稿" : "当前还不能生成/关联" }}</h2>
          <ul v-if="preview.blockers.length" class="archive-origin-blockers" role="alert">
            <li v-for="item in preview.blockers" :key="item">{{ item }}</li>
          </ul>
          <ul v-if="preview.warnings.length" class="archive-origin-warnings">
            <li v-for="item in preview.warnings" :key="item">{{ item }}</li>
          </ul>
          <p class="field-hint">
            生成草稿必须：条目独立审核通过；最新档案授权为有效 granted/partially_granted 且勾选「生成原声」；条目校对文字非空。
            生成后的原声仍是私有、待审核、授权缺失；须另行完成原声审核/授权/公开流程，并继续受档案条目授权闸门约束。
          </p>

          <template v-if="preview.linked">
            <div class="archive-origin-linked-card">
              <p class="eyebrow">来源与关联快照 · PROVENANCE</p>
              <h3>{{ preview.linked.origin_title }}</h3>
              <p class="field-hint">
                {{ preview.linked.relation_type === "generated" ? "由本条目生成" : "关联已有原声" }} ·
                {{ formatDateTime(preview.linked.created_at) }} · {{ preview.linked.linked_by?.display_name ?? "操作人已删除" }}
              </p>
              <div class="archive-entry-card__statuses">
                <span class="status-tag status-tag--neutral">原声可见性：{{ visibilityLabel(preview.linked.origin_visibility) }}</span>
                <span class="status-tag status-tag--warm">原声审核：{{ moderationLabel(preview.linked.origin_moderation_status) }}</span>
                <span class="status-tag status-tag--neutral">原声授权：{{ originAuthorizationCoarseLabel(preview.linked.origin_authorization_status) }}</span>
              </div>
              <p class="field-hint archive-origin-gate-status" role="status">
                当前档案公开闸门：{{ archiveGateMet ? "满足（仅档案侧条件：条目审核通过且最新档案授权有效并勾选公开展示）" : "未满足（不会公开展示）" }}。
                上方三项是原声自身记录字段，不等于经档案闸门后的当前实际公开；实际公开还需原声自身审核、授权、计划时间和生命周期全部满足，请到原声详情查看。
              </p>
              <p class="field-hint">档案授权版本：第 {{ preview.linked.authorization_version_no ?? "—" }} 版 · 关联时来源/授权快照已保存。原声自身授权与档案 8 项授权分别判断，不能互相推断。</p>
              <p v-if="preview.linked.provenance_snapshot.collection_title">漂流本：{{ preview.linked.provenance_snapshot.collection_title }}</p>
              <ul class="archive-origin-snapshot-sources">
                <li v-for="(source, index) in preview.linked.provenance_snapshot.sources ?? []" :key="index">
                  {{ source.archive_page_code ?? "未知页" }} · {{ source.region_ordinal ? `分区 #${source.region_ordinal}` : "整页" }} · 校对第 {{ source.proofread_version_no ?? "—" }} 版
                </li>
              </ul>
              <p class="field-hint">原声「{{ preview.linked.origin_title }}」已保存来源条目/页面/校对版本/授权依据快照；之后档案授权撤回或到期，公开原声会自动不可见。</p>
              <RouterLink class="button button--primary button--small" :to="{ name: 'origin-detail', params: { id: preview.linked.origin_id } }">到原声详情继续审核/授权</RouterLink>
            </div>
          </template>
          <template v-else>
            <form class="form-stack archive-origin-generate-form" @submit.prevent="generate">
              <p class="eyebrow">选项 A · GENERATE PRIVATE DRAFT</p>
              <h3>由这条条目生成新原声草稿</h3>
              <div class="field">
                <label for="origin-title">原声标题</label>
                <input id="origin-title" v-model="title" type="text" maxlength="200" :disabled="busy" />
              </div>
              <label class="archive-origin-checkbox">
                <input v-model="isAnonymous" type="checkbox" :disabled="busy" />
                使用匿名署名（作者显示名仍作为档案来源保留，不自动绑定现实账号）
              </label>
              <button class="button button--primary" type="submit" :disabled="!eligible || busy">{{ busy ? "正在处理……" : "生成私有原声草稿" }}</button>
              <p class="field-hint">生成不会自动公开/进入回声池；原声初态固定私有、待审核、授权缺失。</p>
            </form>

            <div class="archive-origin-link-form">
              <p class="eyebrow">选项 B · LINK EXISTING ORIGIN</p>
              <h3>关联已有原声（不重复生成）</h3>
              <p v-if="availableCandidates.length === 0" class="field-hint">目前没有可关联的未关联有效原声。可以先选择生成私有草稿。</p>
              <template v-else>
                <div class="field">
                  <label for="origin-candidate">选择现有原声</label>
                  <select id="origin-candidate" v-model="selectedOriginId" :disabled="busy">
                    <option v-for="candidate in availableCandidates" :key="candidate.id" :value="candidate.id">
                      {{ candidate.title }} · {{ visibilityLabel(candidate.visibility) }} · {{ moderationLabel(candidate.moderation_status) }}
                    </option>
                  </select>
                </div>
                <p class="field-hint">关联不会修改已有原声的标题/正文/作者；但会让它遵守档案条目的审核与授权闸门。公开原声还必须已有有效公开展示授权。</p>
                <button class="button button--paper" type="button" :disabled="!eligible || busy || !selectedOriginId" @click="linkExisting">关联已有原声</button>
              </template>
            </div>
          </template>
        </section>
      </div>
    </template>
  </section>
</template>
