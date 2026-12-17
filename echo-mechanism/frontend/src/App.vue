<script setup lang="ts">
const apiDocsUrl =
  import.meta.env.VITE_API_DOCS_URL ?? "http://127.0.0.1:8000/docs";
</script>

<template>
  <div class="app-shell">
    <a class="skip-link" href="#main-content">跳到主要内容</a>

    <header class="site-header">
      <div class="site-header__inner">
        <RouterLink class="brand" to="/" aria-label="回声机制首页">
          <span class="brand__seal" aria-hidden="true">回</span>
          <span class="brand__words">
            <span class="brand__name">回声机制</span>
            <span class="brand__english">ECHO MECHANISM</span>
          </span>
        </RouterLink>

        <nav class="site-nav" aria-label="主导航">
          <RouterLink to="/" exact-active-class="is-current">首页</RouterLink>
          <RouterLink to="/roadmap" active-class="is-current">项目蓝图</RouterLink>
          <a :href="apiDocsUrl" target="_blank" rel="noopener noreferrer">
            接口文档
            <span aria-hidden="true">↗</span>
          </a>
        </nav>
      </div>
    </header>

    <main id="main-content">
      <RouterView />
    </main>

    <footer class="site-footer">
      <div class="site-footer__inner">
        <div>
          <p class="site-footer__name">回声机制 <span>Echo Mechanism</span></p>
          <p class="site-footer__line">每一段被留下的文字，都有可能在未来得到回应。</p>
        </div>
        <p class="site-footer__meta">v0.1.0 · 阶段 1 最小可运行系统</p>
      </div>
    </footer>
  </div>
</template>
