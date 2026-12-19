<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useAuthStore } from "@/stores/auth";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const logoutError = ref("");
const apiDocsUrl =
  import.meta.env.VITE_API_DOCS_URL ?? "http://127.0.0.1:8000/docs";
const loginTarget = computed(() =>
  route.name === "login" || route.name === "register"
    ? { name: "login" }
    : { name: "login", query: { redirect: route.fullPath } },
);

async function handleLogout(): Promise<void> {
  logoutError.value = "";
  try {
    await auth.logout();
    // 无论原来在公开页还是受保护页，退出后都离开当前页面，卸载残留的管理员视角数据。
    await router.replace({ name: "home" });
  } catch (caught) {
    logoutError.value =
      caught instanceof Error ? caught.message : "退出登录失败，请检查网络后重试。";
  }
}
</script>

<template>
  <div class="app-shell">
    <a class="skip-link" href="#main-content">跳到主要内容</a>

    <header class="site-header">
      <div class="site-header__inner site-header__inner--wide">
        <RouterLink class="brand" to="/" aria-label="回声机制首页">
          <span class="brand__seal" aria-hidden="true">回</span>
          <span class="brand__words">
            <span class="brand__name">回声机制</span>
            <span class="brand__english">ECHO MECHANISM</span>
          </span>
        </RouterLink>

        <nav class="site-nav site-nav--account" aria-label="主导航">
          <RouterLink to="/" exact-active-class="is-current">首页</RouterLink>
          <RouterLink to="/echo-pool" active-class="is-current">回声池</RouterLink>
          <RouterLink to="/origins" active-class="is-current">公开原声</RouterLink>
          <template v-if="auth.isAuthenticated">
            <RouterLink to="/me/origins" active-class="is-current">我的原声</RouterLink>
            <RouterLink to="/me/echoes" active-class="is-current">我的回声</RouterLink>
            <RouterLink to="/capsules" active-class="is-current">时间胶囊</RouterLink>
            <RouterLink to="/authorizations" active-class="is-current">授权管理</RouterLink>
            <RouterLink to="/invitations" active-class="is-current">我的邀请</RouterLink>
            <RouterLink v-if="auth.isAdmin" to="/admin" active-class="is-current">审核后台</RouterLink>
            <RouterLink to="/settings" class="nav-user" active-class="is-current">
              {{ auth.user?.display_name }}
            </RouterLink>
            <button class="nav-text-button" type="button" @click="handleLogout">退出</button>
          </template>
          <RouterLink v-else :to="loginTarget">
            登录 / 注册
          </RouterLink>
          <RouterLink to="/roadmap" active-class="is-current">项目蓝图</RouterLink>
          <a :href="apiDocsUrl" target="_blank" rel="noopener noreferrer">
            接口文档 <span aria-hidden="true">↗</span>
          </a>
        </nav>
      </div>
    </header>

    <p v-if="auth.restoreError" class="global-notice" role="alert">
      {{ auth.restoreError }}
    </p>
    <p v-if="logoutError" class="global-notice" role="alert">
      退出登录没有完成：{{ logoutError }} 当前仍保持登录状态，请稍后重试。
    </p>

    <main id="main-content">
      <RouterView />
    </main>

    <footer class="site-footer">
      <div class="site-footer__inner">
        <div>
          <p class="site-footer__name">回声机制 <span>Echo Mechanism</span></p>
          <p class="site-footer__line">每一段被留下的文字，都有可能在未来得到回应。</p>
        </div>
        <p class="site-footer__meta">v0.4.0 · 阶段 4 北秋档案导入</p>
      </div>
    </footer>
  </div>
</template>
