<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { apiRequest, apiUrl } from "@/api/client";
import type {
  ArchiveFileOut,
  ArchiveProofreadingWorkspace,
} from "@/api/types";
import {
  authorizationLabel,
  formatDateTime,
  moderationLabel,
  proofreadLabel,
  visibilityLabel,
} from "@/utils/format";

const route = useRoute();
const router = useRouter();
const pageId = computed(() => String(route.params.id ?? ""));
const workspace = ref<ArchiveProofreadingWorkspace | null>(null);
const loading = ref(true);
const error = ref("");
const selectedFileId = ref("");

const page = computed(() => workspace.value?.page ?? null);
const files = computed(() => page.value?.files ?? []);
const choices = computed(() => {
  const order: Record<string, number> = { original: 0, page: 1, region: 2 };
  return files.value
    .slice()
    .sort((a, b) => (order[a.role] ?? 9) - (order[b.role] ?? 9) || a.ordinal - b.ordinal);
});
const selectedFile = computed(
  () => files.value.find((file) => file.id === selectedFileId.value) ?? null,
);
const regions = computed(() => choices.value.filter((file) => file.role === "region"));

function label(file: ArchiveFileOut): string {
  if (file.role === "original") return "原始扫描";
  if (file.role === "page") return "处理后整页";
  return `分区 #${file.ordinal}`;
}

function url(file: ArchiveFileOut): string {
  return apiUrl(`/api/v1/admin/archive/files/${file.id}`);
}

function select(file: ArchiveFileOut): void {
  selectedFileId.value = file.id;
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const target = await apiRequest<ArchiveProofreadingWorkspace>(
      `/admin/archive/pages/${pageId.value}/proofreading`,
    );
    workspace.value = target;
    const preferred =
      target.page.files.find((file) => file.role === "original") ??
      target.page.files.find((file) => file.role === "page") ??
      target.page.files[0];
    selectedFileId.value = preferred?.id ?? "";
  } catch (caught) {
    workspace.value = null;
    error.value = caught instanceof Error ? caught.message : "页面加载失败。";
  } finally {
    loading.value = false;
  }
}

async function go(id: string | null): Promise<void> {
  if (!id) return;
  await router.push({ name: "archive-page-browser", params: { id } });
}

watch(pageId, () => void load());
onMounted(load);
</script>

