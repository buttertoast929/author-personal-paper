<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useAuthStore } from "@/stores/auth";

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const isRegister = computed(() => route.name === "register");
const error = ref("");
const submitting = ref(false);
const loginForm = reactive({ email: "", password: "" });
const registerForm = reactive({
  email: "",
  username: "",
  display_name: "",
  password: "",
});

const redirectPath = computed(() => {
  const value = route.query.redirect;
  return typeof value === "string" && value.startsWith("/") && !value.startsWith("//")
    ? value
    : "/me/origins";
});

watch(
  () => route.name,
  () => {
    error.value = "";
  },
);

async function submitLogin(): Promise<void> {
  error.value = "";
  submitting.value = true;
  try {
    await auth.login(loginForm.email, loginForm.password);
    await router.push(redirectPath.value);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "登录没有成功，请稍后重试。";
  } finally {
    submitting.value = false;
  }
}

async function submitRegister(): Promise<void> {
  error.value = "";
  submitting.value = true;
  try {
    await auth.register({
      email: registerForm.email,
      username: registerForm.username,
      display_name: registerForm.display_name,
      password: registerForm.password,
    });
    await router.push(redirectPath.value);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "注册没有成功，请稍后重试。";
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <section class="auth-page">
    <div class="auth-card">
      <p class="eyebrow">开始写信 · JOIN THE ECHO</p>
      <h1>{{ isRegister ? "创建你的回声账号" : "回到你的信笺" }}</h1>
      <p class="auth-card__lead">
        {{
          isRegister
            ? "账号只属于你自己。第一位注册的用户会成为本地管理员，负责之后的审核。"
            : "登录后可以保存原声、确认授权、留下回声和托付时间胶囊。"
        }}
      </p>

      <div class="auth-tabs" role="tablist" aria-label="登录或注册">
        <RouterLink :to="{ name: 'login', query: route.query }" :class="{ 'is-active': !isRegister }">
          登录
        </RouterLink>
        <RouterLink :to="{ name: 'register', query: route.query }" :class="{ 'is-active': isRegister }">
          注册
        </RouterLink>
      </div>

      <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>

      <form v-if="isRegister" class="form-stack" novalidate @submit.prevent="submitRegister">
        <div class="field">
          <label for="register-email">邮箱</label>
          <input id="register-email" v-model.trim="registerForm.email" type="email" autocomplete="email" placeholder="you@example.test" required />
        </div>
        <div class="field">
          <label for="register-username">用户名</label>
          <input id="register-username" v-model.trim="registerForm.username" type="text" autocomplete="username" placeholder="2–40 位字母、数字或下划线" required />
        </div>
        <div class="field">
          <label for="register-name">显示名称</label>
          <input id="register-name" v-model.trim="registerForm.display_name" type="text" autocomplete="name" placeholder="别人看到的名字" required />
        </div>
        <div class="field">
          <label for="register-password">密码</label>
          <input id="register-password" v-model="registerForm.password" type="password" autocomplete="new-password" placeholder="至少 10 位，同时包含字母和数字" required />
        </div>
        <button class="button button--primary" type="submit" :disabled="submitting">
          {{ submitting ? "正在注册……" : "注册并登录" }}
        </button>
        <p class="field-hint">只保存 Argon2id 哈希，不会保存或显示明文密码。请勿在测试以外的真实资料中使用简单密码。</p>
      </form>

      <form v-else class="form-stack" novalidate @submit.prevent="submitLogin">
        <div class="field">
          <label for="login-email">邮箱</label>
          <input id="login-email" v-model.trim="loginForm.email" type="email" autocomplete="email" placeholder="you@example.test" required />
        </div>
        <div class="field">
          <label for="login-password">密码</label>
          <input id="login-password" v-model="loginForm.password" type="password" autocomplete="current-password" required />
        </div>
        <button class="button button--primary" type="submit" :disabled="submitting">
          {{ submitting ? "正在登录……" : "登录" }}
        </button>
        <p class="field-hint">连续登录失败次数过多时会暂时限流，这是正常的保护。</p>
      </form>
    </div>
  </section>
</template>
