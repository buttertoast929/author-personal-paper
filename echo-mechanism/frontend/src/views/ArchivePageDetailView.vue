<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";

import { apiRequest, apiUrl } from "@/api/client";
import type { ArchiveFileOut, ArchivePageDetail } from "@/api/types";
import {
  authorizationLabel,
  formatDateTime,
  formatHistoricalTime,
  moderationLabel,
  proofreadLabel,
  visibilityLabel,
} from "@/utils/format";

const route = useRoute();
const recordId = computed(() => String(route.params.id ?? ""));
const page = ref<ArchivePageDetail | null>(null);
const loading = ref(true);
const error = ref("");

const originalFile = computed(
  () => page.value?.files.find((file) => file.role === "original") ?? null,
);
const processedFile = computed(
  () => page.value?.files.find((file) => file.role === "page") ?? null,
);
const regionFiles = computed(
  () =>
    page.value?.files
      .filter((file) => file.role === "region")
      .slice()
      .sort((a, b) => a.ordinal - b.ordinal) ?? [],
);

function fileUrl(file: ArchiveFileOut): string {
  return apiUrl(`/api/v1/admin/archive/files/${file.id}`);
}

function pageTypeLabel(value: string): string {
  const labels: Record<string, string> = {
    text: "文字页",
    mixed: "图文混排",
    image: "图像页",
    blank: "空白页",
  };
  return labels[value] ?? value;
}

