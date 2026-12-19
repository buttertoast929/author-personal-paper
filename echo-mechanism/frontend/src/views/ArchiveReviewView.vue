<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  ArchiveEntry,
  ArchivePageSummary,
  ArchiveReview,
  ArchiveTargetType,
} from "@/api/types";
import { archiveEntryTypeLabel } from "@/utils/archiveEntries";
import { formatDateTime, moderationLabel } from "@/utils/format";

const route = useRoute();
const loading = ref(true);
const saving = ref(false);
const error = ref("");
const message = ref("");
const showAll = ref(false);
const pages = ref<ArchivePageSummary[]>([]);
const entries = ref<ArchiveEntry[]>([]);
const reviews = ref<ArchiveReview[]>([]);
const selectedType = ref<ArchiveTargetType | "">("");
const selectedId = ref("");
const decision = ref<"approved" | "rejected" | "changes_requested">("approved");
const notes = ref("");

const pendingPages = computed(() => pages.value.filter((page) => page.review_status === "pending"));
const pendingEntries = computed(() => entries.value.filter((entry) => entry.review_status === "pending"));
const shownPages = computed(() => (showAll.value ? pages.value : pendingPages.value));
const shownEntries = computed(() => (showAll.value ? entries.value : pendingEntries.value));
const selectedLabel = computed(() => {
  if (!selectedId.value) return "";
  if (selectedType.value === "page") {
    const page = pages.value.find((item) => item.id === selectedId.value);
    return page ? `档案页 · ${page.page_id}` : "档案页";
  }
  const entry = entries.value.find((item) => item.id === selectedId.value);
  return entry ? `内容条目 · ${entry.entry_code} · ${entry.author_display_name}` : "内容条目";
});

function targetLabel(review: ArchiveReview): string {
  if (review.target_type === "page") {
    return pages.value.find((item) => item.id === review.target_id)?.page_id ?? review.target_id;
  }
  const entry = entries.value.find((item) => item.id === review.target_id);
  return entry ? `${entry.entry_code} · ${entry.author_display_name}` : review.target_id;
}

function chooseDefaultTarget(): void {
  const requestedType = String(route.query.target_type ?? "");
  const requestedId = String(route.query.target_id ?? "");
  if (
    (requestedType === "page" && pages.value.some((item) => item.id === requestedId)) ||
    (requestedType === "entry" && entries.value.some((item) => item.id === requestedId))
  ) {
    selectedType.value = requestedType;
    selectedId.value = requestedId;
    return;
  }
  const pendingEntry = pendingEntries.value[0];
  if (pendingEntry) {
    selectedType.value = "entry";
    selectedId.value = pendingEntry.id;
    return;
  }
  const pendingPage = pendingPages.value[0];
  if (pendingPage) {
    selectedType.value = "page";
    selectedId.value = pendingPage.id;
    return;
  }
  const firstEntry = entries.value[0];
  if (firstEntry) {
    selectedType.value = "entry";
    selectedId.value = firstEntry.id;
    return;
  }
  const firstPage = pages.value[0];
  selectedType.value = firstPage ? "page" : "";
  selectedId.value = firstPage?.id ?? "";
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const [pageList, entryList, reviewList] = await Promise.all([
      fetchAllPages<ArchivePageSummary>("/admin/archive/pages"),
      fetchAllPages<ArchiveEntry>("/admin/archive/entries"),
      fetchAllPages<ArchiveReview>("/admin/archive/reviews"),
    ]);
    pages.value = pageList;
    entries.value = entryList;
    reviews.value = reviewList;
    const stillAvailable =
      (selectedType.value === "page" && pages.value.some((item) => item.id === selectedId.value)) ||
      (selectedType.value === "entry" && entries.value.some((item) => item.id === selectedId.value));
    if (!stillAvailable) chooseDefaultTarget();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "档案审核数据加载失败。";
  } finally {
    loading.value = false;
  }
}

function selectTarget(type: ArchiveTargetType, id: string): void {
  selectedType.value = type;
  selectedId.value = id;
  decision.value = "approved";
  notes.value = "";
  error.value = "";
}

