<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { apiRequest } from "@/api/client";
import type {
  DiscoveryPoolResponse,
  DiscoveryRules,
  PoolOrigin,
  TagCount,
  TagListResponse,
} from "@/api/types";
import { useAuthStore } from "@/stores/auth";
import {
  authorLabel,
  formatDateTime,
  formatHistoricalTime,
} from "@/utils/format";
import {
  RECENT_LOCAL_WINDOW_HOURS,
  clearRecentOriginViews,
  getRecentOriginIds,
} from "@/utils/recentViews";

type PoolMode = "recommended" | "random" | "latest" | "oldest";
type DiscoveryPreset = "meet" | "browse" | "waiting" | "today";

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const limit = 9;
const page = ref(0);
const seed = ref<string | null>(null);
const data = ref<DiscoveryPoolResponse | null>(null);
const rules = ref<DiscoveryRules | null>(null);
const availableTags = ref<TagCount[]>([]);
const loading = ref(true);
const error = ref("");
const metaError = ref("");
const message = ref("");
const clearingHistory = ref(false);
function queryFlag(value: unknown): boolean {
  return value === "1" || value === "true";
}

const filters = reactive({
  mode: "recommended" as PoolMode,
  unanswered: queryFlag(route.query.unanswered),
  tag: "",
  year: "",
  range: "all",
  today: queryFlag(route.query.today),
});

const modeOptions: { value: PoolMode; label: string }[] = [
  { value: "recommended", label: "综合挑选（按时间与主题安排）" },
  { value: "random", label: "随机偶遇（不按热度）" },
  { value: "latest", label: "最新公开" },
  { value: "oldest", label: "最早公开" },
];
const rangeOptions = [
  { value: "all", label: "不限公开时间" },
  { value: "7d", label: "最近 7 天公开" },
  { value: "30d", label: "最近 30 天公开" },
  { value: "365d", label: "最近一年公开" },
];
const rangeDays: Record<string, number> = {
  "7d": 7,
  "30d": 30,
  "365d": 365,
};

const pageCount = computed(() =>
  data.value ? Math.max(1, Math.ceil(data.value.total / limit)) : 1,
);
const hasFilters = computed(
  () =>
    filters.unanswered ||
    Boolean(filters.tag) ||
    Boolean(filters.year.trim()) ||
    filters.range !== "all" ||
    filters.today,
);
const hasAdvancedFilters = computed(
  () =>
    Boolean(filters.tag) ||
    Boolean(filters.year.trim()) ||
    filters.range !== "all" ||
    filters.mode === "random" ||
    filters.mode === "oldest",
);
const activePreset = computed<DiscoveryPreset | "">(() => {
  if (filters.today) return "today";
  if (filters.unanswered) return "waiting";
  if (filters.mode === "latest") return "browse";
  if (filters.mode === "recommended") return "meet";
  return "";
});
const emptyHeading = computed(() =>
  filters.today ? "历史上的今天还没有可读的原声" : "暂时没有符合条件的原声",
);

function buildQuery(): { path: string; query: string } {
  const params = new URLSearchParams();
  params.set("limit", String(limit));
  params.set("offset", String(page.value * limit));
  if (seed.value) params.set("seed", seed.value);
  if (filters.unanswered) params.set("unanswered", "true");
  if (filters.tag) params.set("tag", filters.tag);
  if (filters.year.trim()) params.set("year", filters.year.trim());
  if (filters.range !== "all") {
    const since = new Date(Date.now() - rangeDays[filters.range] * 86400000).toISOString();
    params.set("published_after", since);
  }
  for (const id of getRecentOriginIds(RECENT_LOCAL_WINDOW_HOURS).slice(0, 60)) {
    params.append("exclude_ids", id);
  }
  if (filters.today) {
    return { path: "/pool/on-this-day", query: params.toString() };
  }
  params.set("mode", filters.mode);
  return { path: "/pool", query: params.toString() };
}

