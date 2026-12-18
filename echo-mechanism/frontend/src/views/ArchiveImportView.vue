<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import { apiRequest } from "@/api/client";
import type {
  ArchiveFailure,
  ArchiveImportDetail,
  ArchiveImportRequest,
  ArchivePageListResponse,
  ArchivePageSummary,
  ArchivePreview,
  ArchiveSource,
  ArchiveSourceListResponse,
} from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import {
  authorizationLabel,
  formatDateTime,
  formatHistoricalTime,
  moderationLabel,
  proofreadLabel,
} from "@/utils/format";

const auth = useAuthStore();
const form = reactive({
  manifest_path: "",
  output_dir: "",
  input_dir: "",
  ocr_data_dir: "",
});
const preview = ref<ArchivePreview | null>(null);
const previewedPayload = ref<ArchiveImportRequest | null>(null);
const result = ref<ArchiveImportDetail | null>(null);
const sources = ref<ArchiveSource[]>([]);
const recentPages = ref<ArchivePageSummary[]>([]);
const busy = ref<"" | "preview" | "import">("");
const error = ref("");
const message = ref("");
const historyError = ref("");

const previewPages = computed(() => preview.value?.pages ?? []);
const failureRows = computed<ArchiveFailure[]>(() => {
  if (result.value) return result.value.failures;
  return preview.value?.failures ?? [];
});
const isPreviewCurrent = computed(() => {
  if (!preview.value || !previewedPayload.value) return false;
  return JSON.stringify(buildPayload()) === JSON.stringify(previewedPayload.value);
});
const hasPreviewFailures = computed(() => failureRows.value.length > 0);

function buildPayload(): ArchiveImportRequest {
  const payload: ArchiveImportRequest = {
    manifest_path: form.manifest_path.trim(),
    output_dir: form.output_dir.trim(),
  };
  if (form.input_dir.trim()) payload.input_dir = form.input_dir.trim();
  if (form.ocr_data_dir.trim()) payload.ocr_data_dir = form.ocr_data_dir.trim();
  return payload;
}

function clearMessages(): void {
  error.value = "";
  message.value = "";
}

async function runPreview(): Promise<void> {
  clearMessages();
  if (!form.manifest_path.trim() || !form.output_dir.trim()) {
    error.value = "请先填写 manifest.json 的完整路径和预处理输出目录。";
    return;
  }
  busy.value = "preview";
  result.value = null;
  try {
    const payload = buildPayload();
    preview.value = await apiRequest<ArchivePreview>("/admin/archive/imports/preview", {
      method: "POST",
      body: payload,
    });
    previewedPayload.value = payload;
  } catch (caught) {
    preview.value = null;
    previewedPayload.value = null;
    error.value = caught instanceof Error ? caught.message : "预览失败，请检查路径和文件。";
  } finally {
    busy.value = "";
  }
}

async function confirmImport(): Promise<void> {
  if (!preview.value || !previewedPayload.value || !isPreviewCurrent.value) {
    error.value = "输入内容在预览后有变化，请重新预览。";
    return;
  }
  if (preview.value.new_pages === 0) {
    error.value = "预览中没有可新增的页面，不需要确认导入。";
    return;
  }
  clearMessages();
  busy.value = "import";
  try {
    const imported = await apiRequest<ArchiveImportDetail>("/admin/archive/imports", {
      method: "POST",
      body: {
        ...previewedPayload.value,
        expected_manifest_sha256: preview.value.manifest_sha256,
        expected_preview_token: preview.value.preview_token,
      },
    });
    result.value = imported;
    preview.value = null;
    previewedPayload.value = null;
    message.value = `导入完成：新增 ${imported.imported_pages} 页，跳过重复 ${imported.duplicate_pages} 页，失败 ${imported.failed_pages} 页。所有内容保持私有，不会自动进入回声池。`;
    await loadHistory();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "导入没有完成，请稍后重试。";
  } finally {
    busy.value = "";
  }
}

