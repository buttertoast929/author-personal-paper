<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { apiRequest } from "@/api/client";
import { fetchAllPages } from "@/api/pagination";
import type {
  ArchiveCollection,
  ArchiveCollectionDetail,
  ArchiveCollectionPage,
  ArchiveEntry,
  ArchiveEntryType,
} from "@/api/types";
import {
  ARCHIVE_ENTRY_TYPE_OPTIONS,
  archiveEntryTypeLabel,
} from "@/utils/archiveEntries";
import { proofreadLabel } from "@/utils/format";

interface SourceDraft {
  archive_page_id: string;
  region_file_id: string | null;
  proofread_revision_id?: string | null;
}
interface UserOption {
  id: string;
  display_name: string;
  username: string;
}

const route = useRoute();
const router = useRouter();
const entryId = computed(() => String(route.params.id ?? ""));
const isEdit = computed(() => Boolean(route.params.id));
const loading = ref(true);
const saving = ref(false);
const error = ref("");
const message = ref("");
const collections = ref<ArchiveCollection[]>([]);
const collection = ref<ArchiveCollectionDetail | null>(null);
const collectionId = ref("");
const entry = ref<ArchiveEntry | null>(null);
const users = ref<UserOption[]>([]);
const entryCode = ref("");
const entryType = ref<ArchiveEntryType>("handwritten_note");
const authorDisplayName = ref("");
const authorUserId = ref("");
const precision = ref("unknown");
const histYear = ref<number | string | null>(null);
const histMonth = ref<number | string | null>(null);
const histDay = ref<number | string | null>(null);
const rawText = ref("");
const proofreadText = ref("");
const notes = ref("");
const usageScope = ref("");
const sourceDrafts = ref<SourceDraft[]>([]);
const pages = computed(() => collection.value?.pages ?? []);
const canSave = computed(
  () => !saving.value && !loading.value && Boolean(collectionId.value) && sourceDrafts.value.length > 0,
);