async function load(): Promise<void> {
  loading.value = true;
  error.value = "";
  try {
    const { path, query } = buildQuery();
    const result = await apiRequest<DiscoveryPoolResponse>(`${path}?${query}`);
    data.value = result;
    seed.value = result.seed;
  } catch (caught) {
    data.value = null;
    error.value = caught instanceof Error ? caught.message : "回声池加载失败，请稍后重试。";
  } finally {
    loading.value = false;
  }
}

async function loadMeta(): Promise<void> {
  metaError.value = "";
  try {
    const [ruleData, tagData] = await Promise.all([
      apiRequest<DiscoveryRules>("/pool/rules"),
      apiRequest<TagListResponse>("/pool/tags"),
    ]);
    rules.value = ruleData;
    availableTags.value = tagData.items;
  } catch (caught) {
    metaError.value = caught instanceof Error ? caught.message : "推荐说明加载失败。";
  }
}

async function applyFilters(): Promise<void> {
  message.value = "";
  page.value = 0;
  seed.value = null;
  await syncPresetQuery();
  await load();
}

async function choosePreset(preset: DiscoveryPreset): Promise<void> {
  message.value = "";
  filters.today = preset === "today";
  filters.unanswered = preset === "waiting";
  if (preset === "browse") filters.mode = "latest";
  if (preset === "meet" || preset === "waiting") filters.mode = "recommended";
  page.value = 0;
  seed.value = null;
  await syncPresetQuery();
  await load();
}

async function syncPresetQuery(): Promise<void> {
  if (route.name !== "echo-pool") return;
  const nextQuery = { ...route.query };
  delete nextQuery.unanswered;
  delete nextQuery.today;
  if (filters.today) nextQuery.today = "1";
  else if (filters.unanswered) nextQuery.unanswered = "1";
  const current = route.query.unanswered === (nextQuery.unanswered ?? undefined) &&
    route.query.today === (nextQuery.today ?? undefined);
  if (!current) await router.replace({ name: "echo-pool", query: nextQuery });
}

async function resetFilters(): Promise<void> {
  message.value = "";
  filters.mode = "recommended";
  filters.unanswered = false;
  filters.tag = "";
  filters.year = "";
  filters.range = "all";
  filters.today = false;
  page.value = 0;
  seed.value = null;
  await syncPresetQuery();
  await load();
}

async function shuffleRandom(): Promise<void> {
  message.value = "";
  filters.today = false;
  filters.mode = "random";
  page.value = 0;
  seed.value = null;
  await load();
}

async function goPage(delta: number): Promise<void> {
  page.value = Math.min(Math.max(0, page.value + delta), pageCount.value - 1);
  await load();
}

async function clearHistory(): Promise<void> {
  clearingHistory.value = true;
  error.value = "";
  message.value = "";
  try {
    clearRecentOriginViews();
    if (auth.isAuthenticated) {
      await apiRequest<void>("/pool/views", { method: "DELETE" });
    }
    message.value = "已清除近期浏览记录，刚刚避开的原声现在可以重新与你相遇。";
    page.value = 0;
    seed.value = null;
    await load();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "清除近期浏览记录失败。";
  } finally {
    clearingHistory.value = false;
  }
}

function naturalReason(reason: string): string {
  if (reason === "尚未收到公开回声") return "正在等待第一封回信";
  if (reason === "今天是历史日期的纪念日") return "过去的今天";
  if (reason === "随机探索") return "一次偶然的相遇";
  const historical = reason.match(/^历史时间距今约 (\d+) 年$/);
  if (historical) return `来自约 ${historical[1]} 年前的一段文字`;
  const topics = reason.match(/^命中 (\d+) 个主题偏好标签$/);
  if (topics) return `与你偏爱的 ${topics[1]} 个主题相遇`;
  const longQuiet = reason.match(/^已公开约 (\d+) 天，仍待被发现$/);
  if (longQuiet) {
    const days = Number(longQuiet[1]);
    if (days >= (rules.value?.long_undiscovered_days ?? 90)) return "一段沉静了许久的文字";
    if (days <= 0) return "一段公开还不到一天的文字";
    return `一段已经公开了约 ${days} 天的文字，还在等候被读到`;
  }
  // 后端以后新增理由时，不把内部计分文案原样展示给普通用户。
  return "在这一刻与你相遇";
}

