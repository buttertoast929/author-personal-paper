import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type { AdminOverview, DiscoveryRules, DiscoveryWeights, OriginDetail, User } from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const weights: DiscoveryWeights = {
  unanswered: 30,
  historical_distance: 20,
  topic_preference: 15,
  long_undiscovered: 15,
  anniversary: 10,
  random_exploration: 10,
};
const labels: Record<keyof DiscoveryWeights, string> = {
  unanswered: "尚未收到公开回声",
  historical_distance: "历史时间距离",
  topic_preference: "主题偏好",
  long_undiscovered: "公开已久、尚未广泛被发现",
  anniversary: "时间纪念意义",
  random_exploration: "随机探索",
};
const rules: DiscoveryRules = {
  version: "phase3-v1",
  weights,
  default_weights: weights,
  recent_view_window_hours: 72,
  long_undiscovered_days: 90,
  history_distance_years: 50,
  max_topic_preferences: 10,
  components: (Object.keys(weights) as (keyof DiscoveryWeights)[]).map((key) => ({
    key,
    label: labels[key],
    weight: weights[key],
    default_weight: weights[key],
    description: `${labels[key]} 的透明计分说明。`,
  })),
  steps: ["先做权限过滤，再计算推荐分数。"],
  notes: ["不使用外部 AI 服务，不使用点赞排行。"],
};

