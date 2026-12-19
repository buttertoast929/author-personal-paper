<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";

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

const auth = useAuthStore();
const route = useRoute();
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
  { value: "recommended", label: "推荐发现（先权限过滤，再综合评分）" },
  { value: "random", label: "随机发现（不使用人气）" },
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
    metaError.value = caught instanceof Error ? caught.message : "推荐规则加载失败。";
  }
}

async function applyFilters(): Promise<void> {
  message.value = "";
  page.value = 0;
  seed.value = null;
  await load();
}

async function toggleToday(): Promise<void> {
  message.value = "";
  filters.today = !filters.today;
  page.value = 0;
  seed.value = null;
  await load();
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
    message.value = "已清除近期浏览记录，刚刚避开的原声现在可以重新参与发现。";
    page.value = 0;
    seed.value = null;
    await load();
  } catch (caught) {
    error.value = caught instanceof Error ? caught.message : "清除近期浏览记录失败。";
  } finally {
    clearingHistory.value = false;
  }
}

function scoreLabel(origin: PoolOrigin): string {
  return origin.recommendation ? origin.recommendation.score.toFixed(1) : "—";
}

onMounted(async () => {
  await Promise.all([load(), loadMeta()]);
});

watch(
  () => [route.query.unanswered, route.query.today],
  async () => {
    filters.unanswered = queryFlag(route.query.unanswered);
    filters.today = queryFlag(route.query.today);
    if (filters.today) filters.mode = "recommended";
    page.value = 0;
    seed.value = null;
    message.value = "";
    await load();
  },
);
</script>

<template>
  <section class="content-page">
    <header class="page-heading">
      <div>
        <p class="eyebrow">回声池 · ECHO POOL</p>
        <h1>不按热度，让时间与回声相遇。</h1>
        <p class="page-lead">
          先通过后端的权限、授权、审核与公开时间检查，才进入推荐计算。这里没有点赞排行、人气榜或外部 AI；
          空候选时只显示空状态，不会降低门槛来找内容凑数。
        </p>
      </div>
      <div class="pool-heading-actions">
        <RouterLink class="button button--paper" :to="{ name: 'discovery-rules' }">
          读懂推荐规则 <span aria-hidden="true">→</span>
        </RouterLink>
        <RouterLink v-if="auth.isAuthenticated" class="button button--primary" :to="{ name: 'new-origin' }">
          留下我的原声
        </RouterLink>
      </div>
    </header>

    <p v-if="message" class="form-message form-message--success" role="status">{{ message }}</p>
    <p v-if="metaError" class="form-message form-message--error" role="alert">{{ metaError }}</p>

    <div v-if="rules" class="weight-strip" aria-label="当前推荐权重">
      <span class="weight-strip__title">当前推荐权重</span>
      <span v-for="component in rules.components" :key="component.key" class="weight-chip">
        {{ component.label }} <strong>{{ component.weight }}%</strong>
      </span>
      <RouterLink class="inline-link inline-link--small" :to="{ name: 'discovery-rules' }">完整说明</RouterLink>
    </div>

    <form class="form-card pool-filter-card" aria-label="回声池筛选" @submit.prevent="applyFilters">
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
          <span>只看尚未收到公开回声的原声</span>
        </label>
        <div class="action-row">
          <button class="button button--primary button--small" type="submit">应用筛选</button>
          <button
            class="button button--small"
            :class="filters.today ? 'button--primary' : 'button--paper'"
            type="button"
            :aria-pressed="filters.today"
            @click="toggleToday"
          >
            {{ filters.today ? "正在看历史上的今天" : "历史上的今天" }}
          </button>
          <button class="button button--paper button--small" type="button" @click="shuffleRandom">
            随机换一批
          </button>
          <button class="button button--quiet button--small" type="button" @click="resetFilters">
            重置
          </button>
        </div>
      </div>
    </form>

    <p v-if="error" class="form-message form-message--error" role="alert">{{ error }}</p>
    <p v-if="loading" class="loading-line" role="status">正在从已通过权限过滤的原声中寻找……</p>

    <template v-else-if="data">
      <div class="pool-result-line">
        <p>
          <template v-if="filters.today">历史上的今天（参照日期 {{ data.reference_date }}）</template>
          <template v-else>发现结果</template>
          · 权限过滤后 {{ data.filtered_total }} 段 · 近期浏览避让 {{ data.excluded_recent }} 段 ·
          当前可发现 <strong>{{ data.total }}</strong> 段
        </p>
        <p class="muted-text">推荐分只用于排序，不是质量排名，也不是人气。</p>
      </div>

      <div v-if="data.items.length === 0" class="empty-state">
        <span aria-hidden="true">◌</span>
        <h2>{{ emptyHeading }}</h2>
        <p>
          可能是还没有通过审核、授权并到期的公开原声，也可能是当前筛选或近期浏览去重没有留下候选。
          我们不会用未授权、私密或尚未到公开时间的内容填充结果。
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
          <div v-if="origin.tags.length" class="tag-row">
            <span v-for="tag in origin.tags" :key="tag" class="tag-chip">#{{ tag }}</span>
          </div>
          <p class="origin-card__excerpt">{{ origin.excerpt }}</p>
          <div class="pool-card__badges">
            <span v-if="origin.echo_count === 0" class="status-tag status-tag--warm">尚未收到公开回声</span>
            <span v-if="origin.is_anonymous" class="status-tag status-tag--neutral">匿名</span>
          </div>
          <div v-if="origin.recommendation" class="recommendation-box">
            <div class="recommendation-box__score">
              <span>推荐分</span><strong>{{ scoreLabel(origin) }}</strong><span>/ 100</span>
            </div>
            <ul>
              <li v-for="reason in origin.recommendation.reasons" :key="reason">{{ reason }}</li>
            </ul>
          </div>
          <div class="origin-card__footer">
            <span>{{ authorLabel(origin.author, origin.is_anonymous) }}</span>
            <span>{{ origin.echo_count }} 条可见回声</span>
          </div>
          <div class="origin-card__bottom">
            <span>公开于 {{ formatDateTime(origin.published_at) }}</span>
            <RouterLink class="inline-link inline-link--small" :to="{ name: 'origin-detail', params: { id: origin.id } }">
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

      <div class="pool-footnote">
        <p>
          近期浏览去重窗口：{{ rules?.recent_view_window_hours ?? RECENT_LOCAL_WINDOW_HOURS }} 小时。
          登录用户由服务端记录；匿名访客只在本浏览器保存浏览过的原声 ID，不保存正文。随机种子由后端返回以保持分页一致。
        </p>
        <button
          class="text-button"
          type="button"
          :disabled="clearingHistory"
          @click="clearHistory"
        >
          {{ auth.isAuthenticated ? "清除我的近期浏览记录" : "清除本浏览器的近期浏览记录" }}
        </button>
      </div>
    </template>
  </section>
</template>
