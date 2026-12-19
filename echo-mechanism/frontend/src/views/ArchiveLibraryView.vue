<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  ArchiveCollection,
  ArchiveEntry,
  ArchivePageSummary,
} from "@/api/types";
import { formatDateTime, proofreadLabel, visibilityLabel } from "@/utils/format";

const router = useRouter();
const loading = ref(true);
const creating = ref(false);
const error = ref("");
const message = ref("");
const collections = ref<ArchiveCollection[]>([]);
const entries = ref<ArchiveEntry[]>([]);
const pages = ref<ArchivePageSummary[]>([]);
const newTitle = ref("");
const newDescription = ref("");

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const [collectionList, entryList, pageList] = await Promise.all([
      fetchAllPages<ArchiveCollection>("/admin/archive/collections"),
      fetchAllPages<ArchiveEntry>("/admin/archive/entries"),
      fetchAllPages<ArchivePageSummary>("/admin/archive/pages"),
    ]);
    collections.value = collectionList;
    entries.value = entryList;
    pages.value = pageList;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "档案工作台加载失败。";
  } finally {
    loading.value = false;
  }
}

async function createCollection(): Promise<void> {
  if (creating.value) return;
  error.value = "";
  message.value = "";
  if (!newTitle.value.trim()) {
    error.value = "请填写漂流本标题（可以使用匿名书名，不要写真实私人信息做测试）。";
    return;
  }
  creating.value = true;
  try {
    const created = await apiRequest<ArchiveCollection>("/admin/archive/collections", {
      method: "POST",
      body: {
        title: newTitle.value.trim(),
        description: newDescription.value.trim() || null,
      },
    });
    newTitle.value = "";
    newDescription.value = "";
    message.value = "漂流本已创建，可以在详情页归入档案页。";
    await load();
    await router.push({ name: "archive-collection-detail", params: { id: created.id } });
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "创建漂流本失败。";
  } finally {
    creating.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page archive-library-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · ARCHIVE LIBRARY</p>
        <h1>档案工作台</h1>
        <p class="page-lead">
          把数字化档案页归入业务漂流本，再按作者与内容拆成可整理的内容条目。
          档案仍是私有资料：这里是管理员整理台，不代表审核通过、作者授权或公开发布。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-import' }">批量导入档案</RouterLink>
        <RouterLink class="button button--primary button--small" :to="{ name: 'archive-entry-list' }">内容条目管理</RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在整理漂流本与档案页……</p>

    <template v-else>
      <div class="archive-library-stats" aria-label="档案整理概况">
        <div class="archive-library-stat"><span>业务漂流本</span><strong>{{ collections.length }}</strong><small>独立于导入批次</small></div>
        <div class="archive-library-stat"><span>已导入档案页</span><strong>{{ pages.length }}</strong><small>图片与 OCR 仍仅管理员可读</small></div>
        <div class="archive-library-stat"><span>内容条目</span><strong>{{ entries.length }}</strong><small>可引用多页/多分区来源</small></div>
      </div>

      <div class="archive-library-grid">
        <div class="archive-library-main">
          <section class="section-heading" aria-labelledby="collections-title">
            <div>
              <p class="eyebrow">漂流本 · COLLECTIONS</p>
              <h2 id="collections-title">漂流本列表</h2>
            </div>
            <p class="section-heading__note">一个档案页至多归入一本漂流本；一本漂流本可以有多页、多个分区和多个内容条目。</p>
          </section>
          <div v-if="collections.length === 0" class="empty-state">
            <h3>还没有业务漂流本</h3>
            <p>导入的档案页先保持未归属；在右边新建漂流本后，可进入详情把页面归入。</p>
          </div>
          <div v-else class="archive-collection-grid">
            <RouterLink
              v-for="collection in collections"
              :key="collection.id"
              class="archive-collection-card"
              :to="{ name: 'archive-collection-detail', params: { id: collection.id } }"
            >
              <div class="archive-collection-card__head">
                <h3>{{ collection.title }}</h3>
                <span class="status-tag status-tag--neutral">{{ collection.page_count }} 页 · {{ collection.entry_count }} 条目</span>
              </div>
              <p>{{ collection.description || "尚未填写说明。" }}</p>
              <small>
                创建人：{{ collection.created_by?.display_name ?? "操作人已删除" }} · {{ formatDateTime(collection.created_at) }}
              </small>
              <span class="archive-collection-card__enter">打开漂流本 <span aria-hidden="true">→</span></span>
            </RouterLink>
          </div>

          <section class="form-card archive-create-collection" aria-labelledby="create-collection-title">
            <p class="eyebrow">独立业务身份 · NEW COLLECTION</p>
            <h2 id="create-collection-title">新建漂流本</h2>
            <p class="field-hint">只填写管理员已确认的虚构/获准标题；不要把真实私人姓名、密码或敏感内容写进测试说明。</p>
            <form class="form-stack" @submit.prevent="createCollection">
              <div class="field">
                <label for="collection-title">书名 / 标题</label>
                <input id="collection-title" v-model="newTitle" type="text" maxlength="200" required placeholder="例如：虚构的漂流本：秋日来信" />
              </div>
              <div class="field">
                <label for="collection-description">说明（可选）</label>
                <textarea id="collection-description" v-model="newDescription" rows="3" maxlength="2000" placeholder="记录整理口径、时间范围或待确认事项。"></textarea>
              </div>
              <div class="action-row">
                <button class="button button--primary" type="submit" :disabled="creating">{{ creating ? "正在创建……" : "创建漂流本" }}</button>
              </div>
            </form>
          </section>
        </div>

        <aside class="archive-library-side">
          <section class="form-card" aria-labelledby="pages-title">
            <p class="eyebrow">档案页 · PAGES</p>
            <h2 id="pages-title">已导入的档案页</h2>
            <p class="field-hint">页面归属需要在漂流本详情中操作；预览图和全文仍只给管理员会话。</p>
            <div v-if="pages.length === 0" class="empty-state">
              <p>还没有档案页。先<RouterLink :to="{ name: 'archive-import' }">批量导入</RouterLink>。</p>
            </div>
            <ul v-else class="archive-page-mini-list">
              <li v-for="page in pages" :key="page.id">
                <div>
                  <strong>{{ page.page_id }}</strong>
                  <small>{{ page.source_file }} · 校对：{{ proofreadLabel(page.proofread_status) }} · {{ visibilityLabel(page.visibility) }}</small>
                </div>
                <div class="archive-page-mini-actions">
                  <RouterLink class="text-button" :to="{ name: 'archive-page-browser', params: { id: page.id } }">浏览页面</RouterLink>
                  <RouterLink class="text-button" :to="{ name: 'archive-proofread', params: { id: page.id } }">人工校对</RouterLink>
                  <RouterLink class="text-button" :to="{ name: 'archive-page-detail', params: { id: page.id } }">详情</RouterLink>
                </div>
              </li>
            </ul>
          </section>
          <section class="form-card archive-m2-note">
            <p class="eyebrow">M2 范围 · PRIVATE ONLY</p>
            <h2>条目不是原声</h2>
            <p>
              内容条目只做来源整理与文字快照；审核与授权是独立状态，默认待审核/未授权。
              本轮不做审核通过、授权登记或原声生成；不会因为建了条目而公开或进入回声池。
            </p>
          </section>
        </aside>
      </div>
    </template>
  </section>
</template>
