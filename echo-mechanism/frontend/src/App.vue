<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useAuthStore } from "@/stores/auth";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const logoutError = ref("");
const headerRef = ref<HTMLElement | null>(null);
const mobileNavOpen = ref(false);
const discoverOpen = ref(false);
const accountOpen = ref(false);
const demoLabel = (import.meta.env.VITE_DEMO_LABEL ?? "").trim();

const loginTarget = computed(() =>
  route.name === "login" || route.name === "register"
    ? { name: "login" }
    : { name: "login", query: { redirect: route.fullPath } },
);
const avatarChar = computed(() => auth.user?.display_name?.trim().slice(0, 1) || "我");
const discoverActive = computed(() =>
  ["/echo-pool", "/origins", "/discovery-rules"].includes(route.path),
);
const accountActive = computed(
  () =>
    route.path.startsWith("/me/") ||
    ["/authorizations", "/invitations", "/settings"].includes(route.path),
);

function closeMenus(): void {
  discoverOpen.value = false;
  accountOpen.value = false;
}

function closeNavigation(): void {
  mobileNavOpen.value = false;
  closeMenus();
}

function toggleMobileNav(): void {
  mobileNavOpen.value = !mobileNavOpen.value;
  if (!mobileNavOpen.value) closeMenus();
}

function toggleDiscover(): void {
  discoverOpen.value = !discoverOpen.value;
  accountOpen.value = false;
}

function toggleAccount(): void {
  accountOpen.value = !accountOpen.value;
  discoverOpen.value = false;
}

function onDocumentPointerDown(event: PointerEvent): void {
  if (
    headerRef.value &&
    event.target instanceof Node &&
    !headerRef.value.contains(event.target)
  ) {
    closeNavigation();
  }
}

function onDocumentKeydown(event: KeyboardEvent): void {
  if (event.key === "Escape") closeNavigation();
}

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

watch(
  () => route.fullPath,
  () => closeNavigation(),
);
onMounted(() => {
  document.addEventListener("pointerdown", onDocumentPointerDown);
  document.addEventListener("keydown", onDocumentKeydown);
});
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", onDocumentPointerDown);
  document.removeEventListener("keydown", onDocumentKeydown);
});
</script>

<template>
  <div class="app-shell">
    <a class="skip-link" href="#main-content">跳到主要内容</a>
    <div v-if="demoLabel" class="demo-banner" role="status" aria-label="虚构演示环境提示">
      <strong>演示环境 · 全部虚构</strong>
      <span>{{ demoLabel }}</span>
      <span>请勿输入真实个人信息或真实档案。</span>
    </div>

    <header ref="headerRef" class="site-header">
      <div class="site-header__inner site-header__inner--wide">
        <RouterLink class="brand" to="/" aria-label="回声机制首页">
          <span class="brand__seal" aria-hidden="true">回</span>
          <span class="brand__words">
            <span class="brand__name">回声机制</span>
            <span class="brand__english">ECHO MECHANISM</span>
          </span>
        </RouterLink>

        <button
          id="nav-toggle"
          class="nav-toggle"
          type="button"
          :aria-expanded="mobileNavOpen"
          aria-controls="primary-navigation"
          :aria-label="mobileNavOpen ? '收起导航菜单' : '打开导航菜单'"
          @click="toggleMobileNav"
        >
          <span class="nav-toggle__icon" aria-hidden="true">{{ mobileNavOpen ? "×" : "☰" }}</span>
          <span>{{ mobileNavOpen ? "收起" : "菜单" }}</span>
        </button>

        <nav
          id="primary-navigation"
          class="site-nav site-nav--account"
          :class="{ 'site-nav--open': mobileNavOpen }"
          aria-label="主导航"
        >
          <div class="site-nav__primary">
            <RouterLink to="/" exact-active-class="is-current">首页</RouterLink>

            <div class="nav-disclosure">
              <button
                id="nav-discover-button"
                class="nav-disclosure__trigger"
                :class="{ 'is-current': discoverActive }"
                type="button"
                aria-haspopup="true"
                aria-controls="discover-menu"
                :aria-expanded="discoverOpen"
                @click="toggleDiscover"
              >
                发现
                <span class="nav-chevron" aria-hidden="true">⌄</span>
              </button>
              <div
                v-show="discoverOpen"
                id="discover-menu"
                class="nav-disclosure__panel nav-disclosure__panel--discover"
              >
                <RouterLink to="/echo-pool">回声池</RouterLink>
                <RouterLink to="/origins">公开原声</RouterLink>
                <RouterLink :to="{ name: 'echo-pool', query: { unanswered: '1' } }">
                  等待回声
                </RouterLink>
                <RouterLink :to="{ name: 'echo-pool', query: { today: '1' } }">
                  历史上的今天
                </RouterLink>
              </div>
            </div>

            <template v-if="auth.isAuthenticated">
              <RouterLink to="/capsules" active-class="is-current">时间胶囊</RouterLink>

              <div class="nav-disclosure">
                <button
                  id="nav-account-button"
                  class="nav-disclosure__trigger nav-account-trigger"
                  :class="{ 'is-current': accountActive }"
                  type="button"
                  aria-haspopup="true"
                  aria-controls="account-menu"
                  :aria-expanded="accountOpen"
                  :aria-label="`我的信笺，当前用户 ${auth.user?.display_name ?? ''}`"
                  @click="toggleAccount"
                >
                  <span class="nav-avatar" aria-hidden="true">{{ avatarChar }}</span>
                  <span>我的信笺</span>
                  <span class="nav-chevron" aria-hidden="true">⌄</span>
                </button>
                <div
                  v-show="accountOpen"
                  id="account-menu"
                  class="nav-disclosure__panel nav-disclosure__panel--account"
                >
                  <div class="nav-account-heading">
                    <span class="nav-avatar nav-avatar--large" aria-hidden="true">{{ avatarChar }}</span>
                    <div>
                      <span class="nav-account-heading__label">我的信笺</span>
                      <strong>{{ auth.user?.display_name }}</strong>
                    </div>
                  </div>
                  <RouterLink to="/me/origins">我的原声</RouterLink>
                  <RouterLink to="/me/echoes">我的回声</RouterLink>
                  <RouterLink to="/authorizations">我的授权</RouterLink>
                  <RouterLink to="/invitations">我的邀请</RouterLink>
                  <RouterLink to="/settings">个人资料</RouterLink>
                  <div class="nav-disclosure__separator" aria-hidden="true"></div>
                  <button class="nav-panel-logout" type="button" @click="handleLogout">
                    退出登录
                  </button>
                </div>
              </div>

              <RouterLink v-if="auth.isAdmin" to="/admin" active-class="is-current">
                管理后台
              </RouterLink>
            </template>

            <RouterLink to="/about" active-class="is-current">关于回声</RouterLink>
            <RouterLink v-if="!auth.isAuthenticated" :to="loginTarget" class="nav-login-button">
              登录 / 注册
            </RouterLink>
          </div>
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
        <p class="site-footer__meta">把话留下，让时间回应。</p>
      </div>
    </footer>
  </div>
</template>
