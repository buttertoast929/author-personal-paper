<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { apiRequest } from "@/api/client";
import type { OriginDetail, TimePrecision, Visibility } from "@/api/types";
import { fromLocalInput, toLocalInput } from "@/utils/format";

const route = useRoute();
const router = useRouter();
const originId = computed(() => (typeof route.params.id === "string" ? route.params.id : ""));
const editing = computed(() => Boolean(originId.value));
const loading = ref(editing.value);
const loadedExisting = ref(!editing.value);
const submitting = ref(false);
const error = ref("");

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
const identifiersText = ref("");
const tagsText = ref("");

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
    identifiersText.value = origin.management.members.map((member) => member.username).join("\n");
    tagsText.value = origin.tags.join("\n");
    loadedExisting.value = true;
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "原声读取失败。";
  } finally {
    loading.value = false;
  }
}

async function submit(): Promise<void> {
  error.value = "";
  if (form.publishAtLocal && !fromLocalInput(form.publishAtLocal)) {
    error.value = "计划公开时间格式不正确，请重新选择。";
    return;
  }
  if (form.visibility === "selected" && splitIdentifiers(identifiersText.value).length === 0) {
    error.value = "指定成员可见时，至少填写一位成员的邮箱或用户名。";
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
    ...(form.visibility === "selected"
      ? { member_identifiers: splitIdentifiers(identifiersText.value) }
      : {}),
    tag_names: splitIdentifiers(tagsText.value),
  };
  submitting.value = true;
  try {
    const saved = editing.value
      ? await apiRequest<OriginDetail>(`/origins/${originId.value}`, { method: "PATCH", body: payload })
      : await apiRequest<OriginDetail>("/origins", { method: "POST", body: payload });
    await router.push({ name: "origin-detail", params: { id: saved.id } });
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "保存失败，请稍后重试。";
  } finally {
    submitting.value = false;
  }
}

onMounted(loadExisting);
</script>

<template>
  <section class="content-page content-page--narrow">
    <p class="eyebrow">{{ editing ? "修改原声 · EDIT" : "留下我的原声 · NEW ORIGIN" }}</p>
    <h1>{{ editing ? "轻轻修改这封信" : "留下我的原声" }}</h1>
    <p class="page-lead">
      新原声默认仅自己可见、待审核、未授权。历史时间可以不知、只知年份或月份——不需要为了填表而猜测。
    </p>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在读取原声……</p>

    <div v-else-if="!loadedExisting" class="notice notice--warm">
      <p>没有载入可编辑的原声，已隐藏编辑表单，避免误覆盖原内容。</p>
      <RouterLink class="button button--paper button--small" :to="{ name: 'origin-detail', params: { id: originId } }">
        返回原声详情
      </RouterLink>
    </div>

    <form v-else class="form-card form-stack" @submit.prevent="submit">
      <div class="field">
        <label for="origin-title">标题</label>
        <input id="origin-title" v-model="form.title" maxlength="200" placeholder="给这段声音一个名字" required />
      </div>
      <div class="field">
        <label for="origin-body">正文</label>
        <textarea id="origin-body" v-model="form.body" rows="10" maxlength="20000" placeholder="写下真实属于你的文字（请勿在测试中填写真实隐私资料）。" required></textarea>
      </div>
      <div class="field">
        <label for="origin-tags">主题标签（可选）</label>
        <textarea id="origin-tags" v-model="tagsText" rows="2" placeholder="例如：旧信、记忆、家书（一行一个，或用逗号分隔，最多 8 个）"></textarea>
        <p class="field-hint">
          标签会和原声一起公开展示，用于回声池筛选与“主题偏好”推荐；最多 8 个，统一转成小写。修改标签也会重新审核。
        </p>
      </div>

      <div class="form-grid form-grid--two">
        <div class="field">
          <label for="origin-source">来源</label>
          <select id="origin-source" v-model="form.sourceType">
            <option value="user_text">此刻写下的文字</option>
            <option value="historical_message">历史留言 / 旧信</option>
          </select>
        </div>
        <div class="field">
          <label for="origin-visibility">期望的可见范围</label>
          <select id="origin-visibility" v-model="form.visibility">
            <option value="private">私有（仅自己和必要的管理员）</option>
            <option value="selected">指定成员（审核通过后）</option>
            <option value="public">公开（授权 + 审核 + 到时间后）</option>
          </select>
        </div>
      </div>

      <div v-if="form.visibility === 'selected'" class="field">
        <label for="origin-members">指定成员</label>
        <textarea id="origin-members" v-model="identifiersText" rows="3" placeholder="填写已注册成员的邮箱或用户名，每行一个，也可用逗号分隔"></textarea>
        <p class="field-hint">成员必须已经注册。原声仍需审核通过后，成员才能查看；改回私有会清空名单。</p>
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
          留空且可见范围为公开时，后端会把生效时间记为创建/保存时刻。此时输入的是你电脑的本地时间，提交时转换为 UTC；
          即使到了时间，也必须同时通过审核、授权有效，才会真正公开。
        </p>
      </div>

      <div v-if="editing" class="notice notice--warm">
        修改标题、正文、来源、主题标签或历史时间后，原声会重新回到“待审核”，原先的公开授权会自动撤回；需要再次提交审核并确认授权。
      </div>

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
      </div>
    </form>
  </section>
</template>
