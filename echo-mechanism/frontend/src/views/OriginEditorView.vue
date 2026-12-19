<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";

import { apiRequest } from "@/api/client";
import type { OriginDetail, TimePrecision, Visibility } from "@/api/types";
import {
  formatHistoricalTime,
  fromLocalInput,
  toLocalInput,
  visibilityLabel,
} from "@/utils/format";

const route = useRoute();
const router = useRouter();
const originId = computed(() => (typeof route.params.id === "string" ? route.params.id : ""));
const editing = computed(() => Boolean(originId.value));
const loading = ref(editing.value);
const loadedExisting = ref(!editing.value);
const submitting = ref(false);
const error = ref("");
const advancedOpen = ref(editing.value);
const previewOpen = ref(false);

const form = reactive({
  title: "",
  body: "",
  sourceType: "user_text",
  visibility: "private" as Visibility,
  isAnonymous: false,
  precision: "unknown" as TimePrecision,
  year: "",
  month: "",
  day: "",
  publishAtLocal: "",
});
const tagsText = ref("");
const tags = computed(() => splitIdentifiers(tagsText.value));
const tagCount = computed(() => tags.value.length);
const titleCharCount = computed(() => Array.from(form.title).length);
const bodyCharCount = computed(() => Array.from(form.body.replace(/\s/g, "")).length);

