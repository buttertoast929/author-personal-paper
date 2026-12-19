<script setup lang="ts">
import { computed, onMounted, ref } from "vue";

import { fetchAllPages } from "@/api/pagination";
import type { Echo } from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import {
  formatDateTime,
  moderationLabel,
  visibilityLabel,
} from "@/utils/format";

type CapsuleFilter = "all" | "waiting" | "opened";

const auth = useAuthStore();
const items = ref<Echo[]>([]);
const loading = ref(true);
const error = ref("");
const now = ref(Date.now());
const filter = ref<CapsuleFilter>("all");

const timeZone = computed(() => auth.user?.timezone || "Asia/Shanghai");
const timeZoneLabel = computed(() =>
  timeZone.value === "Asia/Shanghai" ? "北京时间" : timeZone.value,
);

const capsules = computed(() =>
  items.value.filter(
    (echo) => new Date(echo.publish_at).getTime() > new Date(echo.created_at).getTime(),
  ),
);

function formatCapsuleTime(value: string | null): string {
  return `${formatDateTime(value, timeZone.value)}（${timeZoneLabel.value}）`;
}

function isOpeningTimeReached(echo: Echo): boolean {
  return new Date(echo.publish_at).getTime() <= now.value;
}

const filterCounts = computed(() => ({
  all: capsules.value.length,
  waiting: capsules.value.filter((echo) => !isOpeningTimeReached(echo)).length,
  opened: capsules.value.filter((echo) => isOpeningTimeReached(echo)).length,
}));

const filteredCapsules = computed(() => {
  if (filter.value === "all") return capsules.value;
  if (filter.value === "waiting") {
    return capsules.value.filter((echo) => !isOpeningTimeReached(echo));
  }
  return capsules.value.filter((echo) => isOpeningTimeReached(echo));
});

function remainingText(echo: Echo): string {
  const remaining = new Date(echo.publish_at).getTime() - now.value;
  if (remaining <= 0) return "约定的时间已到";
  if (remaining < 86400000) return "距离开启不到 1 天";
  return `距离开启还有 ${Math.ceil(remaining / 86400000)} 天`;
}

function capsuleHint(echo: Echo): string {
  const firstLine = echo.body
    .split(/\r?\n/)
    .map((line) => line.trim())
    .find(Boolean);
  if (!firstLine) return "一段留给未来的话";
  const characters = Array.from(firstLine);
  return characters.length > 32 ? `${characters.slice(0, 32).join("").trimEnd()}…` : firstLine;
}

function stateOf(echo: Echo): { label: string; tone: string; detail: string } {
  const due = isOpeningTimeReached(echo);
  const management = echo.management;
  if (!management) {
    return { label: "状态未知", tone: "neutral", detail: "暂时无法确认这段回声的状态，请稍后重新打开页面。" };
  }
  if (management.lifecycle_status !== "active") {
    return { label: "已停止", tone: "danger", detail: "这段回声已停止，不再进入公开判断；历史记录仍然保留。" };
  }
  if (!due) {
    return {
      label: "尚未开启",
      tone: "warm",
      detail: `约定的开启时间是 ${formatCapsuleTime(echo.publish_at)}。在这之前，其他普通用户不会读到它；你现在看到的是自己的作者预览。`,
    };
  }
  if (echo.published_at) {
    return {
      label: "已经公开",
      tone: "ok",
      detail: `已于 ${formatCapsuleTime(echo.published_at)} 真正公开。`,
    };
  }
  if (management.moderation_status !== "approved") {
    return {
      label: "已到时间 · 等待审核",
      tone: "warm",
      detail: "约定的时间已经到了，但内容还需要审核通过；审核通过前不会公开给其他用户。",
    };
  }
  return {
    label: "已到时间 · 等待公开条件",
    tone: "warm",
    detail: "约定的时间已经到达，审核也已通过；所属原声的授权、公开时间或可见范围还没有全部满足，所以现在还没有公开。",
  };
}

