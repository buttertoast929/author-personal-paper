<script setup lang="ts">
import { reactive, ref } from "vue";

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
  </section>
</template>