function pretty(value: unknown): string {
  return JSON.stringify(value, null, 2) ?? "—";
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    page.value = await apiRequest<ArchivePageDetail>(`/admin/archive/pages/${recordId.value}`);
  } catch (caught) {
    page.value = null;
    error.value = caught instanceof Error ? caught.message : "档案页面加载失败。";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page">
    <p class="eyebrow">私有档案页 · ARCHIVE PAGE</p>
    <div v-if="page">
      <h1>{{ page.page_id }}</h1>
      <div class="action-row archive-top-actions">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-import' }">
          ← 返回档案导入
        </RouterLink>
        <RouterLink class="button button--primary button--small" :to="{ name: 'archive-proofread', params: { id: page.id } }">
          进入人工校对工作台
        </RouterLink>
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-proofread-history', params: { id: page.id } }">
          校对版本历史
        </RouterLink>
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-page-browser', params: { id: page.id } }">
          浏览页面与分区
        </RouterLink>
        <span class="muted-text">仅管理员可读 · 不是公开原声</span>
      </div>

      <div class="notice">
        <p>
          这是从北秋漂流本预处理输出导入的<strong>私有档案页</strong>。它没有自动生成原声，也没有进入
          <RouterLink class="inline-link inline-link--small" :to="{ name: 'echo-pool' }">回声池</RouterLink>。
          上游的 OCR 授权级别只作来源标签；独立审核与授权状态仍显示在下面。
        </p>
      </div>

      <dl class="status-list status-list--inline archive-status-grid">
        <div><dt>可见性</dt><dd>{{ visibilityLabel(page.visibility) }}（{{ page.visibility }}）</dd></div>
        <div><dt>人工校对</dt><dd>{{ proofreadLabel(page.proofread_status) }}（{{ page.proofread_status }}）</dd></div>
        <div><dt>审核状态</dt><dd>{{ moderationLabel(page.review_status) }}（{{ page.review_status }}）</dd></div>
        <div><dt>内容授权</dt><dd>{{ authorizationLabel(page.authorization_status) }}（{{ page.authorization_status }}）</dd></div>
        <div><dt>历史日期</dt><dd>{{ formatHistoricalTime(page.historical_date) }}</dd></div>
        <div><dt>页面分类</dt><dd>{{ pageTypeLabel(page.page_type) }} · 置信度 {{ page.classification_confidence ?? "未记录" }}</dd></div>
        <div><dt>上游 OCR 状态</dt><dd>{{ page.upstream_ocr_status ?? "未记录" }}</dd></div>
        <div><dt>上游人工状态</dt><dd>{{ page.upstream_manual_review_status ?? "未记录" }}</dd></div>
        <div><dt>上游授权字段</dt><dd>{{ page.upstream_authorization_status ?? "未记录" }}（不作为授权证据）</dd></div>
        <div><dt>上游授权级别标签</dt><dd>{{ page.upstream_auth_label ?? "未记录" }}（仅来源标签）</dd></div>
        <div><dt>来源 manifest</dt><dd>{{ page.manifest_name }} · <code>{{ page.manifest_sha256.slice(0, 16) }}…</code></dd></div>
        <div><dt>入档时间</dt><dd>{{ formatDateTime(page.created_at) }}</dd></div>
      </dl>

      <section class="admin-section" aria-labelledby="archive-files-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">受保护图片关联</p>
            <h2 id="archive-files-title">原图、完整页面与分区</h2>
          </div>
          <p class="section-heading__note">图片通过管理员会话下载，不放在公开静态目录。</p>
        </div>

        <div class="archive-file-grid">
          <article v-if="originalFile" class="archive-file-card">
            <h3>原始扫描图片</h3>
            <a :href="fileUrl(originalFile)" target="_blank" rel="noopener">
              <img :src="fileUrl(originalFile)" :alt="`${originalFile.display_name} 的原始扫描图片`" loading="lazy" />
            </a>
            <p class="archive-path-cell">{{ originalFile.display_name }}</p>
            <small>{{ originalFile.media_type }} · {{ originalFile.size_bytes }} bytes · <code>{{ originalFile.sha256.slice(0, 12) }}…</code></small>
          </article>
          <article v-if="processedFile" class="archive-file-card">
            <h3>完整页面图片</h3>
            <a :href="fileUrl(processedFile)" target="_blank" rel="noopener">
              <img :src="fileUrl(processedFile)" :alt="`${processedFile.display_name} 的预处理完整页面`" loading="lazy" />
            </a>
            <p class="archive-path-cell">{{ processedFile.display_name }}</p>
            <small>{{ processedFile.media_type }} · {{ processedFile.size_bytes }} bytes · <code>{{ processedFile.sha256.slice(0, 12) }}…</code></small>
          </article>
        </div>

        <h3>分区图片（{{ regionFiles.length }}）</h3>
        <div v-if="regionFiles.length" class="archive-file-grid archive-file-grid--regions">
          <article v-for="file in regionFiles" :key="file.id" class="archive-file-card">
            <h4>分区 #{{ file.ordinal }}</h4>
            <a :href="fileUrl(file)" target="_blank" rel="noopener">
              <img :src="fileUrl(file)" :alt="`${file.display_name} 的第 ${file.ordinal} 个分区`" loading="lazy" />
            </a>
            <p class="archive-path-cell">{{ file.display_name }}</p>
            <small v-if="file.box">box: x={{ file.box.x }}, y={{ file.box.y }}, {{ file.box.width }} × {{ file.box.height }} · {{ file.media_type }}</small>
            <small v-else>{{ file.media_type }}</small>
          </article>
        </div>
        <p v-else class="muted-text">这页没有分区图片。</p>
      </section>

      <section class="admin-section" aria-labelledby="archive-text-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">文本版本分开保存</p>
            <h2 id="archive-text-title">OCR 原文与人工校对</h2>
          </div>
          <p class="section-heading__note">原始结果不会被人工版本覆盖；此处仅管理员可见，不进入公开摘要。</p>
        </div>
        <div class="archive-text-grid">
          <article class="archive-text-card">
            <h3>OCR 原始文本</h3>
            <template v-if="page.ocr_current">
              <p class="muted-text">
                当前识别：{{ page.ocr_current.provider }} / {{ page.ocr_current.model }} · 第 {{ page.ocr_current.version_no }} 次识别 · {{ formatDateTime(page.ocr_current.finished_at ?? page.ocr_current.created_at) }}
              </p>
              <pre class="archive-text">{{ page.ocr_current.raw_text || "（OCR 原文为空）" }}</pre>
            </template>
            <template v-else-if="page.ocr_raw">
              <p class="muted-text">
                引擎：{{ page.ocr_raw.engine ?? "未记录" }} · 入档 {{ formatDateTime(page.ocr_raw.created_at) }}
              </p>
              <pre class="archive-text">{{ page.ocr_raw.text || "（OCR 原文为空）" }}</pre>
            </template>
            <p v-else class="muted-text">没有导入 OCR 原始文本；不会用人工文本冒充 OCR 原文。</p>
          </article>
          <article class="archive-text-card">
            <h3>人工校对版本</h3>
            <template v-if="page.proofread">
              <p class="muted-text">
                上游状态：{{ page.proofread.external_status ?? "未记录" }}
                <template v-if="page.proofread.upstream_updated_at"> · 上游更新时间 {{ page.proofread.upstream_updated_at }}</template>
              </p>
              <pre class="archive-text">{{ page.proofread.text || "（人工校对文本为空）" }}</pre>
            </template>
            <p v-else class="muted-text">没有人工校对版本，校对状态为“{{ proofreadLabel(page.proofread_status) }}”。</p>
          </article>
        </div>
      </section>

      <section class="admin-section" aria-labelledby="archive-provenance-title">
        <div class="section-heading">
          <div>
            <p class="eyebrow">只读来源追溯</p>
            <h2 id="archive-provenance-title">文件路径、哈希与预处理详情</h2>
          </div>
        </div>
        <dl class="status-list status-list--inline">
          <div><dt>原始相对路径</dt><dd class="archive-path-cell">{{ page.source_file }}</dd></div>
          <div><dt>完整页面相对路径</dt><dd class="archive-path-cell">{{ page.processed_file }}</dd></div>
          <div><dt>分区来源</dt><dd>{{ page.region_source }} · {{ page.region_count }} 个分区</dd></div>
        </dl>
        <details class="archive-details">
          <summary>预处理元数据 JSON</summary>
          <pre class="archive-text">{{ pretty(page.preprocess) }}</pre>
        </details>
        <details class="archive-details">
          <summary>页面分类特征 JSON</summary>
          <pre class="archive-text">{{ pretty(page.classification_features) }}</pre>
        </details>
      </section>
    </div>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在读取私有档案页……</p>
  </section>
</template>
