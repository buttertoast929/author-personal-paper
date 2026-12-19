import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type { DiscoveryPoolResponse, DiscoveryRules, PoolOrigin } from "@/api/types";
import { installAuthGuard, routes } from "@/router";
import { recentViewStorageKey } from "@/utils/recentViews";

const weights = {
  unanswered: 30,
  historical_distance: 20,
  topic_preference: 15,
  long_undiscovered: 15,
  anniversary: 10,
  random_exploration: 10,
};

const rules: DiscoveryRules = {
  version: "phase3-v1",
  weights,
  default_weights: weights,
  recent_view_window_hours: 72,
  long_undiscovered_days: 90,
  history_distance_years: 50,
  max_topic_preferences: 10,
  components: [
    { key: "unanswered", label: "尚未收到公开回声", weight: 30, default_weight: 30, description: "没有公开回声时得 1 分。" },
    { key: "historical_distance", label: "历史时间距离", weight: 20, default_weight: 20, description: "历史年份距今越远得分越高。" },
    { key: "topic_preference", label: "主题偏好", weight: 15, default_weight: 15, description: "命中主动选择的主题标签。" },
    { key: "long_undiscovered", label: "公开已久、尚未广泛被发现", weight: 15, default_weight: 15, description: "按实际公开时长计分。" },
    { key: "anniversary", label: "时间纪念意义", weight: 10, default_weight: 10, description: "精确到日且是历史上的今天。" },
    { key: "random_exploration", label: "随机探索", weight: 10, default_weight: 10, description: "本地哈希产生的稳定随机。" },
  ],
  steps: [
    "第一步 · 权限过滤：只保留已授权、审核通过并到期的公开原声。",
    "第四步 · 打分：六项 0–1 分量乘以当前权重。",
  ],
  notes: [
    "不使用外部 AI 服务，不依赖向量数据库。",
    "不使用点赞数、收藏数、评论数或人气排行。",
    "候选为空时返回空列表，不降低权限要求。",
  ],
};

const origin: PoolOrigin = {
  id: "origin-pool-1",
  title: "旧信里的回声",
  excerpt: "一段虚构的公开摘要。",
  source_type: "historical_message",
  is_anonymous: false,
  author: { display_name: "虚构作者", username: "writer" },
  content_time: { precision: "day", year: 1998, month: 12, day: 18 },
  publish_at: "2025-01-01T00:00:00Z",
  published_at: "2025-01-01T00:00:00Z",
  created_at: "2024-12-31T00:00:00Z",
  echo_count: 0,
  tags: ["旧信", "记忆"],
  is_anniversary: true,
  recommendation: {
    score: 83.7,
    components: {
      unanswered: 1,
      historical_distance: 0.56,
      topic_preference: 1,
      long_undiscovered: 0.9,
      anniversary: 1,
      random_exploration: 0.4,
    },
    weighted: { unanswered: 30, historical_distance: 11.2, topic_preference: 15, long_undiscovered: 13.5, anniversary: 10, random_exploration: 4 },
    reasons: ["尚未收到公开回声", "历史时间距今约 28 年"],
  },
};

function poolResponse(overrides: Partial<DiscoveryPoolResponse> = {}): DiscoveryPoolResponse {
  return {
    items: [],
    total: 0,
    limit: 9,
    offset: 0,
    mode: "recommended",
    seed: "seed-x",
    generated_at: "2026-12-18T08:00:00Z",
    reference_date: "2026-12-18",
    weights,
    filtered_total: 0,
    excluded_recent: 0,
    ...overrides,
  };
}

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

async function flushPromises(): Promise<void> {
  await new Promise((resolve) => window.setTimeout(resolve, 0));
  await nextTick();
}

interface Mounted {
  host: HTMLElement;
  router: Router;
  app: VueApp<Element>;
}

async function mountAt(path: string): Promise<Mounted> {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({ history: createMemoryHistory(), routes });
  installAuthGuard(router);
  await router.push(path);
  await router.isReady();
  const host = document.createElement("div");
  document.body.appendChild(host);
  const app = createApp(App);
  app.use(pinia);
  app.use(router);
  app.mount(host);
  await flushPromises();
  await flushPromises();
  return { host, router, app };
}

function unmount(mounted: Mounted): void {
  mounted.app.unmount();
  mounted.host.remove();
}

function poolFetch(handler: (url: string) => Response | undefined) {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/api/v1/auth/me")) return Promise.resolve(responseStub({ detail: "未登录" }, 401));
    if (url.includes("/api/v1/pool/rules")) return Promise.resolve(responseStub(rules));
    if (url.includes("/api/v1/pool/tags")) {
      return Promise.resolve(
        responseStub({ items: [{ name: "旧信", count: 1 }, { name: "记忆", count: 1 }], total: 2 }),
      );
    }
    return Promise.resolve(handler(url) ?? responseStub({ detail: "未模拟" }, 404));
  });
}

beforeEach(() => {
  window.localStorage.clear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.clear();
  document.body.innerHTML = "";
});