const baseUser: User = {
  id: "user-1",
  email: "admin@example.test",
  username: "admin",
  display_name: "虚构管理员",
  role: "admin",
  timezone: "Asia/Shanghai",
  bio: null,
  is_active: true,
  created_at: "2026-12-18T08:00:00Z",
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

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("阶段 3 管理配置与主题偏好", () => {
  it("管理员修改六项权重时发送带 CSRF 的 PUT，前端不允许合计不等于 100", async () => {
    const overview: AdminOverview = {
      users: [baseUser],
      pending_origins: [],
      pending_echoes: [],
      total_users: 1,
      total_origins: 0,
      total_echoes: 0,
    };
    let savedWeights: DiscoveryWeights | null = null;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) {
        return responseStub({ user: baseUser, csrf_token: "csrf-admin" });
      }
      if (url.endsWith("/api/v1/admin/overview")) return responseStub(overview);
      if (url.endsWith("/api/v1/pool/rules")) {
        return responseStub(savedWeights ? { ...rules, weights: savedWeights } : rules);
      }
      if (url.endsWith("/api/v1/admin/discovery/weights") && init?.method === "PUT") {
        savedWeights = JSON.parse(String(init.body)) as DiscoveryWeights;
        return responseStub({ ...rules, weights: savedWeights });
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/admin");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#pool-weight-unanswered")).not.toBeNull());
    expect(host.textContent).toContain("今天先看这三件事");
    expect(host.querySelector(".admin-ops-grid")?.textContent).toContain("北秋档案批量导入");
    expect(host.querySelector(".admin-ops-grid")?.textContent).toContain("待审核原声");
    expect(host.querySelector(".admin-ops-grid")?.textContent).toContain("待审核回声");
    const weightsDetails = host.querySelector<HTMLDetailsElement>("#admin-weights");
    expect(weightsDetails?.open).toBe(false);
    if (weightsDetails) weightsDetails.open = true;
    await nextTick();

    const unanswered = host.querySelector<HTMLInputElement>("#pool-weight-unanswered");
    const anniversary = host.querySelector<HTMLInputElement>("#pool-weight-anniversary");
    if (!unanswered || !anniversary) throw new Error("weight inputs missing");
    expect(unanswered.value).toBe("30");
    expect(anniversary.value).toBe("10");
    unanswered.value = "35";
    unanswered.dispatchEvent(new Event("input", { bubbles: true }));
    await flushPromises();
    const saveButton = host.querySelector<HTMLButtonElement>(".pool-weight-save-row button");
    expect(saveButton?.disabled).toBe(true);
    anniversary.value = "5";
    anniversary.dispatchEvent(new Event("input", { bubbles: true }));
    await flushPromises();
    expect(host.textContent).toContain("合计：100%");
    if (!saveButton) throw new Error("save button missing");
    expect(saveButton.disabled).toBe(false);
    saveButton.click();
    await vi.waitFor(() => expect(host.textContent).toContain("推荐权重已保存"));

    const call = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith("/api/v1/admin/discovery/weights") && init?.method === "PUT",
    );
    expect(call).toBeTruthy();
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({
      unanswered: 35,
      anniversary: 5,
      historical_distance: 20,
    });
    expect(call?.[1]?.headers).toMatchObject({ "X-CSRF-Token": "csrf-admin" });
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("设置页显示可选择的主题标签，并把勾选结果通过真实 PUT 保存", async () => {
    const user = { ...baseUser, role: "user" as const, email: "reader@example.test", username: "reader" };
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) {
        return responseStub({ user, csrf_token: "csrf-reader" });
      }
      if (url.endsWith("/api/v1/pool/tags")) {
        return responseStub({
          items: [
            { name: "旧信", count: 2 },
            { name: "新声", count: 1 },
          ],
          total: 2,
        });
      }
      if (url.endsWith("/api/v1/pool/preferences") && init?.method === "PUT") {
        const body = JSON.parse(String(init.body)) as { tags: string[] };
        return responseStub({ tags: body.tags });
      }
      if (url.endsWith("/api/v1/pool/preferences")) return responseStub({ tags: ["旧信"] });
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/settings");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector(".preference-grid")).not.toBeNull());
    const oldTag = host.querySelector<HTMLInputElement>('input[type="checkbox"][value="旧信"]');
    const newTag = host.querySelector<HTMLInputElement>('input[type="checkbox"][value="新声"]');
    if (!oldTag || !newTag) throw new Error("topic checkboxes missing");
    expect(oldTag.checked).toBe(true);
    expect(newTag.checked).toBe(false);
    newTag.checked = true;
    newTag.dispatchEvent(new Event("change", { bubbles: true }));
    const form = host.querySelector(".preference-grid")?.closest("form");
    form?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(host.textContent).toContain("主题偏好已保存"));
    const call = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith("/api/v1/pool/preferences") && init?.method === "PUT",
    );
    expect(call).toBeTruthy();
    expect(JSON.parse(String(call?.[1]?.body)).tags).toEqual(["旧信", "新声"]);
    expect(call?.[1]?.headers).toMatchObject({ "X-CSRF-Token": "csrf-reader" });
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("管理后台优先展示待审核与档案导入，折叠低频权重，并在审核成功后记录本次处理", async () => {
    const pendingOrigin: OriginDetail = {
      id: "origin-pending",
      title: "待审核的虚构原声",
      excerpt: "待审核的虚构摘要",
      body: "这是一段等待审核的虚构正文。",
      source_type: "user_text",
      is_anonymous: false,
      author: { display_name: "虚构作者", username: "pending_author" },
      content_time: { precision: "unknown", year: null, month: null, day: null },
      publish_at: null,
      published_at: null,
      created_at: "2026-12-19T08:00:00Z",
      echo_count: 0,
      tags: [],
      digitized_at: null,
      is_owner: false,
      can_manage: false,
      management: null,
    };
    const overviewWithPending: AdminOverview = {
      users: [baseUser],
      pending_origins: [pendingOrigin],
      pending_echoes: [],
      total_users: 1,
      total_origins: 1,
      total_echoes: 0,
    };
    const overviewAfterReview: AdminOverview = {
      ...overviewWithPending,
      pending_origins: [],
    };
    let reviewed = false;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) {
        return responseStub({ user: baseUser, csrf_token: "csrf-admin" });
      }
      if (url.endsWith("/api/v1/admin/overview")) {
        return responseStub(reviewed ? overviewAfterReview : overviewWithPending);
      }
      if (url.endsWith("/api/v1/pool/rules")) return responseStub(rules);
      if (url.endsWith("/api/v1/admin/origins/origin-pending/moderation") && init?.method === "POST") {
        reviewed = true;
        return responseStub(pendingOrigin);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/admin");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.textContent).toContain("待审核的虚构原声"));
    expect(host.textContent).toContain("今天先看这三件事");
    expect(host.querySelector(".admin-ops-grid")?.textContent).toContain("待审核原声");
    expect(host.querySelector(".admin-ops-grid")?.textContent).toContain("北秋档案批量导入");
    expect(host.textContent).toContain("待处理提醒");
    expect(host.textContent).toContain("还有 1 条原声、0 条回声等待审核");
    expect(host.querySelector<HTMLDetailsElement>("#admin-weights")?.open).toBe(false);
    expect(host.textContent).toContain("这次打开页面后还没有处理记录");

    const approve = Array.from(host.querySelectorAll<HTMLButtonElement>("button")).find(
      (button) => button.textContent?.trim() === "通过审核",
    );
    if (!approve) throw new Error("approve button missing");
    approve.click();
    await vi.waitFor(() =>
      expect(host.textContent).toContain("《待审核的虚构原声》已记录审核结果：审核通过。"),
    );
    await vi.waitFor(() => expect(host.querySelector(".admin-recent-list")).not.toBeNull());
    expect(host.querySelector(".admin-recent-list")?.textContent).toContain("《待审核的虚构原声》已记录审核结果：审核通过。");
    expect(host.textContent).toContain("目前没有待审核内容");
    const call = fetchMock.mock.calls.find(
      ([input, init]) =>
        String(input).endsWith("/api/v1/admin/origins/origin-pending/moderation") && init?.method === "POST",
    );
    expect(call?.[1]?.headers).toMatchObject({ "X-CSRF-Token": "csrf-admin" });
    mounted.app.unmount();
    mounted.host.remove();
  });
});
