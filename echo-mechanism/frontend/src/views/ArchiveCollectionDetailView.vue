<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";

import { apiRequest, apiUrl } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  ArchiveAssignmentResult,
  ArchiveCollection,
  ArchiveCollectionDetail,
  ArchiveCollectionPage,
  ArchivePageSummary,
} from "@/api/types";
import { archiveEntrySourceLabel, archiveEntryTypeLabel } from "@/utils/archiveEntries";
import {
  authorizationLabel,
  formatDateTime,
  moderationLabel,
  proofreadLabel,
} from "@/utils/format";

const route = useRoute();
const collectionId = computed(() => String(route.params.id ?? ""));
const collection = ref<ArchiveCollectionDetail | null>(null);
const allPages = ref<ArchivePageSummary[]>([]);
const loading = ref(true);
const busy = ref(false);
const error = ref("");
const message = ref("");
const selectedPageId = ref("");
const editTitle = ref("");
const editDescription = ref("");

const assignedIds = computed(
  () => new Set((collection.value?.pages ?? []).map((page) => page.id)),
);
const unassignedPages = computed(() =>
  allPages.value.filter((page) => !assignedIds.value.has(page.id)),
);

function pageImage(page: ArchiveCollectionPage): string {
  const file =
    page.files.find((item) => item.role === "page") ??
    page.files.find((item) => item.role === "original") ??
    page.files[0];
  return file ? apiUrl(`/api/v1/admin/archive/files/${file.id}`) : "";
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const [detail, pages] = await Promise.all([
      apiRequest<ArchiveCollectionDetail>(
        `/admin/archive/collections/${collectionId.value}`,
      ),
      fetchAllPages<ArchivePageSummary>("/admin/archive/pages"),
    ]);
    collection.value = detail;
    allPages.value = pages;
    editTitle.value = detail.title;
    editDescription.value = detail.description ?? "";
    if (!unassignedPages.value.some((page) => page.id === selectedPageId.value)) {
      selectedPageId.value = unassignedPages.value[0]?.id ?? "";
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "漂流本详情加载失败。";
  } finally {
    loading.value = false;
  }
}

async function saveCollection(): Promise<void> {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  message.value = "";
  try {
    await apiRequest<ArchiveCollection>(
      `/admin/archive/collections/${collectionId.value}`,
      {
        method: "PATCH",
        body: {
          title: editTitle.value.trim(),
          description: editDescription.value.trim() || null,
        },
      },
    );
    await load();
    message.value = "漂流本标题与说明已保存。";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "保存漂流本失败。";
  } finally {
    busy.value = false;
  }
}

async function assignPage(): Promise<void> {
  if (busy.value || !selectedPageId.value) return;
  busy.value = true;
  error.value = "";
  message.value = "";
  try {
    const result = await apiRequest<ArchiveAssignmentResult>(
      `/admin/archive/collections/${collectionId.value}/pages/${selectedPageId.value}`,
      { method: "POST", body: {} },
    );
    collection.value = result.collection;
    message.value = result.message;
    const remaining = allPages.value.filter(
      (page) => !new Set(result.collection.pages.map((item) => item.id)).has(page.id),
    );
    selectedPageId.value = remaining[0]?.id ?? "";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "页面归入失败。";
  } finally {
    busy.value = false;
  }
}

async function removePage(page: ArchiveCollectionPage): Promise<void> {
  if (busy.value) return;
  if (!window.confirm(`确定把「${page.page_id}」从这本漂流本移出吗？页面本身和校对历史不会被删除。`)) return;
  busy.value = true;
  error.value = "";
  message.value = "";
  try {
    const result = await apiRequest<ArchiveAssignmentResult>(
      `/admin/archive/collections/${collectionId.value}/pages/${page.id}`,
      { method: "DELETE" },
    );
    collection.value = result.collection;
    message.value = result.message;
    if (!selectedPageId.value) selectedPageId.value = page.id;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "移出页面失败。";
  } finally {
    busy.value = false;
  }
}

watch(collectionId, () => void load());
onMounted(load);
</script>

