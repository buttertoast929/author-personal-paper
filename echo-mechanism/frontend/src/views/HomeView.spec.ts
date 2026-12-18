import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import { installAuthGuard, routes } from "@/router";

const healthyPayload = {
  status: "ok",
  service: "回声机制 API",
  version: "0.4.0",
  checked_at: "2026-12-18T08:00:00Z",
  database: {
    status: "ok",
    dialect: "sqlite",
    schema_revision: "0004_archive_import",
    detail: null,
  },
};

const weights = {
  unanswered: 30,
  historical_distance: 20,
  topic_preference: 15,
  long_undiscovered: 15,
  anniversary: 10,
  random_exploration: 10,
};
const discoveryRulesPayload = {
  version: "phase3-v1",
  weights,
  default_weights: weights,
  recent_view_window_hours: 72,
  long_undiscovered_days: 90,
  history_distance_years: 50,
  max_topic_preferences: 10,
  components: [
    {
      key: "unanswered",
      label: "尚未收到公开回声",
      weight: 30,
      default_weight: 30,
      description: "没有公开回声时得 1 分。",
    },
  ],
  steps: ["先权限过滤，再评分。"],
  notes: ["不使用外部 AI 或点赞排行。"],
};
const emptyPoolPayload = {
  items: [],
  total: 0,
  limit: 9,
  offset: 0,
  mode: "recommended",
  seed: "test-seed",
  generated_at: "2026-12-18T08:00:00Z",
  reference_date: "2026-12-18",
  weights,
  filtered_total: 0,
  excluded_recent: 0,
};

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

interface MountedHome {
  host: HTMLElement;
  router: Router;
  app: VueApp<Element>;
}

function homeFetch({ healthFailures = 0 }: { healthFailures?: number } = {}) {
  let failures = healthFailures;
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/api/v1/auth/me")) {
      return Promise.resolve(responseStub({ detail: "请先登录后再继续。" }, 401));
    }
    if (url.includes("/api/v1/health")) {
      if (failures > 0) {
        failures -= 1;
        return Promise.reject(new TypeError("Failed to fetch"));
      }
      return Promise.resolve(responseStub(healthyPayload));
    }
    if (url.includes("/api/v1/pool/rules")) {
      return Promise.resolve(responseStub(discoveryRulesPayload));
    }
    if (url.includes("/api/v1/pool/tags")) {
      return Promise.resolve(responseStub({ items: [], total: 0 }));
    }
    if (url.includes("/api/v1/pool")) {
      return Promise.resolve(responseStub(emptyPoolPayload));
    }
    if (url.includes("/api/v1/origins")) {
      return Promise.resolve(responseStub({ items: [], total: 0, limit: 12, offset: 0 }));
    }
    return Promise.resolve(responseStub({ detail: "未在测试中模拟。" }, 404));
  });
}

function healthCalls(fetchMock: ReturnType<typeof homeFetch>): number {
  return fetchMock.mock.calls.filter(([input]) => String(input).includes("/health")).length;
}

async function mountHome(): Promise<MountedHome> {
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({ history: createMemoryHistory(), routes });
  installAuthGuard(router);
  await router.push("/");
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

function unmountHome(mounted: MountedHome): void {
  mounted.app.unmount();
  mounted.host.remove();
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("中文首页", () => {
  it("展示指定标题、副标题、三个真实入口和健康回执", async () => {
    vi.stubGlobal("fetch", homeFetch());
    const mounted = await mountHome();
    const { host } = mounted;

    expect(host.querySelector("h1")?.textContent?.trim()).toBe("回声");
    expect(host.textContent).toContain("有些声音，需要很久才能抵达。");
    const actions = Array.from(host.querySelectorAll<HTMLAnchorElement>(".hero__actions a"));
    expect(actions).toHaveLength(3);
    expect(actions[0].textContent).toContain("寻找一段回声");
    expect(actions[0].getAttribute("href")).toBe("/echo-pool");
    expect(actions[1].textContent).toContain("留下我的原声");
    expect(actions[1].getAttribute("href")).toBe("/origins/new");
    expect(actions[2].textContent).toContain("查看我的时间胶囊");
    expect(actions[2].getAttribute("href")).toBe("/capsules");
    expect(host.textContent).toContain("系统已就绪");
    expect(host.textContent).toContain("SQLite · 本地开发数据库");
    expect(host.textContent).toContain("0004_archive_import");
    expect(host.querySelector('[role="alert"]')).toBeNull();
    unmountHome(mounted);
  });

  it("后端不可用时显示错误状态，点击重试后恢复", async () => {
    const fetchMock = homeFetch({ healthFailures: 1 });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountHome();
    const { host } = mounted;

    expect(host.querySelector('[role="alert"]')).not.toBeNull();
    expect(host.textContent).toContain("暂时没有收到后端的回应");
    expect(host.textContent).toContain("无法连接到后端服务");

    (host.querySelector(".text-button--error") as HTMLButtonElement).click();
    await flushPromises();
    expect(host.textContent).toContain("系统已就绪");
    expect(healthCalls(fetchMock)).toBe(2);
    unmountHome(mounted);
  });

  it("首页入口进入真实回声池页，而不是计划占位页", async () => {
    vi.stubGlobal("fetch", homeFetch());
    const mounted = await mountHome();
    const { host, router } = mounted;

    host.querySelector<HTMLAnchorElement>(".hero__actions a")?.dispatchEvent(
      new MouseEvent("click", { bubbles: true, cancelable: true, button: 0 }),
    );
    await vi.waitFor(() => {
      expect(router.currentRoute.value.path).toBe("/echo-pool");
    });
    await flushPromises();
    await flushPromises();
    expect(host.textContent).toContain("不按热度，让时间与回声相遇。");
    expect(host.textContent).toContain("暂时没有符合条件的原声");
    expect(host.textContent).toContain("不会用未授权、私密或尚未到公开时间的内容填充结果");
    unmountHome(mounted);
  });
});