function resetFilter(): void {
  filter.value = "all";
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  now.value = Date.now();
  try {
    items.value = await fetchAllPages<Echo>("/echoes/mine", 50);
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "时间胶囊加载失败。";
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <section class="content-page content-page--narrow capsules-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">写给未来 · TIME CAPSULES</p>
        <h1>我的时间胶囊</h1>
        <p class="page-lead">
          把一段话留给未来。在约定的时间到来之前，它不会向其他普通用户公开；你现在读到的是自己的预览。
          约定的时间到了以后，也还需要审核通过，并满足所属原声的授权与可见范围，才会真正公开。
        </p>
        <p class="capsule-timezone">以下时间按你的显示时区「{{ timeZoneLabel }}」呈现。</p>
      </div>
      <RouterLink class="button button--paper" :to="{ name: 'origins' }">看看公开原声</RouterLink>
    </header>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在数着日子……</p>

    <template v-else>
      <div v-if="capsules.length > 0" class="capsule-filter-bar">
        <div class="capsule-filters" role="group" aria-label="按约定开启时间筛选">
          <button
            class="capsule-filter"
            :class="{ 'capsule-filter--active': filter === 'all' }"
            type="button"
            :aria-pressed="filter === 'all'"
            @click="filter = 'all'"
          >
            全部 <span>{{ filterCounts.all }}</span>
          </button>
          <button
            class="capsule-filter"
            :class="{ 'capsule-filter--active': filter === 'waiting' }"
            type="button"
            :aria-pressed="filter === 'waiting'"
            @click="filter = 'waiting'"
          >
            尚未开启 <span>{{ filterCounts.waiting }}</span>
          </button>
          <button
            class="capsule-filter"
            :class="{ 'capsule-filter--active': filter === 'opened' }"
            type="button"
            :aria-pressed="filter === 'opened'"
            @click="filter = 'opened'"
          >
            已经开启 <span>{{ filterCounts.opened }}</span>
          </button>
        </div>
        <p class="capsule-filter-note">
          “已经开启”只表示约定的时间已到，不代表内容已经公开；是否真正公开以每张胶囊的状态为准。
        </p>
      </div>

      <div v-if="capsules.length === 0" class="empty-state">
        <span aria-hidden="true">⧗</span>
        <h2>还没有时间胶囊</h2>
        <p>在读一段公开原声时写下回声，把“计划公开时间”选为将来的某一天，它就会在这里慢慢等。</p>
        <RouterLink class="button button--primary" :to="{ name: 'origins' }">看看公开原声</RouterLink>
      </div>

      <div v-else-if="filteredCapsules.length === 0" class="empty-state">
        <span aria-hidden="true">◌</span>
        <h2>{{ filter === "waiting" ? "还没有尚未开启的时间胶囊" : "还没有已经开启的时间胶囊" }}</h2>
        <p>可以切换到“全部”，看看你留下的所有时间胶囊。</p>
        <button class="button button--primary button--small" type="button" @click="resetFilter">
          查看全部
        </button>
      </div>

      <div v-else class="stack-list">
        <article v-for="echo in filteredCapsules" :key="echo.id" class="capsule-card">
          <div class="capsule-card__top">
            <span class="capsule-card__icon" aria-hidden="true">⌛</span>
            <div>
              <p class="eyebrow">写给未来 · 时间胶囊</p>
              <h2 class="capsule-card__title">{{ capsuleHint(echo) }}</h2>
            </div>
            <span class="status-tag" :class="`status-tag--${stateOf(echo).tone}`">
              {{ stateOf(echo).label }}
            </span>
          </div>

          <dl class="capsule-facts">
            <div>
              <dt>预计开启日期</dt>
              <dd>{{ formatCapsuleTime(echo.publish_at) }} · {{ remainingText(echo) }}</dd>
            </div>
            <div>
              <dt>可见范围</dt>
              <dd>{{ visibilityLabel(echo.management?.visibility ?? "") }}</dd>
            </div>
            <div>
              <dt>审核状态</dt>
              <dd>{{ moderationLabel(echo.management?.moderation_status ?? "") }}</dd>
            </div>
            <div v-if="echo.published_at">
              <dt>实际公开时间</dt>
              <dd>{{ formatCapsuleTime(echo.published_at) }}</dd>
            </div>
          </dl>

          <p class="capsule-card__body">{{ echo.body }}</p>
          <p class="panel-note capsule-card__detail">{{ stateOf(echo).detail }}</p>

          <div class="list-card__footer">
            <div class="status-row">
              <span v-if="!echo.published_at" class="status-tag status-tag--neutral">
                {{ isOpeningTimeReached(echo) ? "尚未公开" : "作者预览" }}
              </span>
              <span v-if="echo.is_anonymous" class="status-tag status-tag--warm">匿名</span>
            </div>
            <RouterLink class="inline-link inline-link--small" :to="{ name: 'origin-detail', params: { id: echo.origin_id } }">
              查看所属原声 <span aria-hidden="true">→</span>
            </RouterLink>
          </div>
        </article>
      </div>
    </template>
  </section>
</template>
