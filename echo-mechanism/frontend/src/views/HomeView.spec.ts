import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import { installAuthGuard, routes } from "@/router";

const session = {
  user: {
    id: "home-reader",
    email: "home-reader@example.test",
    username: "home_reader",
    display_name: "虚构读者",
    role: "user",
    timezone: "Asia/Shanghai",
    bio: null,
    is_active: true,
    created_at: "2026-12-18T08:00:00Z",
  },
  csrf_token: "csrf-home",
};
const weights = {
  unanswered: 30,
  historical_distance: 20,
  topic_preference: 15,
  long_undiscovered: 15,
  anniversary: 10,
  random_exploration: 10,
};
const rules = {
  version: "phase3-v1",
  weights,
  default_weights: weights,
  recent_view_window_hours: 72,
  long_undiscovered_days: 90,
  history_distance_years: 50,
  max_topic_preferences: 10,
  components: [],
  steps: [],
  notes: [],
};
const emptyPool = {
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

function homeFetch({ loggedIn = false } = {}) {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/api/v1/auth/me")) {
      return Promise.resolve(
        loggedIn ? responseStub(session) : responseStub({ detail: "请先登录后再继续。" }, 401),
      );
    }
    if (url.includes("/api/v1/pool/rules")) return Promise.resolve(responseStub(rules));
    if (url.includes("/api/v1/pool/tags")) return Promise.resolve(responseStub({ items: [], total: 0 }));
    if (url.includes("/api/v1/pool")) return Promise.resolve(responseStub(emptyPool));
    if (url.includes("/api/v1/origins")) {
      return Promise.resolve(responseStub({ items: [], total: 0, limit: 12, offset: 0 }));
    }
    return Promise.resolve(responseStub({ detail: "未在测试中模拟。" }, 404));
  });
}

async function mountHome({ loggedIn = false } = {}): Promise<{ mounted: MountedHome; fetchMock: ReturnType<typeof homeFetch> }> {
  const fetchMock = homeFetch({ loggedIn });
  vi.stubGlobal("fetch", fetchMock);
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
  return { mounted: { host, router, app }, fetchMock };
}

function unmountHome(mounted: MountedHome): void {
  mounted.app.unmount();
  mounted.host.remove();
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("中文首页 H1-A", () => {
  it("保留品牌主视觉、三个真实入口与原声/回声概念，不再展示开发、版本或系统连通信息", async () => {
    const { mounted, fetchMock } = await mountHome();
    const { host } = mounted;

    expect(host.querySelector("h1")?.textContent?.trim()).toBe("回声");
    expect(host.textContent).toContain("有些声音，需要很久才能抵达。");
    const actions = Array.from(host.querySelectorAll<HTMLAnchorElement>(".hero__actions a"));
    expect(actions.map((item) => item.textContent?.replace(/\s+/g, " ").trim())).toEqual([
      "偶遇一段原声 →",
      "留下我的原声",
      "我的时间胶囊 ↗",
    ]);
    expect(actions[0].getAttribute("href")).toBe("/echo-pool");
    expect(actions[1].getAttribute("href")).toBe("/origins/new");
    expect(actions[2].getAttribute("href")).toBe("/capsules");
    expect(host.textContent).toContain("一段曾经被写下、留下或保存的文字。");
    expect(host.textContent).toContain("在某个时间，对那段文字作出的回应。");
    expect(host.textContent).toContain("从一本漂流本开始");
    expect(host.textContent).toContain("等项目所有者确认后");
    expect(host.textContent).toContain("不编造年份、人数或经历");
    for (const developerText of [
      "v0.4.0",
      "阶段 4",
      "系统连通状态",
      "迁移版本",
      "SQLite",
      "GET /api/v1/health",
      "接口文档",
      "项目蓝图",
    ]) {
      expect(host.textContent).not.toContain(developerText);
    }
    expect(host.querySelector(".system-section")).toBeNull();
    expect(host.querySelector(".hero__fineprint")).toBeNull();
    // 首页本身不再为开发健康回执发请求；首次加载只恢复登录状态。
    expect(fetchMock.mock.calls.map(([input]) => String(input))).toEqual([
      "/api/v1/auth/me",
    ]);
    unmountHome(mounted);
  });

  it("登录后提供真实可用的个人快捷入口，不显示管理员入口或假数字", async () => {
    const { mounted } = await mountHome({ loggedIn: true });
    const { host } = mounted;
    expect(host.textContent).toContain("欢迎回来，虚构读者");
    const quick = Array.from(host.querySelectorAll<HTMLAnchorElement>(".hero__quick-links a"));
    expect(quick.map((item) => item.textContent?.trim())).toEqual([
      "我的原声",
      "我的回声",
      "我的授权",
      "我的邀请",
    ]);
    expect(quick.map((item) => item.getAttribute("href"))).toEqual([
      "/me/origins",
      "/me/echoes",
      "/authorizations",
      "/invitations",
    ]);
    expect(host.textContent).not.toContain("管理后台");
    expect(host.textContent).not.toContain("新回声通知");
    unmountHome(mounted);
  });

  it("“偶遇一段原声”进入真实回声池页；关于回声页面可直接访问", async () => {
    const { mounted } = await mountHome();
    const { host, router } = mounted;
    host.querySelector<HTMLAnchorElement>(".hero__actions a")?.dispatchEvent(
      new MouseEvent("click", { bubbles: true, cancelable: true, button: 0 }),
    );
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/echo-pool"));
    await flushPromises();
    expect(host.textContent).toContain("回声池");
    await router.push("/about");
    await vi.waitFor(() => expect(host.textContent).toContain("关于回声"));
    expect(host.textContent).toContain("你的文字，由你决定给谁看");
    expect(router.currentRoute.value.path).toBe("/about");
    unmountHome(mounted);
  });
});