async function loadHistory(): Promise<void> {
  historyError.value = "";
  try {
    const [sourceData, pageData] = await Promise.all([
      apiRequest<ArchiveSourceListResponse>("/admin/archive/imports?limit=10"),
      apiRequest<ArchivePageListResponse>("/admin/archive/pages?limit=10"),
    ]);
    sources.value = sourceData.items;
    recentPages.value = pageData.items;
  } catch (caught) {
    historyError.value = caught instanceof Error ? caught.message : "导入记录加载失败。";
  }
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

onMounted(loadHistory);
</script>

<template>
  <section class="content-page">
    <p class="eyebrow">北秋漂流本 · ARCHIVE IMPORT</p>
    <h1>档案批量导入</h1>
    <p class="page-lead">
      读取预处理目录里的 <code>manifest.json</code>，先只读预览，再确认写入 Echo Mechanism 的私有档案库。
      这里不执行任何上游脚本、不调用外部 AI，也不会把档案页变成公开原声或回声池候选。
    </p>
    <div class="action-row archive-top-actions">
      <RouterLink class="button button--paper button--small" :to="{ name: 'admin' }">← 返回审核后台</RouterLink>
      <span class="muted-text">当前操作者：{{ auth.user?.display_name }}（仅管理员）</span>
    </div>

    <div class="notice">
      <p>
        真实导入内容默认<strong>私有、未审核、授权缺失</strong>，只保存在管理员可读的档案表与受保护目录中。
        上游 OCR 的 <code>auth_level</code> 或 manifest 的 <code>authorization_status</code> 只作为来源追溯标签，
        <strong>绝不会</strong>被当作 Echo Mechanism 的有效授权。即使人工校对文件标为完成，也需要独立的审核与授权登记。
      </p>
    </div>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>

    <form class="form-card form-stack" aria-label="档案导入预览表单" @submit.prevent="runPreview">
      <div class="field">
        <label for="archive-manifest-path">1. manifest.json 的完整本地路径（必填）</label>
        <input
          id="archive-manifest-path"
          v-model="form.manifest_path"
          autocomplete="off"
          maxlength="2000"
          placeholder="例如：D:\虚构资料\预处理输出\manifest.json"
        />
        <p class="field-hint">通常位于预处理输出目录根部。请用资源管理器复制完整路径，不需要上传文件。</p>
      </div>
      <div class="field">
        <label for="archive-output-dir">2. 预处理输出目录（必填）</label>
        <input
          id="archive-output-dir"
          v-model="form.output_dir"
          autocomplete="off"
          maxlength="2000"
          placeholder="例如：D:\虚构资料\预处理输出"
        />
        <p class="field-hint">包含 manifest 指向的 <code>pages</code> 与 <code>regions</code> 的目录。导入只读取它，不改写它。</p>
      </div>
      <div class="form-grid form-grid--two">
        <div class="field">
          <label for="archive-input-dir">原始扫描目录（可选覆盖）</label>
          <input
            id="archive-input-dir"
            v-model="form.input_dir"
            autocomplete="off"
            maxlength="2000"
            placeholder="仅当原图目录已移动时填写"
          />
          <p class="field-hint">留空使用 manifest 的 <code>input_dir</code>；移动过目录时填写新位置。</p>
        </div>
        <div class="field">
          <label for="archive-ocr-dir">OCR 校对数据目录（可选）</label>
          <input
            id="archive-ocr-dir"
            v-model="form.ocr_data_dir"
            autocomplete="off"
            maxlength="2000"
            placeholder="例如：D:\虚构资料\ocr_proof"
          />
          <p class="field-hint">
            可填 <code>ocr_proof</code> 或 <code>ocr_proof\data</code>，按 page_id 匹配
            <code>pages</code> 与 <code>annotations</code>；没有就留空。
          </p>
        </div>
      </div>
      <div class="action-row">
        <button class="button button--primary" type="submit" :disabled="busy !== ''">
          {{ busy === "preview" ? "正在只读预览……" : "只读预览（不写库）" }}
        </button>
        <span class="muted-text">预览会检查每页文件、路径安全、OCR、日期与重复内容。</span>
      </div>
    </form>

    <section class="admin-section" aria-labelledby="archive-preview-title">
      <div class="section-heading">
        <div>
          <p class="eyebrow">预览结果 · 尚未写入</p>
          <h2 id="archive-preview-title">先看清，再导入</h2>
        </div>
        <p class="section-heading__note">没有预览时不会创建任何档案批次、图片副本或 OCR 文本记录。</p>
      </div>

      <div v-if="preview" class="archive-preview">
        <dl class="status-list status-list--inline">
          <div><dt>manifest</dt><dd>{{ preview.manifest_name }} · v{{ preview.manifest_version }}</dd></div>
          <div><dt>SHA-256 前缀</dt><dd><code>{{ preview.manifest_sha256.slice(0, 16) }}…</code></dd></div>
        </dl>
        <div class="stat-grid">
          <div class="stat-card"><span>清单页数</span><strong>{{ preview.total_pages }}</strong></div>
          <div class="stat-card"><span>可新增</span><strong>{{ preview.new_pages }}</strong></div>
          <div class="stat-card"><span>已导入，会跳过</span><strong>{{ preview.duplicate_pages }}</strong></div>
          <div class="stat-card stat-card--warm"><span>失败/冲突</span><strong>{{ preview.failed_pages }}</strong></div>
        </div>
        <p v-if="!isPreviewCurrent" class="form-message form-message--warm" role="status">
          路径表单在预览后有改动，请重新点击“只读预览”，旧预览不能用来确认导入。
        </p>
        <div v-else-if="preview.new_pages > 0" class="action-row archive-confirm-row">
          <button
            class="button button--primary"
            type="button"
            :disabled="busy !== ''"
            @click="confirmImport"
          >
            {{ busy === "import" ? "正在确认导入……" : `确认导入 ${preview.new_pages} 页（全部保持私有）` }}
          </button>
          <span class="muted-text">确认时还会重新校验 manifest 与文件；预览后变化会拒绝导入。</span>
        </div>
        <p v-else class="muted-text">没有可新增的页面：全部已存在、失败或冲突，不需要确认导入。</p>

        <h3>页面预览</h3>
        <div v-if="previewPages.length" class="table-wrap archive-table">
          <table>
            <thead>
              <tr>
                <th>状态</th><th>page_id</th><th>来源图片</th><th>分类</th><th>分区</th>
                <th>人工校对</th><th>历史日期</th><th>上游授权标签</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="page in previewPages" :key="`${page.page_index}-${page.page_id}`">
                <td>
                  <span class="status-tag" :class="page.status === 'new' ? 'status-tag--ok' : 'status-tag--warm'">
                    {{ page.status === "new" ? "新增" : "已存在，跳过" }}
                  </span>
                </td>
                <td>{{ page.page_id }}</td>
                <td class="archive-path-cell">{{ page.source_file ?? "—" }}</td>
                <td>{{ page.page_type ? pageTypeLabel(page.page_type) : "—" }}</td>
                <td>{{ page.region_count }}</td>
                <td>{{ proofreadLabel(page.proofread_status) }}</td>
                <td>{{ formatHistoricalTime(page.historical_date) }}</td>
                <td>{{ page.upstream_auth_label ?? "—" }}<small>（仅供参考）</small></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="muted-text">清单中没有可新增或重复的页面，请查看下方失败原因。</p>

        <template v-if="hasPreviewFailures">
          <h3>失败与冲突（{{ failureRows.length }}）</h3>
          <div class="table-wrap archive-table">
            <table>
              <thead>
                <tr><th>清单行</th><th>page_id</th><th>来源</th><th>阶段</th><th>错误代码</th><th>原因</th></tr>
              </thead>
              <tbody>
                <tr v-for="failure in failureRows" :key="`${failure.page_index}-${failure.error_code}-${failure.message}`">
                  <td>第 {{ failure.page_index }} 项</td>
                  <td>{{ failure.page_id ?? "—" }}</td>
                  <td class="archive-path-cell">{{ failure.source_file ?? "—" }}</td>
                  <td>{{ failure.stage }}</td>
                  <td><code>{{ failure.error_code }}</code></td>
                  <td>{{ failure.message }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>
      <p v-else-if="result" class="muted-text">最近一次预览已确认并导入；详细内容见下方“最近一次导入结果”。</p>
      <p v-else class="muted-text">还没有预览。填写上面两个必填路径后点击“只读预览”。</p>
    </section>

    <section v-if="result" class="admin-section" aria-labelledby="archive-result-title">
      <div class="section-heading">
        <div>
          <p class="eyebrow">已确认 · 私有档案</p>
          <h2 id="archive-result-title">最近一次导入结果</h2>
        </div>
        <p class="section-heading__note">
          批次编号 <code>{{ result.id }}</code> · {{ formatDateTime(result.created_at) }}
        </p>
      </div>
      <div class="stat-grid">
        <div class="stat-card"><span>清单页数</span><strong>{{ result.manifest_pages }}</strong></div>
        <div class="stat-card"><span>本次新增</span><strong>{{ result.imported_pages }}</strong></div>
        <div class="stat-card"><span>重复跳过</span><strong>{{ result.duplicate_pages }}</strong></div>
        <div class="stat-card stat-card--warm"><span>失败记录</span><strong>{{ result.failed_pages }}</strong></div>
      </div>
      <div v-if="result.failures.length" class="table-wrap archive-table">
        <table>
          <thead>
            <tr><th>清单行</th><th>page_id</th><th>来源</th><th>阶段</th><th>错误代码</th><th>原因</th></tr>
          </thead>
          <tbody>
            <tr v-for="failure in result.failures" :key="`${failure.page_index}-${failure.error_code}`">
              <td>第 {{ failure.page_index }} 项</td>
              <td>{{ failure.page_id ?? "—" }}</td>
              <td class="archive-path-cell">{{ failure.source_file ?? "—" }}</td>
              <td>{{ failure.stage }}</td>
              <td><code>{{ failure.error_code }}</code></td>
              <td>{{ failure.message }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="muted-text">本次所有清单页面均已成功新增。</p>
      <div class="action-row">
        <RouterLink class="button button--paper button--small" :to="{ name: 'archive-import' }">继续预览其他清单</RouterLink>
        <span class="muted-text">失败原因已保存在导入批次中，不会把失败页伪装成正常档案。</span>
      </div>
    </section>

    <section class="admin-section" aria-labelledby="archive-history-title">
      <div class="section-heading">
        <div>
          <p class="eyebrow">来源可追溯 · 管理员只读</p>
          <h2 id="archive-history-title">最近的私有档案</h2>
        </div>
        <p class="section-heading__note">文件名与哈希来自 manifest；绝对本地路径不会在这里返回。</p>
      </div>
      <p v-if="historyError" class="form-message form-message--error" role="alert">{{ historyError }}</p>

      <h3>导入批次</h3>
      <div v-if="sources.length" class="table-wrap archive-table">
        <table>
          <thead>
            <tr><th>时间</th><th>manifest</th><th>摘要前缀</th><th>总页数</th><th>新增</th><th>重复</th><th>失败</th></tr>
          </thead>
          <tbody>
            <tr v-for="source in sources" :key="source.id">
              <td>{{ formatDateTime(source.created_at) }}</td>
              <td>{{ source.manifest_name }} <small>v{{ source.manifest_version }}</small></td>
              <td><code>{{ source.manifest_sha256.slice(0, 12) }}…</code></td>
              <td>{{ source.manifest_pages }}</td>
              <td>{{ source.imported_pages }}</td>
              <td>{{ source.duplicate_pages }}</td>
              <td>{{ source.failed_pages }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="muted-text">还没有导入批次。</p>

      <h3>最近导入的页面</h3>
      <div v-if="recentPages.length" class="table-wrap archive-table">
        <table>
          <thead>
            <tr>
              <th>页面</th><th>分类</th><th>分区</th><th>校对</th><th>审核</th><th>授权</th><th>可见性</th><th>入档时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="page in recentPages" :key="page.id">
              <td>
                <RouterLink :to="{ name: 'archive-page-detail', params: { id: page.id } }">
                  {{ page.page_id }}
                </RouterLink>
              </td>
              <td>{{ pageTypeLabel(page.page_type) }}</td>
              <td>{{ page.region_count }}</td>
              <td>{{ proofreadLabel(page.proofread_status) }}</td>
              <td>{{ moderationLabel(page.review_status) }}</td>
              <td>{{ authorizationLabel(page.authorization_status) }}</td>
              <td>{{ page.visibility === "private" ? "私有档案" : page.visibility }}</td>
              <td>{{ formatDateTime(page.created_at) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="muted-text">还没有入档页面。</p>
    </section>
  </section>
</template>