async function submitReview(): Promise<void> {
  if (saving.value || !selectedId.value || !selectedType.value) return;
  error.value = "";
  message.value = "";
  if (decision.value !== "approved" && !notes.value.trim()) {
    error.value = "拒绝或要求修改时必须填写审核说明。";
    return;
  }
  saving.value = true;
  try {
    await apiRequest<ArchiveReview>("/admin/archive/reviews", {
      method: "POST",
      body: {
        target_type: selectedType.value,
        target_id: selectedId.value,
        decision: decision.value,
        notes: notes.value.trim() || null,
      },
    });
    notes.value = "";
    selectedId.value = "";
    await load();
    message.value = "审核决定已追加记录。审核不改变授权状态，也不会自动公开或创建原声。";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "记录审核决定失败。";
  } finally {
    saving.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page archive-review-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · ARCHIVE REVIEW</p>
        <h1>档案审核</h1>
        <p class="page-lead">
          审核档案页或内容条目的文字/整理结果，并追加审核决定记录。
          审核与授权是两个独立状态：通过审核不会授予任何权限、不会改变可见性、不会自动公开或生成原声。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-library' }">返回档案工作台</RouterLink>
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-authorization-view' }">档案授权登记</RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading && pages.length === 0 && entries.length === 0" class="loading-line" role="status">正在读取档案审核队列……</p>

    <template v-else>
      <div class="archive-library-stats" aria-label="档案审核概况">
        <div class="archive-library-stat"><span>待审核档案页</span><strong>{{ pendingPages.length }}</strong><small>页面级审核</small></div>
        <div class="archive-library-stat"><span>待审核内容条目</span><strong>{{ pendingEntries.length }}</strong><small>条目级审核</small></div>
        <div class="archive-library-stat"><span>已记录审核决定</span><strong>{{ reviews.length }}</strong><small>append-only，不覆盖历史</small></div>
      </div>

      <div class="archive-review-layout">
        <div class="archive-review-queue">
          <div class="section-heading">
            <div>
              <p class="eyebrow">待审队列 · QUEUE</p>
              <h2>选择要审核的档案页或内容条目</h2>
            </div>
            <label class="archive-review-toggle">
              <input v-model="showAll" type="checkbox" /> 显示全部（含已审核）
            </label>
          </div>

          <section class="form-card">
            <h3 class="archive-governance-subtitle">档案页（{{ shownPages.length }}）</h3>
            <div v-if="shownPages.length === 0" class="field-hint">当前没有待审核档案页。</div>
            <div v-else class="archive-review-target-list">
              <button
                v-for="page in shownPages"
                :key="page.id"
                type="button"
                class="archive-review-target"
                :class="{ 'archive-review-target--active': selectedType === 'page' && selectedId === page.id }"
                @click="selectTarget('page', page.id)"
              >
                <span><strong>{{ page.page_id }}</strong><small>{{ page.source_file }}</small></span>
                <span class="status-tag status-tag--warm">{{ moderationLabel(page.review_status) }}</span>
              </button>
            </div>
          </section>

          <section class="form-card">
            <h3 class="archive-governance-subtitle">内容条目（{{ shownEntries.length }}）</h3>
            <div v-if="shownEntries.length === 0" class="field-hint">当前没有待审核内容条目。</div>
            <div v-else class="archive-review-target-list">
              <button
                v-for="entry in shownEntries"
                :key="entry.id"
                type="button"
                class="archive-review-target"
                :class="{ 'archive-review-target--active': selectedType === 'entry' && selectedId === entry.id }"
                @click="selectTarget('entry', entry.id)"
              >
                <span><strong>{{ entry.entry_code }}</strong><small>{{ entry.author_display_name }} · {{ archiveEntryTypeLabel(entry.entry_type) }} · {{ entry.sources.length }} 个来源</small></span>
                <span class="status-tag status-tag--warm">{{ moderationLabel(entry.review_status) }}</span>
              </button>
            </div>
          </section>
        </div>

        <aside class="archive-review-form form-card" aria-labelledby="review-form-title">
          <p class="eyebrow">独立审核决定 · RECORD</p>
          <h2 id="review-form-title">记录审核决定</h2>
          <p v-if="selectedLabel" class="notice">
            当前目标：<strong>{{ selectedLabel }}</strong>
          </p>
          <p v-else class="notice">暂无可审核目标。请先在档案工作台导入页面、归入漂流本并创建条目。</p>
          <form class="form-stack" @submit.prevent="submitReview">
            <div class="field">
              <label for="review-decision">审核决定</label>
              <select id="review-decision" v-model="decision" :disabled="!selectedId || saving">
                <option value="approved">审核通过</option>
                <option value="rejected">未通过</option>
                <option value="changes_requested">需修改</option>
              </select>
            </div>
            <div class="field">
              <label for="review-notes">审核说明（拒绝/需修改时必填）</label>
              <textarea id="review-notes" v-model="notes" rows="4" maxlength="2000" :disabled="!selectedId || saving" placeholder="只写审核理由；不要把真实敏感全文/密码写进说明。"></textarea>
            </div>
            <button class="button button--primary" type="submit" :disabled="!selectedId || saving">{{ saving ? "正在记录……" : "记录审核决定" }}</button>
          </form>
          <p class="field-hint">
            审核只更新目标当前的审核状态并新增一条审核记录；不会自动登记授权、自动公开或创建原声。
            后续如果内容/来源被编辑，条目会重新回到待审核。
          </p>
        </aside>
      </div>

      <section aria-labelledby="review-history-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">审核历史 · DECISIONS</p>
            <h2 id="review-history-title">档案审核记录</h2>
          </div>
          <p class="section-heading__note">按时间倒序；每次决定追加记录，历史不被覆盖。这里只显示档案审核，不是原声审核记录。</p>
        </div>
        <div v-if="reviews.length === 0" class="empty-state">
          <h3>还没有档案审核记录</h3>
          <p>选择左边待审核的页面或内容条目，填写审核决定后，会出现在这里。</p>
        </div>
        <div v-else class="archive-review-history">
          <article v-for="review in reviews" :key="review.id" class="archive-review-record">
            <div class="archive-review-record__head">
              <strong>{{ targetLabel(review) }}</strong>
              <span class="status-tag" :class="review.decision === 'approved' ? 'status-tag--ok' : 'status-tag--warm'">{{ moderationLabel(review.decision) }}</span>
            </div>
            <p class="field-hint">{{ review.target_type === "page" ? "档案页" : "内容条目" }} · {{ formatDateTime(review.created_at) }} · {{ review.reviewer?.display_name ?? "审核人已删除" }}</p>
            <p v-if="review.notes" class="archive-review-record__notes"><strong>审核说明：</strong>{{ review.notes }}</p>
            <p v-else class="field-hint">未填写审核说明。</p>
          </article>
        </div>
      </section>
    </template>
  </section>
</template>