<template>
  <section class="content-page archive-browser-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">管理员工作台 · PAGE READER</p>
        <h1>{{ page?.page_id ?? "档案页面浏览器" }}</h1>
        <p class="page-lead">
          查看受保护的原始扫描、整页处理图与各分区，以及只读 OCR 原文和当前正式校对文本。
          此页只读；修改校对请进入人工校对工作台，内容条目需在漂流本中建立。
        </p>
      </div>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-library' }">返回档案工作台</RouterLink>
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-proofread', params: { id: pageId } }">人工校对</RouterLink>
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-proofread-history', params: { id: pageId } }">版本历史</RouterLink>
      </div>
    </header>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在读取页面与受保护图片……</p>
    <template v-else-if="workspace && page">
      <div class="proofread-status-bar" aria-label="档案页独立状态">
        <span><strong>页面</strong>：{{ page.page_id }} · {{ workspace.page_position }} / {{ workspace.source_page_count }}</span>
        <span><strong>校对</strong>：{{ proofreadLabel(page.proofread_status) }}</span>
        <span><strong>审核</strong>：{{ moderationLabel(page.review_status) }}</span>
        <span><strong>授权</strong>：{{ authorizationLabel(page.authorization_status) }}</span>
        <span><strong>可见性</strong>：{{ visibilityLabel(page.visibility) }}</span>
      </div>
      <nav class="proofread-page-nav" aria-label="切换档案页">
        <button class="button button--paper button--small" type="button" :disabled="!workspace.previous_record_id" @click="go(workspace.previous_record_id)">← 上一页</button>
        <span class="muted-text">{{ page.source_file }} · 图片与文字仅管理员会话可读</span>
        <button class="button button--paper button--small" type="button" :disabled="!workspace.next_record_id" @click="go(workspace.next_record_id)">下一页 →</button>
      </nav>

      <div class="archive-browser-layout">
        <section class="form-card archive-browser-panel" aria-labelledby="browser-images-title">
          <div class="section-heading">
            <div>
              <p class="eyebrow">受保护图片 · IMAGES</p>
              <h2 id="browser-images-title">页面与分区</h2>
            </div>
          </div>
          <div class="proofread-image-toolbar">
            <div class="proofread-image-choices" role="group" aria-label="选择查看的图片">
              <button
                v-for="file in choices"
                :key="file.id"
                class="proofread-image-choice"
                :class="{ 'proofread-image-choice--active': selectedFileId === file.id }"
                type="button"
                :aria-pressed="selectedFileId === file.id"
                @click="select(file)"
              >{{ label(file) }}</button>
            </div>
          </div>
          <div v-if="selectedFile" class="archive-browser-stage">
            <img :src="url(selectedFile)" :alt="`${page.page_id} 的 ${label(selectedFile)}`" />
          </div>
          <p v-if="selectedFile" class="field-hint">
            {{ selectedFile.display_name }} · {{ label(selectedFile) }}
            <template v-if="selectedFile.box"> · 坐标（{{ selectedFile.box.x }}, {{ selectedFile.box.y }}），{{ selectedFile.box.width }} × {{ selectedFile.box.height }}</template>
          </p>
          <p v-else class="field-hint">这页没有可查看的图片。</p>

          <div v-if="regions.length" class="archive-browser-regions">
            <h3>分区（{{ regions.length }}）</h3>
            <div class="archive-browser-region-grid">
              <button
                v-for="file in regions"
                :key="file.id"
                type="button"
                class="archive-browser-region"
                :class="{ 'archive-browser-region--active': selectedFileId === file.id }"
                @click="select(file)"
              >
                <img :src="url(file)" :alt="`${page.page_id} 的 ${label(file)}`" loading="lazy" />
                <span>{{ label(file) }}</span>
                <small v-if="file.box">{{ file.box.width }} × {{ file.box.height }}</small>
              </button>
            </div>
          </div>
        </section>

        <section class="archive-browser-text">
          <div class="form-card">
            <p class="eyebrow">只读原始记录 · IMMUTABLE</p>
            <h2>OCR 原始文本</h2>
            <pre v-if="page.ocr_current" class="proofread-raw-text">{{ page.ocr_current.raw_text || "（OCR 原文为空）" }}</pre>
            <pre v-else-if="page.ocr_raw" class="proofread-raw-text">{{ page.ocr_raw.text || "（OCR 原文为空）" }}</pre>
            <p v-else class="notice">这页没有 OCR 原始记录；不会用人工文本冒充 OCR 原文。</p>
            <p v-if="page.ocr_current" class="field-hint">
              引擎：{{ page.ocr_current.provider }} / {{ page.ocr_current.model }} · 第 {{ page.ocr_current.version_no }} 次识别 · {{ formatDateTime(page.ocr_current.finished_at ?? page.ocr_current.created_at) }}
            </p>
            <p v-else-if="page.ocr_raw" class="field-hint">引擎：{{ page.ocr_raw.engine ?? "未记录" }} · 入档 {{ formatDateTime(page.ocr_raw.created_at) }}</p>
          </div>
          <div class="form-card">
            <p class="eyebrow">当前正式版本 · PROOFREAD</p>
            <h2>当前正式校对文本</h2>
            <p class="field-hint">最新正式版本：第 {{ workspace.official?.version_no ?? 0 }} 版 · 仅阅读；草稿请到校对工作台继续编辑。</p>
            <pre v-if="workspace.official" class="proofread-history-text archive-browser-proofread-text">{{ workspace.official.text || "（空文本）" }}</pre>
            <p v-else class="notice">还没有正式提交的人工校对版本。</p>
            <div class="action-row">
              <RouterLink class="button button--paper button--small" :to="{ name: 'archive-proofread', params: { id: pageId } }">进入人工校对</RouterLink>
              <RouterLink class="button button--paper button--small" :to="{ name: 'archive-proofread-history', params: { id: pageId } }">查看全部版本</RouterLink>
            </div>
          </div>
        </section>
      </div>
    </template>
  </section>
</template>
