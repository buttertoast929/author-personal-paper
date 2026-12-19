<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";

import { ApiError, apiRequest, apiUrl } from "@/api/client";
import type {
  ArchiveFileOut,
  ArchiveProofreadMark,
  ArchiveProofreadMarkKind,
  ArchiveProofreadRevision,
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
const recordId = computed(() => String(route.params.id ?? ""));
const historyMode = computed(() => route.name === "archive-proofread-history");

const workspace = ref<ArchiveProofreadingWorkspace | null>(null);
const loading = ref(true);
const error = ref("");
const message = ref("");
const conflict = ref(false);
const saving = ref<"draft" | "submit" | "restore" | null>(null);

const draftText = ref("");
const draftNotes = ref("");
const marks = ref<ArchiveProofreadMark[]>([]);
const loadedSnapshot = ref("");
const expectedVersionNo = ref(0);
const markMessage = ref("");
const editorRef = ref<HTMLTextAreaElement | null>(null);

const selectedFileId = ref<string | null>(null);
const zoom = ref(1);
const offsetX = ref(0);
const offsetY = ref(0);
const dragging = ref(false);
let dragOrigin: { x: number; y: number; offsetX: number; offsetY: number } | null = null;

const page = computed(() => workspace.value?.page ?? null);
const revisions = computed(() => workspace.value?.revisions ?? []);
const currentEditRevision = computed(
  () => workspace.value?.draft ?? workspace.value?.official ?? null,
);
const imageChoices = computed(() => {
  const files = page.value?.files ?? [];
  const order: Record<string, number> = { original: 0, page: 1, region: 2 };
  return files
    .slice()
    .sort((a, b) => (order[a.role] ?? 9) - (order[b.role] ?? 9) || a.ordinal - b.ordinal)
    .map((file) => ({ file, label: imageLabel(file) }));
});
const selectedFile = computed(() => {
  const files = page.value?.files ?? [];
  return files.find((file) => file.id === selectedFileId.value) ?? null;
});
const viewerStyle = computed(() => ({
  transform: `translate(${offsetX.value}px, ${offsetY.value}px) scale(${zoom.value})`,
}));
const isDirty = computed(() => snapshot() !== loadedSnapshot.value);

function snapshot(): string {
  return JSON.stringify({
    text: draftText.value,
    notes: draftNotes.value,
    marks: marks.value.map((item) => ({ ...item })),
  });
}

function imageLabel(file: ArchiveFileOut): string {
  if (file.role === "original") return "原始扫描";
  if (file.role === "page") return "处理后整页";
  return `分区 #${file.ordinal}`;
}

function fileUrl(file: ArchiveFileOut): string {
  return apiUrl(`/api/v1/admin/archive/files/${file.id}`);
}

function markKindLabel(kind: ArchiveProofreadMarkKind): string {
  return kind === "uncertain" ? "不确定" : "未识别";
}

function resetImageViewer(target: ArchiveProofreadingWorkspace): void {
  const files = target.page.files;
  const preferred =
    files.find((file) => file.role === "original") ??
    files.find((file) => file.role === "page") ??
    files[0];
  selectedFileId.value = preferred?.id ?? null;
  zoom.value = 1;
  offsetX.value = 0;
  offsetY.value = 0;
  dragging.value = false;
  dragOrigin = null;
}

function resetTransform(): void {
  zoom.value = 1;
  offsetX.value = 0;
  offsetY.value = 0;
}

function chooseImage(file: ArchiveFileOut): void {
  selectedFileId.value = file.id;
  resetTransform();
}

function zoomBy(delta: number): void {
  zoom.value = Math.round(Math.min(3, Math.max(0.5, zoom.value + delta)) * 100) / 100;
}

function startDrag(event: PointerEvent): void {
  if (event.button !== 0 || !selectedFile.value) return;
  event.preventDefault();
  dragging.value = true;
  dragOrigin = {
    x: event.clientX,
    y: event.clientY,
    offsetX: offsetX.value,
    offsetY: offsetY.value,
  };
  (event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId);
}

function moveDrag(event: PointerEvent): void {
  if (!dragging.value || !dragOrigin) return;
  offsetX.value = dragOrigin.offsetX + event.clientX - dragOrigin.x;
  offsetY.value = dragOrigin.offsetY + event.clientY - dragOrigin.y;
}

function endDrag(event: PointerEvent): void {
  if (!dragging.value) return;
  dragging.value = false;
  dragOrigin = null;
  (event.currentTarget as HTMLElement).releasePointerCapture?.(event.pointerId);
}

function applyWorkspace(target: ArchiveProofreadingWorkspace, resetEditor = true): void {
  const previousPageId = workspace.value?.page.id;
  workspace.value = target;
  expectedVersionNo.value = target.head_version_no;
  if (resetEditor) {
    const working = target.draft ?? target.official;
    draftText.value = working?.text ?? target.page.proofread?.text ?? "";
    // 旧版本（尤其是导入时的上游校对说明）留在历史里；新一次编辑从草稿自己的说明继续，
    // 没有草稿则从空白说明开始，避免把“导入带入”误当成这次正式校对的说明。
    draftNotes.value = target.draft?.notes ?? "";
    marks.value = (working?.uncertain_marks ?? []).map((item) => ({ ...item }));
    loadedSnapshot.value = snapshot();
    markMessage.value = "";
    conflict.value = false;
  }
  const files = target.page.files;
  if (
    previousPageId !== target.page.id ||
    !files.some((file) => file.id === selectedFileId.value)
  ) {
    resetImageViewer(target);
  }
}

function handleFailure(caught: unknown, fallback: string): void {
  message.value = "";
  error.value = caught instanceof Error ? caught.message : fallback;
  conflict.value = caught instanceof ApiError && caught.status === 409;
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  conflict.value = false;
  try {
    const target = await apiRequest<ArchiveProofreadingWorkspace>(
      `/admin/archive/pages/${recordId.value}/proofreading`,
    );
    applyWorkspace(target);
  } catch (caught) {
    workspace.value = null;
    error.value = caught instanceof Error ? caught.message : "校对工作台加载失败。";
  } finally {
    loading.value = false;
  }
}

async function refreshLatest(): Promise<void> {
  if (
    isDirty.value &&
    !window.confirm("读取最新版本会放弃当前未保存的校对内容，确定继续吗？")
  ) {
    return;
  }
  message.value = "";
  await load();
}

function payload() {
  return {
    text: draftText.value,
    notes: draftNotes.value || null,
    uncertain_marks: marks.value.map((item) => ({ ...item })),
    expected_version_no: expectedVersionNo.value,
  };
}

async function saveDraft(): Promise<void> {
  if (saving.value) return;
  saving.value = "draft";
  error.value = "";
  message.value = "";
  conflict.value = false;
  try {
    const result = await apiRequest<ArchiveProofreadingWorkspace>(
      `/admin/archive/pages/${recordId.value}/proofreading/drafts`,
      { method: "POST", body: payload() },
    );
    applyWorkspace(result);
    message.value = `已保存草稿（第 ${result.draft?.version_no ?? result.head_version_no} 版）。草稿还没有替换当前正式文本。`;
  } catch (caught) {
    handleFailure(caught, "保存草稿失败，请稍后重试。");
  } finally {
    saving.value = null;
  }
}

async function submitProofread(): Promise<void> {
  if (saving.value) return;
  const hint = marks.value.length
    ? "仍有不确定或未识别标注，提交后校对状态会显示为需要复核。"
    : "提交后会生成一条新的正式校对版本。";
  if (
    !window.confirm(
      `${hint}如果本页已经审核通过，内容发生变化后会重新进入待审核。确定提交吗？`,
    )
  ) {
    return;
  }
  saving.value = "submit";
  error.value = "";
  message.value = "";
  conflict.value = false;
  try {
    const result = await apiRequest<ArchiveProofreadingWorkspace>(
      `/admin/archive/pages/${recordId.value}/proofreading/submit`,
      { method: "POST", body: payload() },
    );
    applyWorkspace(result);
    message.value = `已提交校对（第 ${result.official?.version_no ?? result.head_version_no} 版）。原始 OCR 未改动。`;
  } catch (caught) {
    handleFailure(caught, "提交校对失败，请稍后重试。");
  } finally {
    saving.value = null;
  }
}

async function restoreRevision(revision: ArchiveProofreadRevision): Promise<void> {
  if (saving.value || revision.status !== "submitted") return;
  const dirtyHint = isDirty.value ? "当前未保存的修改会被放弃。" : "";
  if (
    !window.confirm(
      `确定把第 ${revision.version_no} 版恢复为新的当前正式版本吗？不会覆盖历史。${dirtyHint}`,
    )
  ) {
    return;
  }
  saving.value = "restore";
  error.value = "";
  message.value = "";
  conflict.value = false;
  try {
    const result = await apiRequest<ArchiveProofreadingWorkspace>(
      `/admin/archive/pages/${recordId.value}/proofreading/revisions/${revision.id}/restore`,
      {
        method: "POST",
        body: { expected_version_no: expectedVersionNo.value },
      },
    );
    applyWorkspace(result);
    message.value = `已恢复第 ${revision.version_no} 版，并生成新的正式版本（第 ${result.official?.version_no ?? result.head_version_no} 版）。`;
  } catch (caught) {
    handleFailure(caught, "恢复历史版本失败，请稍后重试。");
  } finally {
    saving.value = null;
  }
}

function addMark(kind: ArchiveProofreadMarkKind): void {
  const editor = editorRef.value;
  if (!editor) {
    markMessage.value = "请先在正文编辑器里选中要标注的文字。";
    return;
  }
  const selected = draftText.value.slice(editor.selectionStart ?? 0, editor.selectionEnd ?? 0).trim();
  if (!selected) {
    markMessage.value = "请先在正文编辑器中选中要标注的字词。";
    return;
  }
  if (Array.from(selected).length > 200) {
    markMessage.value = "所选文字太长，请只标注不确定或未识别的字词（不超过 200 字）。";
    return;
  }
  if (marks.value.some((item) => item.text === selected && item.kind === kind)) {
    markMessage.value = "这段文字已经做过相同的标注。";
    return;
  }
  if (marks.value.length >= 50) {
    markMessage.value = "标注最多 50 条，请先移除一些旧标注。";
    return;
  }
  marks.value.push({ text: selected, kind });
  markMessage.value = `已标注为${markKindLabel(kind)}：${selected}`;
}

function removeMark(index: number): void {
  marks.value.splice(index, 1);
  markMessage.value = "已移除这条标注。";
}

async function goAdjacent(id: string | null): Promise<void> {
  if (!id) return;
  if (
    isDirty.value &&
    !window.confirm("当前校对有未保存的修改，确定要换一页吗？")
  ) {
    return;
  }
  message.value = "";
  await router.push({
    name: historyMode.value ? "archive-proofread-history" : "archive-proofread",
    params: { id },
  });
}

watch(
  () => route.params.id,
  (nextId, previousId) => {
    if (nextId && nextId !== previousId) void load();
  },
);

onBeforeRouteLeave(() => {
  if (!isDirty.value || saving.value) return true;
  return window.confirm("校对内容尚未保存，确定离开这个页面吗？");
});

onMounted(load);
</script>

<template>
  <section class="content-page proofread-page">
    <p v-if="loading" class="loading-line" role="status">正在打开校对工作台……</p>

    <template v-else-if="workspace && page">
      <header class="page-heading proofread-heading">
        <div>
          <p class="eyebrow">管理员工作台 · OCR PROOFREADING</p>
          <h1>{{ historyMode ? "校对版本历史" : "OCR 人工校对" }}</h1>
          <p class="page-lead">
            对照左侧图片逐字校对。OCR 原文只读，人工文本每次保存都会留下可追溯版本；
            看不清的字请不要猜补，选中后标记为不确定或未识别。所有内容仍是私有档案，不会自动成为公开原声。
          </p>
        </div>
        <div class="action-row proofread-nav-actions">
          <RouterLink class="button button--paper button--small" :to="{ name: 'archive-page-detail', params: { id: page.id } }">
            返回档案页
          </RouterLink>
          <RouterLink v-if="historyMode" class="button button--primary button--small" :to="{ name: 'archive-proofread', params: { id: page.id } }">
            回到校对工作台
          </RouterLink>
          <RouterLink v-else class="button button--paper button--small" :to="{ name: 'archive-proofread-history', params: { id: page.id } }">
            校对版本历史（{{ revisions.length }}）
          </RouterLink>
        </div>
      </header>

      <div class="proofread-status-bar" aria-label="档案页独立状态">
        <span><strong>页面</strong>：{{ page.page_id }} · {{ workspace.page_position }} / {{ workspace.source_page_count }}</span>
        <span><strong>校对</strong>：{{ proofreadLabel(page.proofread_status) }}</span>
        <span><strong>审核</strong>：{{ moderationLabel(page.review_status) }}</span>
        <span><strong>授权</strong>：{{ authorizationLabel(page.authorization_status) }}</span>
        <span><strong>可见性</strong>：{{ visibilityLabel(page.visibility) }}</span>
      </div>

      <nav class="proofread-page-nav" aria-label="切换档案页面">
        <button class="button button--paper button--small" type="button" :disabled="!workspace.previous_record_id" @click="goAdjacent(workspace.previous_record_id)">
          ← 上一页
        </button>
        <span class="muted-text">按页面编号排序 · 图片与文本均仅管理员可读</span>
        <button class="button button--paper button--small" type="button" :disabled="!workspace.next_record_id" @click="goAdjacent(workspace.next_record_id)">
          下一页 →
        </button>
      </nav>

      <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
      <p v-if="error && !conflict" class="form-message form-message--error" role="alert">{{ error }}</p>
      <div v-if="conflict" class="proofread-conflict" role="alert">
        <p><strong>这页的校对已被别人更新。</strong>{{ error }}</p>
        <button class="button button--primary button--small" type="button" @click="refreshLatest">
          读取最新版本
        </button>
        <span class="field-hint">当前未保存的输入不会被自动覆盖或提交。</span>
      </div>

      <template v-if="historyMode">
        <section class="proofread-history" aria-labelledby="proofread-history-title">
          <div class="section-heading">
            <div>
              <p class="eyebrow">不可变版本链 · HISTORY</p>
              <h2 id="proofread-history-title">校对版本历史</h2>
            </div>
            <p class="section-heading__note">
              每次保存草稿、提交或恢复都会生成新版本；历史文本和 OCR 原文不会被覆盖。草稿可以查看，但只能把已提交版本恢复为新的正式版本。
            </p>
          </div>
          <div v-if="revisions.length === 0" class="empty-state">
            <h3>还没有人工校对版本</h3>
            <p>回到校对工作台完成第一次人工校对后，版本会出现在这里。</p>
          </div>
          <ol v-else class="proofread-history-list">
            <li v-for="revision in revisions" :key="revision.id" class="proofread-revision-card">
              <div class="proofread-revision-head">
                <div class="proofread-revision-title">
                  <strong>第 {{ revision.version_no }} 版</strong>
                  <span class="status-tag" :class="revision.status === 'submitted' ? 'status-tag--ok' : 'status-tag--warm'">
                    {{ revision.status === "submitted" ? "已提交" : "草稿" }}
                  </span>
                  <span v-if="workspace.official?.id === revision.id" class="status-tag status-tag--neutral">当前正式版</span>
                  <span v-if="workspace.draft?.id === revision.id" class="status-tag status-tag--neutral">当前草稿</span>
                </div>
                <span class="muted-text proofread-revision-meta">
                  {{ formatDateTime(revision.created_at) }} · {{ revision.created_by?.display_name ?? "导入/系统" }}
                  <template v-if="revision.submitted_at"> · 提交于 {{ formatDateTime(revision.submitted_at) }}</template>
                </span>
              </div>
              <p v-if="revision.restored_from_version_no" class="field-hint">
                恢复自第 {{ revision.restored_from_version_no }} 版，并作为新版本保存。
              </p>
              <p v-if="revision.notes" class="proofread-revision-notes"><strong>校对说明：</strong>{{ revision.notes }}</p>
              <ul v-if="revision.uncertain_marks.length" class="proofread-revision-marks">
                <li v-for="(mark, index) in revision.uncertain_marks" :key="`${revision.id}-mark-${index}`">
                  <span class="status-tag status-tag--warm">{{ markKindLabel(mark.kind) }}</span>
                  <span>{{ mark.text }}</span>
                </li>
              </ul>
              <pre class="proofread-history-text">{{ revision.text || "（空文本）" }}</pre>
              <div class="action-row">
                <button v-if="revision.status === 'submitted'" class="button button--paper button--small" type="button" :disabled="!!saving" @click="restoreRevision(revision)">
                  {{ saving === "restore" ? "正在恢复……" : "恢复为新的正式版本" }}
                </button>
                <span v-else class="field-hint">草稿仅供查看，不能直接恢复为正式版；请回到工作台继续编辑并提交。</span>
              </div>
            </li>
          </ol>
        </section>
      </template>

      <div v-else class="proofread-workspace-grid">
        <aside class="proofread-image-panel" aria-label="档案图片校对参照">
          <div class="proofread-image-toolbar">
            <div class="proofread-image-choices" role="group" aria-label="选择参照图片">
              <button
                v-for="choice in imageChoices"
                :key="choice.file.id"
                class="proofread-image-choice"
                :class="{ 'proofread-image-choice--active': selectedFileId === choice.file.id }"
                type="button"
                :aria-pressed="selectedFileId === choice.file.id"
                @click="chooseImage(choice.file)"
              >
                {{ choice.label }}
              </button>
            </div>
            <div class="proofread-zoom-tools" role="group" aria-label="图片缩放与复位">
              <button class="button button--paper button--small" type="button" @click="zoomBy(-0.25)">缩小</button>
              <span class="proofread-zoom-value" aria-live="polite">{{ Math.round(zoom * 100) }}%</span>
              <button class="button button--paper button--small" type="button" @click="zoomBy(0.25)">放大</button>
              <button class="button button--quiet button--small" type="button" @click="resetTransform">复位</button>
            </div>
          </div>
          <div
            class="proofread-image-stage"
            :class="{ 'proofread-image-stage--dragging': dragging }"
            @pointerdown="startDrag"
            @pointermove="moveDrag"
            @pointerup="endDrag"
            @pointercancel="endDrag"
          >
            <img
              v-if="selectedFile"
              :src="fileUrl(selectedFile)"
              :alt="`${page.page_id} 的 ${imageLabel(selectedFile)}`"
              :style="viewerStyle"
              draggable="false"
            />
            <p v-else class="muted-text">这页没有可查看的图片。</p>
          </div>
          <p v-if="selectedFile" class="field-hint">
            {{ selectedFile.display_name }} · {{ imageLabel(selectedFile) }}
            <template v-if="selectedFile.box"> · 分区坐标（{{ selectedFile.box.x }}, {{ selectedFile.box.y }}），{{ selectedFile.box.width }} × {{ selectedFile.box.height }}</template>
            · 图片由管理员会话保护
          </p>
          <p class="field-hint">按住图片拖动可查看局部；缩放 {{ Math.round(zoom * 100) }}%，复位会回到原始大小。</p>
        </aside>

        <div class="proofread-editor-panel">
          <section class="proofread-raw" aria-labelledby="proofread-raw-title">
            <div class="proofread-editor-title-row">
              <div>
                <p class="eyebrow">只读原始记录 · IMMUTABLE</p>
                <h2 id="proofread-raw-title">OCR 原始文本</h2>
              </div>
              <span class="field-hint">人工修改永远不会覆盖这里</span>
            </div>
            <pre v-if="page.ocr_raw" class="proofread-raw-text">{{ page.ocr_raw.text || "（OCR 原文为空）" }}</pre>
            <p v-else class="notice">这页没有 OCR 原始记录；不会用人工文本冒充 OCR 原文，也不会自动补写。</p>
            <p v-if="page.ocr_raw" class="field-hint">
              引擎：{{ page.ocr_raw.engine ?? "未记录" }} · 入档 {{ formatDateTime(page.ocr_raw.created_at) }}
            </p>
          </section>

          <section class="proofread-editor" aria-labelledby="proofread-editor-title">
            <div class="proofread-editor-title-row">
              <div>
                <p class="eyebrow">人工工作版本 · WORKING COPY</p>
                <h2 id="proofread-editor-title">人工校对</h2>
              </div>
              <span class="field-hint">
                {{ currentEditRevision ? `${currentEditRevision.status === "draft" ? "草稿" : "正式版"} · 第 ${currentEditRevision.version_no} 版` : "尚无人工校对版本" }}
              </span>
            </div>

            <div class="field">
              <label for="proofread-text">校对正文</label>
              <textarea
                id="proofread-text"
                ref="editorRef"
                v-model="draftText"
                class="proofread-textarea"
                rows="16"
                maxlength="200000"
                spellcheck="false"
                placeholder="对照左侧图片，把识别有误的内容校在这里，保留原有段落和换行。看不清的字不要猜补，请选中后标记为不确定或未识别。"
              ></textarea>
            </div>
            <p class="field-hint">提交的文本会原样保留换行与段落；不会自动编造或补全看不清的手写内容。</p>

            <div class="proofread-mark-tools" aria-label="不确定文字标注">
              <button class="button button--paper button--small" type="button" @mousedown.prevent @click="addMark('uncertain')">
                标记所选为不确定
              </button>
              <button class="button button--paper button--small" type="button" @mousedown.prevent @click="addMark('unreadable')">
                标记所选为未识别
              </button>
              <span v-if="markMessage" class="field-hint" role="status">{{ markMessage }}</span>
            </div>
            <ul v-if="marks.length" class="proofread-mark-list">
              <li v-for="(mark, index) in marks" :key="`${mark.kind}-${mark.text}-${index}`">
                <span class="status-tag status-tag--warm">{{ markKindLabel(mark.kind) }}</span>
                <span>{{ mark.text }}</span>
                <button class="text-button" type="button" :aria-label="`移除标注：${mark.text}`" @click="removeMark(index)">移除</button>
              </li>
            </ul>

            <div class="field">
              <label for="proofread-notes">校对说明（可选）</label>
              <textarea
                id="proofread-notes"
                v-model="draftNotes"
                class="proofread-notes"
                rows="3"
                maxlength="2000"
                placeholder="例如：已对照原图；第三段第二行看不清，未作猜测。"
              ></textarea>
            </div>

            <div class="action-row proofread-actions">
              <button class="button button--paper" type="button" :disabled="!!saving" @click="saveDraft">
                {{ saving === "draft" ? "正在保存草稿……" : "保存草稿" }}
              </button>
              <button class="button button--primary" type="button" :disabled="!!saving" @click="submitProofread">
                {{ saving === "submit" ? "正在提交……" : "提交校对" }}
              </button>
              <span v-if="isDirty" class="editor-unsaved">有尚未保存的修改</span>
            </div>
            <p class="field-hint">
              保存草稿不会替换当前正式文本；提交会生成新的正式版本。如果本页已经审核通过，正式内容变化后会重新进入待审核。
            </p>
          </section>
        </div>
      </div>
    </template>

    <div v-else class="empty-state">
      <h2>校对工作台暂时无法打开</h2>
      <p role="alert">{{ error || "没有找到这页档案。" }}</p>
      <button class="button button--primary button--small" type="button" @click="load">重新读取</button>
    </div>
  </section>
</template>
