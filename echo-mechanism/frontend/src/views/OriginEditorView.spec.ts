import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type { OriginDetail } from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const ownerUser = {
  id: "owner-edit",
  email: "owner-edit@example.test",
  username: "owner_edit",
  display_name: "虚构编辑者",
  role: "user",
  timezone: "Asia/Shanghai",
  bio: null,
  is_active: true,
  created_at: "2026-12-18T08:00:00Z",
};
const session = { user: ownerUser, csrf_token: "csrf-edit" };

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

const ownedOrigin: OriginDetail = {
  id: "origin-1",
  title: "编辑前的虚构原声",
  excerpt: "这是虚构摘要。",
  body: "这是用于测试编辑回归的虚构正文。",
  source_type: "user_text",
  is_anonymous: false,
  author: { display_name: "虚构编辑者", username: "owner_edit" },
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

describe("原声编辑页", () => {
  it("编辑默认私有的原声不发送空成员名单，保存修改会真实 PATCH", async () => {
    let patchBody: Record<string, unknown> | null = null;
    let saved = ownedOrigin;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
      if (url.includes("/api/v1/origins/origin-1/echoes?")) {
        return responseStub({
          origin_id: "origin-1",
          items: [],
          total: 0,
          root_total: 0,
          limit: 12,
          offset: 0,
          max_depth: 8,
        });
      }
      if (url.endsWith("/api/v1/origins/origin-1") && init?.method === "PATCH") {
        patchBody = JSON.parse(String(init.body)) as Record<string, unknown>;
        saved = {
          ...ownedOrigin,
          title: String(patchBody.title),
          body: String(patchBody.body),
        };
        return responseStub(saved);
      }
      if (url.endsWith("/api/v1/origins/origin-1")) return responseStub(saved);
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/origins/origin-1/edit");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#origin-title")).not.toBeNull());
    const title = host.querySelector<HTMLInputElement>("#origin-title");
    if (!title) throw new Error("missing title input");
    expect(title.value).toBe("编辑前的虚构原声");
    title.value = "修改后的私有虚构原声";
    title.dispatchEvent(new Event("input", { bubbles: true }));
    host.querySelector("form")?.dispatchEvent(
      new Event("submit", { bubbles: true, cancelable: true }),
    );

    await vi.waitFor(() => expect(patchBody).not.toBeNull());
    expect(patchBody).toMatchObject({
      title: "修改后的私有虚构原声",
      visibility: "private",
      tag_names: [],
    });
    expect(patchBody).not.toHaveProperty("member_identifiers");
    expect(patchBody).toHaveProperty("body");
    await vi.waitFor(() =>
      expect(mounted.router.currentRoute.value.path).toBe("/origins/origin-1"),
    );
    expect(host.textContent).toContain("修改后的私有虚构原声");
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("编辑加载失败时只显示错误，不显示空白可提交表单", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
        if (url.endsWith("/api/v1/origins/origin-1")) {
          return responseStub({ detail: "没有找到这段原声。" }, 404);
        }
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/origins/origin-1/edit");
    const { host } = mounted;

    await vi.waitFor(() => expect(host.textContent).toContain("没有找到这段原声。"));
    expect(host.textContent).toContain("没有载入可编辑的原声");
    expect(host.querySelector("form")).toBeNull();
    expect(host.querySelector("#origin-title")).toBeNull();
    expect(
      Array.from(host.querySelectorAll("button")).some((button) =>
        button.textContent?.includes("保存修改"),
      ),
    ).toBe(false);
    mounted.app.unmount();
    mounted.host.remove();
  });
});