<template>
  <section class="content-page archive-collection-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · DRIFT COLLECTION</p>
        <h1>{{ collection?.title ?? "漂流本详情" }}</h1>
        <p class="page-lead">
          {{ collection?.description || "还没有填写漂流本说明。" }}
          这里是业务漂流本，不是导入批次；档案页归入后，可按页面分区整理成独立内容条目。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-library' }">返回档案工作台</RouterLink>
        <RouterLink
          class="button button--primary button--small"
          :to="{ name: 'archive-entry-new', query: { collection_id: collectionId } }"
        >新建内容条目</RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading && !collection" class="loading-line" role="status">正在打开漂流本……</p>

    <template v-if="collection">
      <div class="archive-library-stats">
        <div class="archive-library-stat"><span>档案页</span><strong>{{ collection.page_count }}</strong><small>同一页至多归入一本漂流本</small></div>
        <div class="archive-library-stat"><span>内容条目</span><strong>{{ collection.entry_count }}</strong><small>来源可跨页、跨多个分区</small></div>
        <div class="archive-library-stat"><span>更新于</span><strong class="archive-stat-date">{{ formatDateTime(collection.updated_at) }}</strong><small>管理员：{{ collection.created_by?.display_name ?? "操作人已删除" }}</small></div>
      </div>

      <section class="form-card archive-collection-edit" aria-labelledby="edit-collection-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">标题与说明 · EDIT</p>
            <h2 id="edit-collection-title">漂流本信息</h2>
          </div>
        </div>
        <form class="form-stack" @submit.prevent="saveCollection">
          <div class="field">
            <label for="edit-collection-title-input">书名 / 标题</label>
            <input id="edit-collection-title-input" v-model="editTitle" type="text" maxlength="200" required />
          </div>
          <div class="field">
            <label for="edit-collection-description-input">说明（可选）</label>
            <textarea id="edit-collection-description-input" v-model="editDescription" rows="2" maxlength="2000"></textarea>
          </div>
          <div class="action-row">
            <button class="button button--paper button--small" type="submit" :disabled="busy">保存漂流本信息</button>
          </div>
        </form>
      </section>

      <section aria-labelledby="collection-pages-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">档案页与分区 · PAGES</p>
            <h2 id="collection-pages-title">这本漂流本的档案页</h2>
          </div>
          <p class="section-heading__note">OCR 原文、校对版本、审核与授权都保留在页面/条目上；归入漂流本不会改变它们。</p>
        </div>

        <form v-if="unassignedPages.length" class="archive-assign-row form-card" @submit.prevent="assignPage">
          <label for="assign-page-select">把未归属的档案页归入这本漂流本</label>
          <select id="assign-page-select" v-model="selectedPageId" :disabled="busy">
            <option v-for="page in unassignedPages" :key="page.id" :value="page.id">
              {{ page.page_id }} · {{ page.source_file }}
            </option>
          </select>
          <button class="button button--primary button--small" type="submit" :disabled="busy || !selectedPageId">归入这本漂流本</button>
        </form>
        <p v-else-if="allPages.length === 0" class="form-message form-message--info">
          还没有导入档案页。请先<RouterLink :to="{ name: 'archive-import' }">批量导入档案</RouterLink>。
        </p>
        <p v-else class="field-hint">所有已导入档案页都已归入某本漂流本（一页不能同时属于两本）。</p>

        <div v-if="collection.pages.length === 0" class="empty-state">
          <h3>还没有归入档案页</h3>
          <p>从上方选择未归属的页面；页面归入后才能被内容条目引用为来源。</p>
        </div>
        <div v-else class="archive-collection-pages">
          <article v-for="page in collection.pages" :key="page.id" class="archive-collection-page-card">
            <div class="archive-collection-page-card__thumb">
              <img v-if="pageImage(page)" :src="pageImage(page)" :alt="`${page.page_id} 的受保护档案预览`" loading="lazy" />
            </div>
            <div class="archive-collection-page-card__body">
              <div class="archive-collection-page-card__title">
                <h3>{{ page.page_id }}</h3>
                <span class="status-tag status-tag--neutral">{{ page.files.filter((file) => file.role === "region").length }} 个分区</span>
              </div>
              <p class="field-hint">{{ page.source_file }} · 校对：{{ proofreadLabel(page.proofread_status) }} · 审核：{{ moderationLabel(page.review_status) }} · {{ authorizationLabel(page.authorization_status) }}</p>
              <div class="action-row">
                <RouterLink class="button button--paper button--small" :to="{ name: 'archive-page-browser', params: { id: page.id } }">浏览页面与分区</RouterLink>
                <RouterLink class="button button--paper button--small" :to="{ name: 'archive-proofread', params: { id: page.id } }">人工校对</RouterLink>
                <button class="button button--quiet button--small" type="button" :disabled="busy" @click="removePage(page)">移出此漂流本</button>
              </div>
            </div>
          </article>
        </div>
      </section>

      <section aria-labelledby="collection-entries-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">内容条目 · ENTRIES</p>
            <h2 id="collection-entries-title">这本漂流本的内容条目</h2>
          </div>
          <div class="action-row">
            <RouterLink class="button button--paper button--small" :to="{ name: 'archive-entry-list', query: { collection_id: collectionId } }">查看全部条目</RouterLink>
            <RouterLink class="button button--primary button--small" :to="{ name: 'archive-entry-new', query: { collection_id: collectionId } }">新建条目</RouterLink>
          </div>
        </div>
        <div v-if="collection.entries.length === 0" class="empty-state">
          <h3>还没有内容条目</h3>
          <p>把一页的一部分、一页多分区或跨多页的文字整理成一个条目；条目不会自动成为原声或公开内容。</p>
        </div>
        <div v-else class="archive-entry-cards">
          <article v-for="entry in collection.entries" :key="entry.id" class="archive-entry-card">
            <div class="archive-entry-card__head">
              <div>
                <p class="eyebrow">{{ entry.entry_code }} · {{ archiveEntryTypeLabel(entry.entry_type) }}</p>
                <h3>{{ entry.author_display_name }}</h3>
              </div>
              <div class="archive-entry-card__statuses">
                <span class="status-tag status-tag--warm">审核：{{ moderationLabel(entry.review_status) }}</span>
                <span class="status-tag status-tag--neutral">授权：{{ authorizationLabel(entry.authorization_status) }}</span>
              </div>
            </div>
            <p class="field-hint">来源：{{ archiveEntrySourceLabel(entry) }}</p>
            <p class="archive-entry-card__excerpt">{{ entry.proofread_text || "（校对文字为空）" }}</p>
            <div class="action-row">
              <RouterLink class="button button--paper button--small" :to="{ name: 'archive-entry-edit', params: { id: entry.id } }">编辑条目与来源</RouterLink>
              <span class="field-hint">更新于 {{ formatDateTime(entry.updated_at) }}</span>
            </div>
          </article>
        </div>
      </section>
    </template>
  </section>
</template>