function naturalReasons(origin: PoolOrigin): string[] {
  return [...new Set((origin.recommendation?.reasons ?? []).map(naturalReason))];
}

function isWaitingForFirstPublicEcho(origin: PoolOrigin): boolean {
  return origin.recommendation?.reasons.includes("尚未收到公开回声") ?? false;
}

function echoVisibilityText(origin: PoolOrigin): string {
  return origin.echo_count === 0
    ? "你当前还读不到回声"
    : `你当前可读到 ${origin.echo_count} 条回声`;
}

onMounted(async () => {
  await Promise.all([load(), loadMeta()]);
});

watch(
  () => [route.query.unanswered, route.query.today],
  async () => {
    const nextUnanswered = queryFlag(route.query.unanswered);
    const nextToday = queryFlag(route.query.today);
    if (filters.unanswered === nextUnanswered && filters.today === nextToday) return;
    filters.unanswered = nextUnanswered;
    filters.today = nextToday;
    if (filters.today || filters.unanswered) filters.mode = "recommended";
    page.value = 0;
    seed.value = null;
    message.value = "";
    await load();
  },
);
</script>

<template>
  <section class="content-page pool-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">回声池 · DISCOVERY</p>
        <h1>不按热度，让时间与回声相遇。</h1>
        <p class="page-lead">
          这里只陈列已经获准公开、到了时间的原声。没有点赞排行，也不催你追赶什么；
          每一次相遇，都按文字自己的时辰慢慢发生。
        </p>
      </div>
      <div class="pool-heading-actions">
        <RouterLink v-if="auth.isAuthenticated" class="button button--primary" :to="{ name: 'new-origin' }">
          留下我的原声
        </RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="metaError" class="form-message form-message--error" role="alert">{{ metaError }}</p>

    <div class="pool-discover-tools">
      <nav class="pool-presets" aria-label="发现方式">
        <button
          class="pool-preset"
          :class="{ 'pool-preset--active': activePreset === 'meet' }"
          type="button"
          data-preset="meet"
          :aria-pressed="activePreset === 'meet'"
          @click="choosePreset('meet')"
        >
          <span class="pool-preset__name">偶遇一段原声</span>
          <span class="pool-preset__hint">让一段文字先来到你面前</span>
        </button>
        <button
          class="pool-preset"
          :class="{ 'pool-preset--active': activePreset === 'browse' }"
          type="button"
          data-preset="browse"
          :aria-pressed="activePreset === 'browse'"
          @click="choosePreset('browse')"
        >
          <span class="pool-preset__name">翻阅原声集</span>
          <span class="pool-preset__hint">按公开时间，从近到远</span>
        </button>
        <button
          class="pool-preset"
          :class="{ 'pool-preset--active': activePreset === 'waiting' }"
          type="button"
          data-preset="waiting"
          :aria-pressed="activePreset === 'waiting'"
          @click="choosePreset('waiting')"
        >
          <span class="pool-preset__name">等待回声</span>
          <span class="pool-preset__hint">还在等第一封回信的文字</span>
        </button>
        <button
          class="pool-preset"
          :class="{ 'pool-preset--active': activePreset === 'today' }"
          type="button"
          data-preset="today"
          :aria-pressed="activePreset === 'today'"
          @click="choosePreset('today')"
        >
          <span class="pool-preset__name">历史上的今天</span>
          <span class="pool-preset__hint">看看过去的这一天</span>
        </button>
      </nav>
      <button class="button button--paper button--small pool-lucky" type="button" @click="shuffleRandom">
        随机换一批
      </button>
    </div>

    <details class="pool-advanced">
      <summary>
        <span class="pool-advanced__title">高级筛选</span>
        <span v-if="hasAdvancedFilters" class="pool-advanced__status">已启用</span>
        <span class="pool-advanced__hint">按主题、年份与公开时间慢慢找</span>
      </summary>
      <form class="form-card pool-filter-card" aria-label="回声池高级筛选" @submit.prevent="applyFilters">
        <div class="pool-filter-grid">
          <div class="field">
            <label for="pool-mode">发现方式</label>
            <select id="pool-mode" v-model="filters.mode" :disabled="filters.today">
              <option v-for="option in modeOptions" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </div>
          <div class="field">
            <label for="pool-tag">主题标签</label>
            <select id="pool-tag" v-model="filters.tag">
              <option value="">全部标签</option>
              <option v-for="tag in availableTags" :key="tag.name" :value="tag.name">
                #{{ tag.name }}（{{ tag.count }} 段公开原声）
              </option>
            </select>
          </div>
          <div class="field">
            <label for="pool-year">历史内容年份</label>
            <input id="pool-year" v-model="filters.year" inputmode="numeric" maxlength="4" placeholder="例如 1998" />
          </div>
          <div class="field">
            <label for="pool-range">实际公开时间</label>
            <select id="pool-range" v-model="filters.range">
              <option v-for="option in rangeOptions" :key="option.value" :value="option.value">
                {{ option.label }}
              </option>
            </select>
          </div>
        </div>
        <div class="pool-filter-actions">
          <label class="checkbox-field">
            <input v-model="filters.unanswered" type="checkbox" />
            <span>只看还在等待第一封回信的原声</span>
          </label>
          <div class="action-row">
            <button class="button button--primary button--small" type="submit">应用筛选</button>
            <button class="button button--quiet button--small" type="button" @click="resetFilters">
              重置
            </button>
          </div>
        </div>
      </form>
    </details>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在为你翻开几页文字……</p>

    <template v-else-if="data">
      <div class="pool-result-line">
        <p>
          <template v-if="filters.today">
            历史上的今天 · 以 {{ data.reference_date }} 为今天
            <strong v-if="data.total > 0"> · {{ data.total }} 段</strong>
          </template>
          <template v-else-if="filters.unanswered">
            还在等待第一封回信的文字
            <strong v-if="data.total > 0"> · {{ data.total }} 段</strong>
          </template>
          <template v-else-if="filters.mode === 'latest'">
            按公开时间，从近到远慢慢翻阅
            <strong v-if="data.total > 0"> · {{ data.total }} 段</strong>
          </template>
          <template v-else-if="filters.mode === 'oldest'">
            从更早公开的文字开始翻阅
            <strong v-if="data.total > 0"> · {{ data.total }} 段</strong>
          </template>
          <template v-else-if="filters.mode === 'random'">
            一次偶然的相遇
            <strong v-if="data.total > 0"> · {{ data.total }} 段</strong>
          </template>
          <template v-else-if="data.total > 0">
            这一次，有 <strong>{{ data.total }}</strong> 段文字与你相遇
          </template>
          <template v-else>这一次，先让页面安静一会儿</template>
        </p>
        <p v-if="data.excluded_recent > 0" class="pool-result-line__aside">
          最近读过的 {{ data.excluded_recent }} 段已暂时避开
        </p>
      </div>

      <div v-if="data.items.length === 0" class="empty-state">
        <span aria-hidden="true">◌</span>
        <h2>{{ emptyHeading }}</h2>
        <p>
          可能还没有文字公开到这一刻，也可能是当前筛选或最近浏览让这里暂时空着。
          我们不会用未授权、未审核、已撤回、私密或尚未到公开时间的内容来填满页面。
        </p>
        <div class="action-row">
          <button
            v-if="data.excluded_recent > 0"
            class="button button--primary button--small"
            type="button"
            :disabled="clearingHistory"
            @click="clearHistory"
          >
            清除近期浏览并再试
          </button>
          <button v-if="hasFilters" class="button button--paper button--small" type="button" @click="resetFilters">
            重置筛选
          </button>
          <RouterLink class="button button--quiet button--small" :to="{ name: 'origins' }">
            查看公开原声列表
          </RouterLink>
        </div>
      </div>

      <div v-else class="origin-grid pool-grid">
        <article v-for="origin in data.items" :key="origin.id" class="origin-card pool-card">
          <div class="origin-card__meta">
            <span>{{ formatHistoricalTime(origin.content_time) }}</span>
            <span v-if="origin.is_anniversary" class="status-tag status-tag--warm">历史上的今天</span>
          </div>
          <h2>
            <RouterLink :to="{ name: 'origin-detail', params: { id: origin.id } }">
              {{ origin.title }}
            </RouterLink>
          </h2>
          <p class="origin-card__excerpt">{{ origin.excerpt }}</p>
          <div v-if="origin.tags.length" class="tag-row pool-card__tags">
            <span v-for="tag in origin.tags" :key="tag" class="tag-chip">#{{ tag }}</span>
          </div>
          <div v-if="origin.is_anonymous" class="pool-card__badges">
            <span class="status-tag status-tag--neutral">匿名</span>
          </div>
          <div v-if="naturalReasons(origin).length" class="pool-reasons" aria-label="与这段文字相遇的原因">
            <p class="pool-reasons__title">与这段文字相遇，是因为</p>
            <ul>
              <li v-for="(reason, index) in naturalReasons(origin)" :key="`${origin.id}-reason-${index}`">
                {{ reason }}
              </li>
            </ul>
          </div>
          <p
            v-if="isWaitingForFirstPublicEcho(origin) && origin.echo_count > 0"
            class="pool-scope-note"
          >
            公开的第一封回信还在等待；另有 {{ origin.echo_count }} 条回声当前账号可以读到，尚未向所有人公开。
          </p>
          <div class="origin-card__footer">
            <span>{{ authorLabel(origin.author, origin.is_anonymous) }}</span>
            <span>{{ echoVisibilityText(origin) }}</span>
          </div>
          <div class="origin-card__bottom">
            <span>公开于 {{ formatDateTime(origin.published_at) }}</span>
            <RouterLink class="inline-link inline-link--small pool-read-link" :to="{ name: 'origin-detail', params: { id: origin.id } }">
              读这封信 <span aria-hidden="true">→</span>
            </RouterLink>
          </div>
        </article>
      </div>

      <div v-if="data.total > limit" class="pagination">
        <button class="button button--paper button--small" type="button" :disabled="page === 0" @click="goPage(-1)">
          ← 上一页
        </button>
        <span>第 {{ page + 1 }} / {{ pageCount }} 页 · 共 {{ data.total }} 段可发现原声</span>
        <button
          class="button button--paper button--small"
          type="button"
          :disabled="page + 1 >= pageCount"
          @click="goPage(1)"
        >
          下一页 →
        </button>
      </div>

      <details class="pool-explainer">
        <summary>这些文字是怎样与你相遇的？</summary>
        <div class="pool-explainer__body">
          <p>
            这里只留下已经获准公开、到了时间的原声。排序不看点赞和人气，也不使用外部 AI。
            它们会因为还在等待回信、来自更早的时间、与你喜欢的主题相近，或只是偶然，而被轻轻安排到你眼前。
          </p>
          <p>
            最近读过的文字会暂时避开，让新的相遇有机会发生。没有合适的文字时，这里就安静地空着。
          </p>
          <RouterLink class="inline-link inline-link--small" :to="{ name: 'discovery-rules' }">
            查看完整推荐说明与当前权重 <span aria-hidden="true">→</span>
          </RouterLink>
        </div>
      </details>

      <details class="pool-footnote">
        <summary>关于近期浏览与再次相遇</summary>
        <p>
          为了不让你与刚读过的文字太快重逢，最近
          {{ rules?.recent_view_window_hours ?? RECENT_LOCAL_WINDOW_HOURS }} 小时内读过的原声会暂时避开。
          登录后由服务端帮你记住；未登录时只在当前浏览器里记住，不保存正文。
        </p>
        <button
          class="text-button"
          type="button"
          :disabled="clearingHistory"
          @click="clearHistory"
        >
          {{ auth.isAuthenticated ? "清除我的近期浏览记录" : "清除本浏览器的近期浏览记录" }}
        </button>
      </details>
    </template>
  </section>
</template>