describe("回声池与推荐规则页面", () => {
  it("回声池以阅读与自然中文相遇理由为中心，不展示数字评分和权重条", async () => {
    const fetchMock = poolFetch((url) => {
      if (url.includes("/api/v1/pool?")) {
        return responseStub(
          poolResponse({ items: [origin], total: 1, filtered_total: 2, excluded_recent: 1 }),
        );
      }
      return undefined;
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/echo-pool");
    const { host } = mounted;

    await vi.waitFor(() => expect(host.textContent).toContain("旧信里的回声"));
    expect(host.textContent).toContain("不按热度，让时间与回声相遇。");
    expect(host.textContent).toContain("历史上的今天");
    expect(host.textContent).toContain("与这段文字相遇，是因为");
    expect(host.textContent).toContain("正在等待第一封回信");
    expect(host.textContent).toContain("来自约 28 年前的一段文字");
    expect(host.textContent).toContain("你当前还读不到回声");
    expect(host.textContent).toContain("最近读过的 1 段已暂时避开");
    expect(host.textContent).toContain("#旧信");
    for (const technicalText of [
      "推荐分",
      "83.7",
      "/ 100",
      "当前推荐权重",
      "尚未收到公开回声",
      "权限过滤后",
      "近期浏览避让",
      "历史时间距今约 28 年",
    ]) {
      expect(host.textContent).not.toContain(technicalText);
    }
    expect(host.querySelector(".weight-strip")).toBeNull();
    const advanced = host.querySelector<HTMLDetailsElement>("details.pool-advanced");
    expect(advanced).not.toBeNull();
    expect(advanced?.open).toBe(false);
    expect(host.querySelector<HTMLDetailsElement>("details.pool-explainer")?.open).toBe(false);
    expect(host.querySelector<HTMLDetailsElement>("details.pool-footnote")?.open).toBe(false);
    unmount(mounted);
  });

  it("推荐理由按真实分量改写成自然中文，并清楚区分公开回声与当前账号可读回声", async () => {
    const origins: PoolOrigin[] = [
      {
        ...origin,
        id: "origin-pool-2",
        title: "沉静了许久的信",
        is_anniversary: false,
        echo_count: 0,
        recommendation: {
          ...origin.recommendation!,
          reasons: ["已公开约 120 天，仍待被发现", "命中 2 个主题偏好标签", "随机探索"],
        },
      },
      {
        ...origin,
        id: "origin-pool-3",
        title: "只给此刻读到的回声",
        is_anniversary: true,
        echo_count: 1,
        recommendation: {
          ...origin.recommendation!,
          reasons: ["今天是历史日期的纪念日", "尚未收到公开回声"],
        },
      },
      {
        ...origin,
        id: "origin-pool-4",
        title: "刚公开的一封信",
        is_anniversary: false,
        echo_count: 0,
        recommendation: {
          ...origin.recommendation!,
          reasons: ["已公开约 0 天，仍待被发现"],
        },
      },
    ];
    const fetchMock = poolFetch((url) => {
      if (url.includes("/api/v1/pool?")) {
        return responseStub(poolResponse({ items: origins, total: 3, filtered_total: 3 }));
      }
      return undefined;
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/echo-pool");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelectorAll(".pool-card")).toHaveLength(3));
    expect(host.textContent).toContain("一段沉静了许久的文字");
    expect(host.textContent).toContain("一段公开还不到一天的文字");
    expect(host.textContent).toContain("与你偏爱的 2 个主题相遇");
    expect(host.textContent).toContain("一次偶然的相遇");
    expect(host.textContent).toContain("过去的今天");
    expect(host.textContent).toContain("正在等待第一封回信");
    expect(host.textContent).toContain("公开的第一封回信还在等待；另有 1 条回声当前账号可以读到，尚未向所有人公开。");
    expect(host.textContent).toContain("你当前可读到 1 条回声");
    expect(host.textContent).toContain("你当前还读不到回声");
    for (const rawTechnicalReason of [
      "已公开约 120 天，仍待被发现",
      "已公开约 0 天，仍待被发现",
      "命中 2 个主题偏好标签",
      "今天是历史日期的纪念日",
      "尚未收到公开回声",
      "推荐分",
    ]) {
      expect(host.textContent).not.toContain(rawTechnicalReason);
    }
    unmount(mounted);
  });

  it("把本地近期浏览 ID 作为 exclude_ids 发给后端，且保留空状态说明", async () => {
    window.localStorage.setItem(
      recentViewStorageKey,
      JSON.stringify([{ id: "recent-origin-id", viewedAt: Date.now() }]),
    );
    const fetchMock = poolFetch((url) => {
      if (url.includes("/api/v1/pool?")) return responseStub(poolResponse({ excluded_recent: 1 }));
      return undefined;
    });
    vi.stubGlobal("fetch", fetchMock);
    await mountAt("/echo-pool");
    await vi.waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([input]) => String(input).includes("/api/v1/pool?")),
      ).toBe(true);
    });
    const poolUrl = new URL(
      String(fetchMock.mock.calls.find(([input]) => String(input).includes("/api/v1/pool?"))?.[0]),
      "http://localhost",
    );
    expect(poolUrl.searchParams.getAll("exclude_ids")).toContain("recent-origin-id");
  });

  it("筛选、只看尚无回声与历史上的今天会发送真实查询参数，并为空候选显示空状态", async () => {
    const fetchMock = poolFetch((url) => {
      if (url.includes("/api/v1/pool/on-this-day")) return responseStub(poolResponse({ mode: "recommended", reference_date: "2026-12-18" }));
      if (url.includes("/api/v1/pool?")) return responseStub(poolResponse({ filtered_total: 0 }));
      return undefined;
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/echo-pool");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#pool-tag")).not.toBeNull());

    const setValue = (selector: string, value: string) => {
      const element = host.querySelector<HTMLInputElement | HTMLSelectElement>(selector);
      if (!element) throw new Error(`missing ${selector}`);
      element.value = value;
      element.dispatchEvent(new Event("change", { bubbles: true }));
      element.dispatchEvent(new Event("input", { bubbles: true }));
    };
    setValue("#pool-tag", "旧信");
    setValue("#pool-year", "1998");
    setValue("#pool-range", "30d");
    const unanswered = host.querySelector<HTMLInputElement>(".pool-filter-card input[type=checkbox]");
    if (!unanswered) throw new Error("missing unanswered checkbox");
    unanswered.checked = true;
    unanswered.dispatchEvent(new Event("change", { bubbles: true }));
    host.querySelector("form[aria-label='回声池高级筛选']")?.dispatchEvent(
      new Event("submit", { bubbles: true, cancelable: true }),
    );
    await vi.waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([input]) => {
          const raw = String(input);
          return raw.includes("/api/v1/pool?") && raw.includes("tag=%E6%97%A7%E4%BF%A1");
        }),
      ).toBe(true);
    });
    const url = new URL(
      String(fetchMock.mock.calls.find(([input]) => String(input).includes("tag="))?.[0]),
      "http://localhost",
    );
    expect(url.searchParams.get("tag")).toBe("旧信");
    expect(url.searchParams.get("year")).toBe("1998");
    expect(url.searchParams.get("unanswered")).toBe("true");
    expect(url.searchParams.get("published_after")).not.toBeNull();
    expect(url.searchParams.get("mode")).toBe("recommended");

    await vi.waitFor(() => expect(host.textContent).toContain("暂时没有符合条件的原声"));
    const todayButton = host.querySelector<HTMLButtonElement>('[data-preset="today"]');
    if (!todayButton) throw new Error("missing today preset");
    todayButton.click();
    await vi.waitFor(() => {
      expect(fetchMock.mock.calls.some(([input]) => String(input).includes("/api/v1/pool/on-this-day"))).toBe(true);
    });
    await vi.waitFor(() => expect(host.textContent).toContain("历史上的今天还没有可读的原声"));
    expect(todayButton.getAttribute("aria-pressed")).toBe("true");
    expect(host.textContent).toContain("我们不会用未授权、未审核、已撤回、私密或尚未到公开时间的内容来填满页面。");
    unmount(mounted);
  });

  it("推荐规则页展示来源可验证的步骤、权重、参数和边界说明", async () => {
    vi.stubGlobal("fetch", poolFetch(() => undefined));
    const mounted = await mountAt("/discovery-rules");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.textContent).toContain("先有权限，才有推荐。"));
    expect(host.textContent).toContain("第一步 · 权限过滤");
    expect(host.textContent).toContain("六项权重（合计 100%）");
    expect(host.textContent).toContain("随机探索");
    expect(host.textContent).toContain("不使用外部 AI 服务");
    expect(host.textContent).toContain("不使用点赞数");
    expect(host.textContent).toContain("72 小时");
    unmount(mounted);
  });

  it("顶部“发现”的等待回声/历史上的今天深链接会应用对应筛选", async () => {
    const fetchMock = poolFetch((url) => {
      if (url.includes("/api/v1/pool/on-this-day")) {
        return responseStub(poolResponse({ reference_date: "2026-12-19" }));
      }
      if (url.includes("/api/v1/pool?")) return responseStub(poolResponse());
      return undefined;
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/echo-pool?unanswered=1");
    const { host } = mounted;
    await vi.waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([input]) => String(input).includes("/api/v1/pool?") && String(input).includes("unanswered=true")),
      ).toBe(true);
    });
    expect(
      host.querySelector<HTMLInputElement>(".pool-filter-card input[type=checkbox]")?.checked,
    ).toBe(true);
    expect(host.querySelector('[data-preset="waiting"]')?.getAttribute("aria-pressed")).toBe("true");

    await mounted.router.push("/echo-pool?today=1");
    await flushPromises();
    await vi.waitFor(() => {
      expect(
        fetchMock.mock.calls.some(([input]) => String(input).includes("/api/v1/pool/on-this-day")),
      ).toBe(true);
    });
    expect(host.querySelector('[data-preset="today"]')?.getAttribute("aria-pressed")).toBe("true");
    expect(host.textContent).toContain("历史上的今天 · 以 2026-12-19 为今天");
    unmount(mounted);
  });
});
