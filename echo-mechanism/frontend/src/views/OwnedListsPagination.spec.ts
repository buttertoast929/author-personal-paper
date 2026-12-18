import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type { Echo, OriginDetail } from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const ownerUser = {
  id: "owned-user-1",
  email: "owned-user@example.test",
  username: "owned_user",
  display_name: "虚构列表用户",
  role: "user",
  timezone: "Asia/Shanghai",
  bio: null,
  is_active: true,
  created_at: "2026-12-18T08:00:00Z",
};
const session = { user: ownerUser, csrf_token: "csrf-owned" };

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

function makeOrigin(index: number): OriginDetail {
  return {
    id: `origin-${index}`,
    title: `跨页原声 ${index}`,
    excerpt: `跨页摘要 ${index}`,
    body: `跨页原声正文 ${index}`,
    source_type: "user_text",
    is_anonymous: false,
    author: { display_name: "虚构列表用户", username: "owned_user" },
    content_time: { precision: "unknown", year: null, month: null, day: null },
    publish_at: null,
    published_at: null,
    created_at: "2026-12-18T08:00:00Z",
    echo_count: 0,
    tags: [],
    digitized_at: null,
    is_owner: true,
    can_manage: true,
    management: {
      lifecycle_status: "active",
      moderation_status: "pending",
      authorization_status: "missing",
      visibility: "private",
      is_anonymous: false,
      content_time_precision: "unknown",
      members: [],
    },
  };
}

function makeEcho(
  index: number,
  options: { capsule?: boolean; created?: string; publish?: string } = {},
): Echo {
  const created = options.created ?? "2026-12-18T08:00:00Z";
  const publish = options.publish ?? created;
  return {
    id: `echo-${index}`,
    origin_id: "origin-1",
    parent_echo_id: null,
    body: options.capsule ? `跨页时间胶囊 ${index}` : `跨页普通回声 ${index}`,
    is_anonymous: false,
    author: { display_name: "虚构列表用户", username: "owned_user" },
    depth: 0,
    created_at: created,
    publish_at: publish,
    published_at: null,
    is_mine: true,
    can_manage: true,
    is_due: false,
    management: {
      lifecycle_status: "active",
      moderation_status: "approved",
      visibility: "public",
      is_anonymous: false,
      members: [],
    },
    children: [],
  };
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
  await new Promise((resolve) => window.setTimeout(resolve, 0));
  await nextTick();
  await new Promise((resolve) => window.setTimeout(resolve, 0));
  await nextTick();
  return { host, router, app };
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

function offsetOf(input: RequestInfo | URL): number {
  return Number(new URL(String(input), "http://127.0.0.1").searchParams.get("offset") ?? "0");
}

function pagedOriginsFetch() {
  const origins = [makeOrigin(1), makeOrigin(2), makeOrigin(3)];
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
    if (url.includes("/api/v1/origins/mine?")) {
      const offset = offsetOf(input);
      // 第一页故意只给 2 条（模拟分页边界）；修复前只渲染这两条。
      const items = offset < 2 ? origins.slice(offset, 2) : origins.slice(2);
      return responseStub({ items, total: origins.length, limit: 100, offset });
    }
    throw new Error(`unexpected ${url}`);
  });
}

describe("我的内容列表遍历全部分页", () => {
  it.each([
    ["/me/origins", "我的原声"],
    ["/authorizations", "授权管理"],
  ])("%s 能展示固定上限之后的历史条目", async (path, marker) => {
    vi.stubGlobal("fetch", pagedOriginsFetch());
    const mounted = await mountAt(path);
    const { host } = mounted;
    await vi.waitFor(() => expect(host.textContent).toContain("跨页原声 3"));
    expect(host.textContent).toContain(marker);
    expect(host.textContent).toContain("跨页原声 1");
    expect(host.textContent).toContain("跨页原声 2");
    expect(host.textContent).toContain("跨页原声 3");
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("我的回声显示全部页并保留总条数", async () => {
    const echoes = [makeEcho(1), makeEcho(2), makeEcho(3)];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
        if (url.includes("/api/v1/echoes/mine?")) {
          const offset = offsetOf(input);
          const items = offset < 2 ? echoes.slice(offset, 2) : echoes.slice(2);
          return responseStub({ items, total: echoes.length, limit: 50, offset });
        }
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/me/echoes");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.textContent).toContain("跨页普通回声 3"));
    expect(host.textContent).toContain("共 3 条");
    expect(host.textContent).toContain("跨页普通回声 1");
    expect(host.textContent).toContain("跨页普通回声 2");
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("时间胶囊先取完全部分页再筛选，后页的胶囊也能看到", async () => {
    const regular = makeEcho(1, { created: "2026-12-18T08:00:00Z" });
    const firstCapsule = makeEcho(2, {
      capsule: true,
      created: "2026-12-18T08:00:00Z",
      publish: "2026-12-20T08:00:00Z",
    });
    const secondCapsule = makeEcho(3, {
      capsule: true,
      created: "2026-12-18T08:00:00Z",
      publish: "2026-12-25T08:00:00Z",
    });
    const echoes = [regular, firstCapsule, secondCapsule];
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        calls.push(url);
        if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
        if (url.includes("/api/v1/echoes/mine?")) {
          const offset = offsetOf(input);
          const items = offset < 2 ? echoes.slice(offset, 2) : echoes.slice(2);
          return responseStub({ items, total: echoes.length, limit: 50, offset });
        }
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/capsules");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.textContent).toContain("跨页时间胶囊 3"));
    expect(host.textContent).toContain("跨页时间胶囊 2");
    expect(host.textContent).not.toContain("跨页普通回声 1");
    expect(calls.filter((url) => url.includes("/echoes/mine?")).length).toBe(2);
    mounted.app.unmount();
    mounted.host.remove();
  });
});
