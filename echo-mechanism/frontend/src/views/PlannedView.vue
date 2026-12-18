<script setup lang="ts">
import { computed } from "vue";
import { useRoute } from "vue-router";

const route = useRoute();
const title = computed(() => route.meta.title ?? "尚未开放");
const phase = computed(() => route.meta.phase ?? "后续阶段");
const lead = computed(() => route.meta.lead ?? "这一部分仍在认真准备中。");
const planned = computed(() => route.meta.planned ?? []);
</script>

<template>
  <section class="subpage">
    <div class="subpage__inner">
      <p class="eyebrow">尚未开放 · COMING IN A LATER PHASE</p>
      <span class="phase-tag">{{ phase }}</span>
      <h1>{{ title }}</h1>
      <p class="subpage__lead">{{ lead }}</p>

      <div class="notice-card">
        <span class="notice-card__mark" aria-hidden="true">i</span>
        <div>
          <strong>这一页现在还是一张计划笺。</strong>
          <p>
            阶段 1 只交付最小可运行系统：后端健康检查、数据库结构、中文首页与安装脚本。
            目前没有可用的业务接口，因此这里不会放置虚假的帖子、回声或按钮。
          </p>
        </div>
      </div>

      <div v-if="planned.length" class="planned-list">
        <p class="planned-list__title">等到它真正落地时，你可以：</p>
        <ul>
          <li v-for="item in planned" :key="item">{{ item }}</li>
        </ul>
      </div>

      <RouterLink class="button button--paper" to="/">
        <span aria-hidden="true">←</span>
        回到首页
      </RouterLink>
    </div>
  </section>
</template>