function numberOrNull(value: number | string | null): number | null {
  if (value === "" || value === null || value === undefined) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function isSelected(pageId: string, regionId: string | null): boolean {
  return sourceDrafts.value.some(
    (item) =>
      item.archive_page_id === pageId && (item.region_file_id ?? null) === regionId,
  );
}

function toggleSource(page: ArchiveCollectionPage, regionId: string | null): void {
  const index = sourceDrafts.value.findIndex(
    (item) =>
      item.archive_page_id === page.id && (item.region_file_id ?? null) === regionId,
  );
  if (index >= 0) {
    sourceDrafts.value.splice(index, 1);
  } else {
    sourceDrafts.value.push({
      archive_page_id: page.id,
      region_file_id: regionId,
    });
  }
}

function regionLabel(ordinal: number): string {
  return `分区 #${ordinal}`;
}

function applyEntry(value: ArchiveEntry): void {
  entry.value = value;
  entryCode.value = value.entry_code;
  entryType.value = value.entry_type;
  authorDisplayName.value = value.author_display_name;
  authorUserId.value = value.author_user_id ?? "";
  precision.value = value.historical_date.precision;
  histYear.value = value.historical_date.year;
  histMonth.value = value.historical_date.month;
  histDay.value = value.historical_date.day;
  rawText.value = value.raw_text;
  proofreadText.value = value.proofread_text;
  notes.value = value.notes ?? "";
  usageScope.value = value.usage_scope ?? "";
  sourceDrafts.value = value.sources.map((source) => ({
    archive_page_id: source.archive_page_id,
    region_file_id: source.region_file_id,
    proofread_revision_id: source.proofread_revision_id,
  }));
}

async function loadCollection(id: string): Promise<void> {
  if (!id) {
    collection.value = null;
    return;
  }
  collection.value = await apiRequest<ArchiveCollectionDetail>(
    `/admin/archive/collections/${id}`,
  );
}

async function init(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const [collectionList, overview] = await Promise.all([
      fetchAllPages<ArchiveCollection>("/admin/archive/collections"),
      apiRequest<{ users: UserOption[] }>("/admin/overview"),
    ]);
    collections.value = collectionList;
    users.value = overview.users;
    if (isEdit.value) {
      const existing = await apiRequest<ArchiveEntry>(
        `/admin/archive/entries/${entryId.value}`,
      );
      applyEntry(existing);
      collectionId.value = existing.collection_id;
      await loadCollection(existing.collection_id);
    } else {
      const queryCollection = String(route.query.collection_id ?? "");
      collectionId.value = collectionList.some((item) => item.id === queryCollection)
        ? queryCollection
        : collectionList[0]?.id ?? "";
      await loadCollection(collectionId.value);
      const queryPage = String(route.query.page_id ?? "");
      if (queryPage && pages.value.some((page) => page.id === queryPage)) {
        sourceDrafts.value = [{ archive_page_id: queryPage, region_file_id: null }];
      }
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "条目编辑器加载失败。";
  } finally {
    loading.value = false;
  }
}

async function changeCollection(): Promise<void> {
  if (isEdit.value) return;
  sourceDrafts.value = [];
  error.value = "";
  try {
    await loadCollection(collectionId.value);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "漂流本页面加载失败。";
  }
}

function payload(): Record<string, unknown> {
  const historical_date = {
    precision: precision.value,
    year: numberOrNull(histYear.value),
    month: numberOrNull(histMonth.value),
    day: numberOrNull(histDay.value),
  };
  const sources = sourceDrafts.value.map((source) => ({
    archive_page_id: source.archive_page_id,
    region_file_id: source.region_file_id,
    ...(source.proofread_revision_id
      ? { proofread_revision_id: source.proofread_revision_id }
      : {}),
  }));
  if (isEdit.value) {
    return {
      entry_type: entryType.value,
      author_display_name: authorDisplayName.value.trim(),
      author_user_id: authorUserId.value || null,
      historical_date,
      raw_text: rawText.value,
      proofread_text: proofreadText.value,
      notes: notes.value || null,
      usage_scope: usageScope.value || null,
      sources,
    };
  }
  return {
    collection_id: collectionId.value,
    entry_code: entryCode.value.trim() || null,
    entry_type: entryType.value,
    author_display_name: authorDisplayName.value.trim(),
    author_user_id: authorUserId.value || null,
    historical_date,
    raw_text: rawText.value === "" ? null : rawText.value,
    proofread_text: proofreadText.value === "" ? null : proofreadText.value,
    notes: notes.value || null,
    usage_scope: usageScope.value || null,
    sources,
  };
}

async function save(): Promise<void> {
  if (saving.value) return;
  error.value = "";
  message.value = "";
  if (!authorDisplayName.value.trim()) {
    error.value = "请填写作者显示名称；不确定时可明确写“佚名”或“作者不详”。";
    return;
  }
  if (sourceDrafts.value.length === 0) {
    error.value = "请至少选择一个来源页或分区。";
    return;
  }
  saving.value = true;
  try {
    if (isEdit.value) {
      const updated = await apiRequest<ArchiveEntry>(
        `/admin/archive/entries/${entryId.value}`,
        { method: "PATCH", body: payload() },
      );
      applyEntry(updated);
      message.value = "条目与来源已保存。若内容变化，审核状态会回到待审核；授权状态不会自动改变。";
    } else {
      const created = await apiRequest<ArchiveEntry>("/admin/archive/entries", {
        method: "POST",
        body: payload(),
      });
      const listQuery = collectionId.value ? { collection_id: collectionId.value } : {};
      await router.replace({ name: "archive-entry-edit", params: { id: created.id }, query: listQuery });
      applyEntry(created);
      message.value = "内容条目已创建，来源记录与校对版本已保存。";
    }
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "保存条目失败。";
  } finally {
    saving.value = false;
  }
}

onMounted(init);
</script>

<template>
  <section class="content-page archive-entry-editor-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · CONTENT ENTRY</p>
        <h1>{{ isEdit ? "编辑内容条目" : "新建内容条目" }}</h1>
        <p class="page-lead">
          内容条目是整理单位，可引用同一页的多个分区，也可跨多页。作者显示名与可选现实账号需管理员明确填写；
          系统不会根据姓名猜配账号。条目默认待审核、未授权，不是公开原声。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-entry-list', query: collectionId ? { collection_id: collectionId } : {} }">返回内容条目</RouterLink>
        <RouterLink v-if="collection" class="button button--paper button--small" :to="{ name: 'archive-collection-detail', params: { id: collectionId } }">返回漂流本</RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在准备条目编辑器……</p>
    <template v-else>
      <div v-if="collections.length === 0" class="empty-state">
        <h2>先建立一本漂流本</h2>
        <p>内容条目必须属于业务漂流本；请先在档案工作台新建漂流本并归入档案页。</p>
        <RouterLink class="button button--primary button--small" :to="{ name: 'archive-library' }">去档案工作台</RouterLink>
      </div>
      <form v-else class="archive-entry-form form-stack" @submit.prevent="save">
        <section class="form-card">
          <p class="eyebrow">所属与身份 · IDENTITY</p>
          <h2>所属漂流本与作者</h2>
          <div class="archive-entry-form-grid">
            <div class="field">
              <label for="entry-collection">所属漂流本</label>
              <select id="entry-collection" v-model="collectionId" :disabled="isEdit || saving" @change="changeCollection">
                <option v-for="item in collections" :key="item.id" :value="item.id">{{ item.title }}（{{ item.page_count }} 页）</option>
              </select>
              <p class="field-hint">创建后归属漂流本不可在此修改；来源页必须属于这本漂流本。</p>
            </div>
            <div class="field">
              <label for="entry-code">条目编号</label>
              <input id="entry-code" v-model="entryCode" type="text" maxlength="64" :readonly="isEdit" :disabled="isEdit" :placeholder="isEdit ? '' : '留空自动生成，例如 ARC-…'" />
              <p class="field-hint">编号唯一；编辑时保持不变，用于来源追溯。</p>
            </div>
            <div class="field">
              <label for="entry-type">内容类型</label>
              <select id="entry-type" v-model="entryType" :disabled="saving">
                <option v-for="option in ARCHIVE_ENTRY_TYPE_OPTIONS" :key="option.value" :value="option.value">{{ option.label }}</option>
              </select>
            </div>
            <div class="field">
              <label for="entry-author">作者显示名称</label>
              <input id="entry-author" v-model="authorDisplayName" type="text" maxlength="200" required placeholder="例如：佚名（请勿猜补真实姓名）" />
              <p class="field-hint">不确定时写“佚名”或“作者不详”，不要猜补真实人物。</p>
            </div>
            <div class="field">
              <label for="entry-author-user">关联现实账号（可选，仅显式确认后）</label>
              <select id="entry-author-user" v-model="authorUserId" :disabled="saving">
                <option value="">不关联现实账号（仅显示名称）</option>
                <option v-for="user in users" :key="user.id" :value="user.id">{{ user.display_name }} · @{{ user.username }}</option>
              </select>
              <p class="field-hint">绝不根据显示名自动匹配；不确定身份请保持不关联。</p>
            </div>
          </div>
        </section>

        <section class="form-card">
          <p class="eyebrow">历史时间 · HISTORICAL TIME</p>
          <h2>历史时间（不是入库时间）</h2>
          <div class="archive-entry-form-grid">
            <div class="field">
              <label for="entry-precision">精度</label>
              <select id="entry-precision" v-model="precision" :disabled="saving">
                <option value="unknown">时间不详</option>
                <option value="year">仅年份</option>
                <option value="month">年到月</option>
                <option value="day">精确到日</option>
              </select>
            </div>
            <div v-if="precision !== 'unknown'" class="field">
              <label for="entry-year">年</label>
              <input id="entry-year" v-model="histYear" type="number" min="1" max="9999" placeholder="未知则不填" />
            </div>
            <div v-if="precision === 'month' || precision === 'day'" class="field">
              <label for="entry-month">月</label>
              <input id="entry-month" v-model="histMonth" type="number" min="1" max="12" />
            </div>
            <div v-if="precision === 'day'" class="field">
              <label for="entry-day">日</label>
              <input id="entry-day" v-model="histDay" type="number" min="1" max="31" />
            </div>
          </div>
          <p class="field-hint">时间允许未知；不会用入库/导入时间冒充历史时间。</p>
        </section>

        <section class="form-card">
          <div class="section-heading">
            <div>
              <p class="eyebrow">来源追溯 · SOURCES</p>
              <h2>来源页面与分区（至少一个）</h2>
            </div>
            <p class="section-heading__note">每个来源都保存页面、可选分区以及采用的最新正式校对版本；同一页可选多个分区，也可跨多页。</p>
          </div>
          <div v-if="pages.length === 0" class="notice">这本漂流本还没有归入档案页；请先返回漂流本详情归入页面。</div>
          <div v-else class="archive-source-list">
            <fieldset v-for="page in pages" :key="page.id" class="archive-source-page">
              <legend>{{ page.page_id }} · {{ page.source_file }} · 校对：{{ proofreadLabel(page.proofread_status) }}</legend>
              <label class="archive-source-option">
                <input type="checkbox" :checked="isSelected(page.id, null)" @change="toggleSource(page, null)" />
                <span><strong>整页（不指定分区）</strong></span>
              </label>
              <label v-for="file in page.files.filter((item) => item.role === 'region')" :key="file.id" class="archive-source-option">
                <input type="checkbox" :checked="isSelected(page.id, file.id)" @change="toggleSource(page, file.id)" />
                <span><strong>{{ regionLabel(file.ordinal) }}</strong> · {{ file.display_name }}<template v-if="file.box"> · {{ file.box.width }} × {{ file.box.height }}</template></span>
              </label>
            </fieldset>
          </div>
          <p class="field-hint">已选择 {{ sourceDrafts.length }} 个来源记录。未手动指定校对版本时，后端会记录该页最新已提交的正式版本，不会用草稿冒充正式版。</p>
        </section>

        <section class="form-card">
          <p class="eyebrow">文字快照 · TEXT</p>
          <h2>原始文字与校对文字</h2>
          <p class="field-hint">创建时若留空，将从所选来源页自动拼接 OCR 原文与最新正式校对文本；这里保存的是条目快照，之后校对页面更新不会自动改写它。更新条目时下方文字会按当前值提交。</p>
          <div class="field">
            <label for="entry-raw-text">原始文字</label>
            <textarea id="entry-raw-text" v-model="rawText" class="archive-entry-text" rows="8" maxlength="200000" spellcheck="false" :placeholder="isEdit ? '' : '可留空，由来源页 OCR 原文自动填入快照。'"></textarea>
          </div>
          <div class="field">
            <label for="entry-proofread-text">校对文字</label>
            <textarea id="entry-proofread-text" v-model="proofreadText" class="archive-entry-text" rows="8" maxlength="200000" spellcheck="false" :placeholder="isEdit ? '' : '可留空，由来源页最新正式校对版本自动填入快照。'"></textarea>
          </div>
        </section>

        <section class="form-card">
          <p class="eyebrow">整理备注 · NOTES</p>
          <h2>备注与使用范围</h2>
          <div class="field">
            <label for="entry-notes">管理员备注（可选）</label>
            <textarea id="entry-notes" v-model="notes" rows="3" maxlength="2000" placeholder="记录拆分依据、待复核问题等；不要写未获授权的敏感内容。" ></textarea>
          </div>
          <div class="field">
            <label for="entry-usage-scope">使用范围备注（可选）</label>
            <input id="entry-usage-scope" v-model="usageScope" type="text" maxlength="200" placeholder="例如：仅内部整理；这只是备注，不代表任何授权。" />
            <p class="field-hint">这里不是授权字段；独立审核/授权流程尚未实现，创建后仍是待审核、未授权。</p>
          </div>
          <div class="archive-entry-status-note">
            <span class="status-tag status-tag--warm">审核：{{ entry ? (entry.review_status === "pending" ? "待审核" : entry.review_status) : "新建后待审核" }}</span>
            <span class="status-tag status-tag--neutral">授权：{{ entry ? "未授权（不改）" : "未授权" }}</span>
            <span v-if="entry" class="field-hint">{{ archiveEntryTypeLabel(entry.entry_type) }} · 上次更新保存后以页面显示为准</span>
          </div>
        </section>

        <div class="action-row archive-entry-save-row">
          <button class="button button--primary" type="submit" :disabled="!canSave">{{ saving ? "正在保存……" : isEdit ? "保存条目与来源" : "创建内容条目" }}</button>
          <RouterLink class="button button--paper" :to="{ name: 'archive-entry-list', query: collectionId ? { collection_id: collectionId } : {} }">取消</RouterLink>
        </div>
      </form>
    </template>
  </section>
</template>
