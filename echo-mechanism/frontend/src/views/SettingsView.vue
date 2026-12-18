<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";

import { apiRequest } from "@/api/client";
import type { TagListResponse, TopicPreferencesResponse } from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import { formatDateTime } from "@/utils/format";

const auth = useAuthStore();
const form = reactive({
  display_name: auth.user?.display_name ?? "",
  bio: auth.user?.bio ?? "",
  timezone: auth.user?.timezone ?? "Asia/Shanghai",
});
const saving = ref(false);
const message = ref("");
const error = ref("");
const availableTopics = ref<{ name: string; count: number }[]>([]);
const preferredTags = ref<string[]>([]);
const topicsLoading = ref(true);
const topicsSaving = ref(false);
const topicsMessage = ref("");
const topicsError = ref("");
const displayedTopics = computed(() => {
  const counts = new Map(availableTopics.value.map((tag) => [tag.name, tag.count]));
  for (const name of preferredTags.value) {
    if (!counts.has(name)) counts.set(name, 0);
  }
  return Array.from(counts, ([name, count]) => ({ name, count }));
});

async function loadTopics(): Promise<void> {
  topicsError.value = "";
  try {
    const [tagData, preferenceData] = await Promise.all([
      apiRequest<TagListResponse>("/pool/tags"),
      apiRequest<TopicPreferencesResponse>("/pool/preferences"),
    ]);
    availableTopics.value = tagData.items;
    preferredTags.value = preferenceData.tags;
  } catch (caught) {
    topicsError.value = caught instanceof Error ? caught.message : "主题偏好加载失败。";
  } finally {
    topicsLoading.value = false;
  }
}

async function saveTopics(): Promise<void> {
  topicsSaving.value = true;
  topicsMessage.value = "";
  topicsError.value = "";
  try {
    const saved = await apiRequest<TopicPreferencesResponse>("/pool/preferences", {
      method: "PUT",
      body: { tags: preferredTags.value },
    });
    preferredTags.value = saved.tags;
    topicsMessage.value = "主题偏好已保存。它只影响已通过权限过滤的公开原声排序，不会改变任何访问权限。";
  } catch (caught) {
    topicsError.value = caught instanceof Error ? caught.message : "主题偏好保存失败。";
  } finally {
    topicsSaving.value = false;
  }
}

async function save(): Promise<void> {
  saving.value = true;
  message.value = "";
  error.value = "";
  try {
    await auth.updateProfile({
      display_name: form.display_name.trim(),
      bio: form.bio.trim() ? form.bio.trim() : null,
      timezone: form.timezone.trim(),
    });
    message.value = "个人资料已保存。新的显示名称与时区会在页面中生效。";
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "资料保存失败。";
  } finally {
    saving.value = false;
  }
}

onMounted(loadTopics);
</script>

<template>
  <section class="content-page content-page--narrow">
    <p class="eyebrow">个人设置 · SETTINGS</p>
    <h1>个人设置</h1>
    <p class="page-lead">管理别人看到的显示名称、简介和界面展示时间使用的时区。邮箱、用户名和角色不能在这里修改。</p>

    <div v-if="auth.user" class="form-card">
      <dl class="status-list status-list--inline">
        <div><dt>邮箱</dt><dd>{{ auth.user.email }}</dd></div>
        <div><dt>用户名</dt><dd>@{{ auth.user.username }}</dd></div>
        <div><dt>角色</dt><dd>{{ auth.user.role === "admin" ? "管理员" : "普通用户" }}</dd></div>
        <div><dt>加入时间</dt><dd>{{ formatDateTime(auth.user.created_at, form.timezone) }}</dd></div>
      </dl>

      <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
      <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>

      <form class="form-stack" @submit.prevent="save">
        <div class="field">
          <label for="settings-name">显示名称</label>
          <input id="settings-name" v-model="form.display_name" maxlength="80" required />
          <p class="field-hint">在非匿名原声、回声与授权页上，其他用户会看到这个名称和你的用户名。</p>
        </div>
        <div class="field">
          <label for="settings-bio">简介（可选）</label>
          <textarea id="settings-bio" v-model="form.bio" rows="4" maxlength="1000" placeholder="写一点关于自己的虚构介绍"></textarea>
        </div>
        <div class="field">
          <label for="settings-timezone">展示时区</label>
          <input id="settings-timezone" v-model.trim="form.timezone" list="timezone-options" placeholder="Asia/Shanghai" required />
          <datalist id="timezone-options">
            <option value="Asia/Shanghai"></option>
            <option value="Asia/Tokyo"></option>
            <option value="Asia/Singapore"></option>
            <option value="UTC"></option>
            <option value="Europe/London"></option>
            <option value="America/New_York"></option>
            <option value="America/Los_Angeles"></option>
          </datalist>
          <p class="field-hint">数据库统一保存 UTC，页面按这里填写的 IANA 时区名称显示。默认是 Asia/Shanghai。</p>
        </div>
        <div class="form-actions">
          <button class="button button--primary" type="submit" :disabled="saving">{{ saving ? "正在保存……" : "保存个人设置" }}</button>
        </div>
      </form>
    </div>

    <div class="form-card form-card--top-gap">
      <p class="eyebrow">回声池主题偏好 · DISCOVERY PREFERENCE</p>
      <h2>我感兴趣的主题</h2>
      <p class="field-hint">
        选择已公开原声使用的主题标签（最多 10 个）。推荐会给命中的已授权公开原声加“主题偏好”分；
        它只参与排序，不是内容授权，也不会让私密或未公开内容进入回声池。
      </p>
      <p v-if="topicsMessage" class="form-message form-message--success" role="status">{{ topicsMessage }}</p>
      <p v-if="topicsError" class="form-message form-message--error" role="alert">{{ topicsError }}</p>
      <p v-if="topicsLoading" class="loading-line" role="status">正在读取可选择的主题标签……</p>
      <form v-else-if="displayedTopics.length" class="form-stack" @submit.prevent="saveTopics">
        <div class="preference-grid">
          <label v-for="tag in displayedTopics" :key="tag.name" class="checkbox-field preference-option">
            <input v-model="preferredTags" type="checkbox" :value="tag.name" />
            <span>#{{ tag.name }} <small>({{ tag.count }} 段公开原声)</small></span>
          </label>
        </div>
        <p class="field-hint">
          列表来自公开原声当前使用的标签；已保存的偏好即使暂时没有公开原声也会保留，方便以后再次命中。
        </p>
        <div class="form-actions">
          <button class="button button--primary" type="submit" :disabled="topicsSaving">
            {{ topicsSaving ? "正在保存……" : "保存主题偏好" }}
          </button>
        </div>
      </form>
      <p v-else class="field-hint">目前还没有公开原声使用任何主题标签，暂时无法选择偏好；可以先去留下并公开一段原声。</p>
    </div>
  </section>
</template>