function parseOptionalNumber(value: string): number | null {
  if (String(value).trim() === "") return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function splitIdentifiers(value: string): string[] {
  return value
    .split(/[\n,，]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function snapshot(): string {
  return JSON.stringify({ ...form, tagsText: tagsText.value });
}

const savedSnapshot = ref(snapshot());
const isDirty = computed(() => snapshot() !== savedSnapshot.value);

const previewTime = computed(() =>
  formatHistoricalTime({
    precision: form.precision,
    year: parseOptionalNumber(form.year),
    month: form.precision === "month" || form.precision === "day" ? parseOptionalNumber(form.month) : null,
    day: form.precision === "day" ? parseOptionalNumber(form.day) : null,
  }),
);
const previewVisibility = computed(() => visibilityLabel(form.visibility));

function onAdvancedToggle(event: Event): void {
  advancedOpen.value = (event.currentTarget as HTMLDetailsElement).open;
}

function onBeforeUnload(event: BeforeUnloadEvent): void {
  if (!isDirty.value || submitting.value) return;
  event.preventDefault();
  event.returnValue = "";
}

async function loadExisting(): Promise<void> {
  if (!originId.value) return;
  loading.value = true;
  loadedExisting.value = false;
  try {
    const origin = await apiRequest<OriginDetail>(`/origins/${originId.value}`);
    if (!origin.can_manage || !origin.management) {
      error.value = "只有原作者可以编辑这段原声。";
      return;
    }
    form.title = origin.title;
    form.body = origin.body;
    form.sourceType = origin.source_type;
    form.visibility = origin.management.visibility;
    form.isAnonymous = origin.is_anonymous;
    form.precision = origin.content_time.precision;
    form.year = origin.content_time.year?.toString() ?? "";
    form.month = origin.content_time.month?.toString() ?? "";
    form.day = origin.content_time.day?.toString() ?? "";
    form.publishAtLocal = toLocalInput(origin.publish_at);
    tagsText.value = origin.tags.join("\n");
    savedSnapshot.value = snapshot();
    loadedExisting.value = true;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "原声读取失败。";
  } finally {
    loading.value = false;
  }
}

async function focusField(id: string): Promise<void> {
  await nextTick();
  document.getElementById(id)?.focus();
}

async function submit(): Promise<void> {
  error.value = "";
  if (!form.title.trim()) {
    error.value = "请先给这段原声写一个标题。";
    await focusField("origin-title");
    return;
  }
  if (!form.body.trim()) {
    error.value = "正文还是空的。写下想留下的文字后再保存。";
    await focusField("origin-body");
    return;
  }
  if (tagCount.value > 8) {
    error.value = "主题标签最多 8 个，请精简后再保存。";
    await focusField("origin-tags");
    return;
  }
  if (form.publishAtLocal && !fromLocalInput(form.publishAtLocal)) {
    error.value = "计划公开时间格式不正确，请重新选择。";
    await focusField("origin-publish");
    return;
  }
  const unknown = form.precision === "unknown";
  const payload = {
    title: form.title.trim(),
    body: form.body.trim(),
    source_type: form.sourceType,
    visibility: form.visibility,
    is_anonymous: form.isAnonymous,
    content_time_precision: form.precision,
    content_created_year: unknown ? null : parseOptionalNumber(form.year),
    content_created_month:
      unknown || form.precision === "year" ? null : parseOptionalNumber(form.month),
    content_created_day:
      unknown || form.precision === "year" || form.precision === "month"
        ? null
        : parseOptionalNumber(form.day),
    publish_at: fromLocalInput(form.publishAtLocal),
    tag_names: tags.value,
  };
  submitting.value = true;
  try {
    const saved = editing.value
      ? await apiRequest<OriginDetail>(`/origins/${originId.value}`, { method: "PATCH", body: payload })
      : await apiRequest<OriginDetail>("/origins", { method: "POST", body: payload });
    savedSnapshot.value = snapshot();
    await router.push({ name: "origin-detail", params: { id: saved.id } });
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "保存失败，请稍后重试。";
  } finally {
    submitting.value = false;
  }
}

onBeforeRouteLeave(() => {
  if (!isDirty.value || submitting.value) return true;
  return window.confirm("这封信还有未保存的修改。确定要离开吗？");
});

onMounted(() => {
  window.addEventListener("beforeunload", onBeforeUnload);
  void loadExisting();
});
onBeforeUnmount(() => {
  window.removeEventListener("beforeunload", onBeforeUnload);
});
</script>

<template>
  <section class="content-page content-page--narrow origin-editor">
    <p class="eyebrow">{{ editing ? "修改原声 · EDIT" : "留下我的原声 · NEW ORIGIN" }}</p>
    <h1>{{ editing ? "轻轻修改这封信" : "留下我的原声" }}</h1>
    <p class="page-lead">
      把想留下的文字慢慢写在这里。新原声默认仅自己可见、待审核、未授权。
      历史时间可以不知、只知年份或月份——不需要为了填表而猜测。
    </p>

    <p v-if="error" id="origin-form-error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在读取原声……</p>

    <div v-else-if="!loadedExisting" class="notice notice--warm">
      <p>没有载入可编辑的原声，已隐藏编辑表单，避免误覆盖原内容。</p>
      <RouterLink class="button button--paper button--small" :to="{ name: 'origin-detail', params: { id: originId } }">
        返回原声详情
      </RouterLink>
    </div>

    <form v-else class="form-card form-stack origin-editor__form" novalidate @submit.prevent="submit">
      <div class="field">
        <label for="origin-title">标题</label>
        <input
          id="origin-title"
          v-model="form.title"
          maxlength="200"
          placeholder="给这段声音一个名字"
          aria-describedby="origin-title-count"
        />
        <p id="origin-title-count" class="field-hint editor-count">{{ titleCharCount }} / 200 字</p>
      </div>

      <div class="field">
        <label for="origin-body">正文</label>
        <textarea
          id="origin-body"
          v-model="form.body"
          class="editor-body"
          rows="14"
          maxlength="20000"
          placeholder="把想留下的文字写在这里。可以很长，不必急着一次写完。"
          aria-describedby="origin-body-count"
        ></textarea>
        <div class="editor-body-foot">
          <span id="origin-body-count">已写 {{ bodyCharCount }} 字（不算空格和换行）</span>
          <span>最多 20000 字</span>
        </div>
      </div>

      <div class="field">
        <label for="origin-tags">主题标签（可选）</label>
        <textarea id="origin-tags" v-model="tagsText" rows="2" placeholder="例如：旧信、记忆、家书（一行一个，或用逗号分隔）"></textarea>
        <p class="field-hint">
          已填写 {{ tagCount }} 个标签，最多 8 个。标签会与原声一起公开展示，用于回声池中的主题筛选；
          统一转成小写，修改标签也会重新审核。
        </p>
      </div>

      <div class="field">
        <label for="origin-visibility">谁可以读这段原声</label>
        <select id="origin-visibility" v-model="form.visibility">
          <option value="private">私有（仅自己和必要的管理员）</option>
          <option value="selected">指定成员（审核通过后）</option>
          <option value="public">公开（授权 + 审核 + 到时间后）</option>
        </select>
        <p class="field-hint">
          默认是私有。即使选择公开或指定成员，也需要审核通过，并满足授权与公开时间；
          审核通过不等于自动获得公开授权。
        </p>
      </div>

      <p v-if="form.visibility === 'selected'" class="panel-note">
        保存后请到 <RouterLink class="inline-link" :to="{ name: 'invitations' }">我的邀请</RouterLink>
        创建一次性邀请链接。成员登录并主动确认后才有查看资格；原声仍需审核通过。改回私有或公开会清除现有成员关系。
      </p>

      <details class="editor-more" :open="advancedOpen" @toggle="onAdvancedToggle">
        <summary>更多设置（来源、匿名、历史时间与计划公开）</summary>
        <div class="editor-more__body">
          <div class="field">
            <label for="origin-source">这段文字的来源</label>
            <select id="origin-source" v-model="form.sourceType" :disabled="form.sourceType === 'archive_import'">
              <option v-if="form.sourceType === 'archive_import'" value="archive_import">档案条目生成（来源固定）</option>
              <option value="user_text">此刻写下的文字</option>
              <option value="historical_message">历史留言 / 旧信</option>
            </select>
          </div>

          <label class="checkbox-field">
            <input v-model="form.isAnonymous" type="checkbox" />
            <span>匿名显示（对普通用户隐藏作者；管理员和必要审核人员仍可见）</span>
          </label>

          <fieldset class="fieldset">
            <legend>原始内容产生的时间</legend>
            <p class="field-hint">这是文字当初被写下的时间，不是今天上传的时间；未知时不会自动补成某个日期。</p>
            <div class="field">
              <label for="origin-precision">历史时间精度</label>
              <select id="origin-precision" v-model="form.precision">
                <option value="unknown">不详</option>
                <option value="year">只知道年份</option>
                <option value="month">知道年和月</option>
                <option value="day">知道完整日期</option>
              </select>
            </div>
            <div v-if="form.precision !== 'unknown'" class="form-grid form-grid--three">
              <div class="field">
                <label for="origin-year">年</label>
                <input id="origin-year" v-model="form.year" type="number" min="1" max="9999" placeholder="例如 1998" />
              </div>
              <div v-if="form.precision === 'month' || form.precision === 'day'" class="field">
                <label for="origin-month">月</label>
                <input id="origin-month" v-model="form.month" type="number" min="1" max="12" placeholder="1–12" />
              </div>
              <div v-if="form.precision === 'day'" class="field">
                <label for="origin-day">日</label>
                <input id="origin-day" v-model="form.day" type="number" min="1" max="31" placeholder="1–31" />
              </div>
            </div>
          </fieldset>

          <div class="field">
            <label for="origin-publish">计划公开时间（可选）</label>
            <input id="origin-publish" v-model="form.publishAtLocal" type="datetime-local" />
            <p class="field-hint">
              这里输入的是你电脑的本地时间，提交时会按你的时钟保存；页面上会标明显示时区。
              留空且可见范围为公开时，会以创建/保存的时刻作为计划时间。即使到了时间，也必须同时通过审核、授权有效，才会真正公开。
            </p>
          </div>
        </div>
      </details>

      <div v-if="editing" class="notice notice--warm">
        修改标题、正文、来源、主题标签或历史时间后，原声会重新回到“待审核”，原先的公开授权会自动撤回；需要再次提交审核并确认授权。
      </div>

      <div class="editor-preview-tools">
        <button
          class="button button--paper button--small"
          type="button"
          :aria-expanded="previewOpen"
          aria-controls="origin-preview"
          @click="previewOpen = !previewOpen"
        >
          {{ previewOpen ? "收起预览" : "预览这封信" }}
        </button>
        <span v-if="isDirty" class="editor-unsaved">有尚未保存的修改</span>
      </div>

      <section v-if="previewOpen" id="origin-preview" class="editor-preview" aria-label="原声预览">
        <p class="eyebrow">保存前的样子 · PREVIEW</p>
        <h2>{{ form.title.trim() || "还没有写下标题" }}</h2>
        <p class="editor-preview__meta">{{ previewTime }} · {{ previewVisibility }}</p>
        <div v-if="tags.length" class="tag-row editor-preview__tags">
          <span v-for="tag in tags" :key="tag" class="tag-chip">#{{ tag }}</span>
        </div>
        <p class="editor-preview__body" :class="{ 'editor-preview__body--empty': !form.body.trim() }">
          {{ form.body.trim() || "正文还会出现在这里。" }}
        </p>
        <p class="field-hint">这只是保存前的预览，不会发送给其他用户，也不会代替保存。</p>
      </section>

      <div class="form-actions">
        <button class="button button--primary" type="submit" :disabled="submitting">
          {{ submitting ? "正在保存……" : editing ? "保存修改" : "保存原声" }}
        </button>
        <RouterLink
          class="button button--paper"
          :to="editing ? { name: 'origin-detail', params: { id: originId } } : { name: 'origins' }"
        >
          取消
        </RouterLink>
        <p class="field-hint editor-leave-hint">草稿不会自动保存。带着未保存的修改离开时，会先请你确认。</p>
      </div>
    </form>
  </section>
</template>
