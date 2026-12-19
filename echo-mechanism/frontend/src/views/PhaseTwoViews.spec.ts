import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type { EchoTreeResponse, OriginDetail } from "@/api/types";
import { installAuthGuard, routes } from "@/router";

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

const baseOrigin: OriginDetail = {
  id: "origin-1",
  title: "一棵会回信的时间树",
  excerpt: "一段虚构的公开正文。",
  body: "一段虚构的公开正文，用来测试关系树是否真正渲染。",
  source_type: "user_text",
  is_anonymous: false,
  author: { display_name: "虚构作者", username: "writer" },
  content_time: { precision: "unknown", year: null, month: null, day: null },
  publish_at: "2026-12-18T08:00:00Z",
  published_at: "2026-12-18T08:00:00Z",
  created_at: "2026-12-18T07:00:00Z",
  echo_count: 2,
  tags: [],
  digitized_at: null,
  is_owner: false,
  can_manage: false,
  management: null,
};

const tree: EchoTreeResponse = {
  origin_id: "origin-1",
  total: 2,
  root_total: 1,
  limit: 12,
  offset: 0,
  max_depth: 8,
  items: [
    {
      id: "echo-1",
      origin_id: "origin-1",
      parent_echo_id: null,
      body: "第一层回声",
      is_anonymous: false,
      author: { display_name: "虚构读者", username: "reader" },
      depth: 0,
      created_at: "2026-12-18T08:10:00Z",
      publish_at: "2026-12-18T08:10:00Z",
      published_at: "2026-12-18T08:11:00Z",
      is_mine: false,
      can_manage: false,
      is_due: true,
      management: null,
      children: [
        {
          id: "echo-2",
          origin_id: "origin-1",
          parent_echo_id: "echo-1",
          body: "第二层匿名回复",
          is_anonymous: true,
          author: null,
          depth: 1,
          created_at: "2026-12-18T08:12:00Z",
          publish_at: "2026-12-18T08:12:00Z",
          published_at: "2026-12-18T08:13:00Z",
          is_mine: false,
          can_manage: false,
          is_due: true,
          management: null,
          children: [],
        },
      ],
    },
  ],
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
  await flushPromises();
  await flushPromises();
  return { host, router, app };
}

function unmount(mounted: Mounted): void {
  mounted.app.unmount();
  mounted.host.remove();
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("阶段 2 真实页面", () => {
  it("登录页把后端错误显示给用户，不假装成功", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub({ detail: "未登录" }, 401);
        if (url.endsWith("/api/v1/auth/login")) {
          return responseStub({ detail: "邮箱或密码不正确。" }, 401);
        }
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/login");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#login-email")).not.toBeNull());

    const email = host.querySelector<HTMLInputElement>("#login-email");
    const password = host.querySelector<HTMLInputElement>("#login-password");
    assertPresent(email);
    assertPresent(password);
    email.value = "reader@example.test";
    email.dispatchEvent(new Event("input", { bubbles: true }));
    password.value = "WrongPass123";
    password.dispatchEvent(new Event("input", { bubbles: true }));
    host.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));

    await vi.waitFor(() => {
      expect(host.textContent).toContain("邮箱或密码不正确。");
    });
    expect(host.querySelector('[role="alert"]')?.textContent).toContain("邮箱或密码不正确。");
    expect(mounted.router.currentRoute.value.path).toBe("/login");
    unmount(mounted);
  });

  it("公开原声列表只渲染后端返回的真实卡片", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub({ detail: "未登录" }, 401);
        if (url.includes("/api/v1/origins?")) {
          return responseStub({
            items: [
              {
                ...baseOrigin,
                id: "origin-public-1",
                title: "公开的测试原声",
                excerpt: "这是列表摘要。",
                author: null,
                is_anonymous: true,
                echo_count: 3,
              },
            ],
            total: 1,
            limit: 12,
            offset: 0,
          });
        }
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/origins");
    const { host } = mounted;

    await vi.waitFor(() => {
      expect(host.textContent).toContain("公开的测试原声");
    });
    expect(host.querySelectorAll(".origin-card")).toHaveLength(1);
    expect(host.textContent).toContain("这是列表摘要。");
    expect(host.textContent).toContain("匿名作者");
    expect(host.textContent).toContain("3 条回声");
    unmount(mounted);
  });

  it("原声详情递归展示可见回声树与非匿名/匿名作者", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub({ detail: "未登录" }, 401);
        if (url.includes("/api/v1/origins/origin-1/echoes?")) return responseStub(tree);
        if (url.endsWith("/api/v1/origins/origin-1")) return responseStub(baseOrigin);
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/origins/origin-1");
    const { host } = mounted;

    await vi.waitFor(() => {
      expect(host.querySelector("h1")?.textContent).toBe("一棵会回信的时间树");
    });
    expect(host.textContent).toContain("一段虚构的公开正文，用来测试关系树是否真正渲染。");
    expect(host.querySelectorAll(".echo-node")).toHaveLength(2);
    expect(host.textContent).toContain("第一层回声");
    expect(host.querySelector(".echo-node__children .echo-node")?.textContent).toContain("第二层匿名回复");
    expect(host.querySelector(".echo-node__children .echo-node")?.textContent).toContain("匿名作者");
    expect(host.querySelector(".management-panel")).toBeNull();
    unmount(mounted);
  });

  it("原声作者点击授权按钮会真实发送带 CSRF 的 POST 并刷新状态", async () => {
    let authorized = false;
    const session = {
      user: {
        id: "owner-1",
        email: "writer@example.test",
        username: "writer",
        display_name: "虚构作者",
        role: "user",
        timezone: "Asia/Shanghai",
        bio: null,
        is_active: true,
        created_at: "2026-12-18T06:00:00Z",
      },
      csrf_token: "csrf-owner",
    };
    const ownedOrigin: OriginDetail = {
      ...baseOrigin,
      is_owner: true,
      can_manage: true,
      management: {
        lifecycle_status: "active",
        moderation_status: "approved",
        authorization_status: "missing",
        visibility: "public",
        is_anonymous: false,
        content_time_precision: "unknown",
        members: [],
      },
    };
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
      if (url.endsWith("/api/v1/origins/origin-1/authorizations") && init?.method === "POST") {
        expect(init.headers).toMatchObject({ "X-CSRF-Token": "csrf-owner" });
        expect(init.credentials).toBe("include");
        authorized = true;
        return responseStub({ id: "auth-1", status: "granted" });
      }
      if (url.includes("/api/v1/origins/origin-1/echoes?")) {
        return responseStub({ ...tree, items: [], total: 0, root_total: 0 });
      }
      if (url.endsWith("/api/v1/origins/origin-1")) {
        return responseStub({
          ...ownedOrigin,
          management: {
            ...ownedOrigin.management!,
            authorization_status: authorized ? "granted" : "missing",
          },
        });
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/origins/origin-1");
    const { host } = mounted;

    await vi.waitFor(() => {
      expect(host.textContent).toContain("确认公开授权");
    });
    const grantButton = Array.from(host.querySelectorAll("button")).find(
      (button) => button.textContent?.trim() === "确认公开授权",
    );
    assertPresent(grantButton);
    grantButton.click();
    await vi.waitFor(() => {
      expect(host.textContent).toContain("公开授权已确认");
    });
    expect(authorized).toBe(true);
    expect(
      fetchMock.mock.calls.some(
        ([input, init]) =>
          String(input).endsWith("/api/v1/origins/origin-1/authorizations") &&
          init?.method === "POST",
      ),
    ).toBe(true);
    expect(host.querySelector(".management-panel")?.textContent).toContain("已授权");
    unmount(mounted);
  });

  it("已归档原声不显示编辑、授权、归档按钮或回声表单，并请求完整 20 层关系树", async () => {
    const session = {
      user: {
        id: "owner-archived",
        email: "owner-archived@example.test",
        username: "owner_archived",
        display_name: "虚构归档所有者",
        role: "user",
        timezone: "Asia/Shanghai",
        bio: null,
        is_active: true,
        created_at: "2026-12-18T06:00:00Z",
      },
      csrf_token: "csrf-archived",
    };
    const archivedOrigin: OriginDetail = {
      ...baseOrigin,
      title: "已归档的虚构原声",
      is_owner: true,
      can_manage: true,
      published_at: null,
      management: {
        lifecycle_status: "archived",
        moderation_status: "approved",
        authorization_status: "revoked",
        visibility: "public",
        is_anonymous: false,
        content_time_precision: "unknown",
        members: [],
      },
    };
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
      if (url.includes("/api/v1/origins/origin-1/echoes?")) {
        return responseStub({ ...tree, items: [], total: 0, root_total: 0, max_depth: 20 });
      }
      if (url.endsWith("/api/v1/origins/origin-1")) return responseStub(archivedOrigin);
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/origins/origin-1");
    const { host } = mounted;

    await vi.waitFor(() => {
      expect(host.querySelector("h1")?.textContent).toBe("已归档的虚构原声");
    });
    expect(host.textContent).toContain("生命周期");
    expect(host.textContent).toContain("已归档");
    expect(host.textContent).toContain("不能再留下回声");
    expect(host.querySelector('a[href="/origins/origin-1/edit"]')).toBeNull();
    expect(host.querySelector("#echo-body")).toBeNull();
    for (const actionText of ["确认公开授权", "撤回公开授权", "归档这段原声", "重新提交审核"]) {
      expect(
        Array.from(host.querySelectorAll("button")).some((button) =>
          button.textContent?.includes(actionText),
        ),
      ).toBe(false);
    }
    expect(
      fetchMock.mock.calls.some(([input]) =>
        String(input).includes("/api/v1/origins/origin-1/echoes?") &&
        String(input).includes("max_depth=20"),
      ),
    ).toBe(true);
    unmount(mounted);
  });

  it("退出失败保留登录态并显示错误；退出成功卸载当前公开页并回到首页", async () => {
    let logoutStatus = 503;
    const session = {
      user: {
        id: "admin-logout",
        email: "admin-logout@example.test",
        username: "admin_logout",
        display_name: "虚构退出管理员",
        role: "admin",
        timezone: "Asia/Shanghai",
        bio: null,
        is_active: true,
        created_at: "2026-12-18T06:00:00Z",
      },
      csrf_token: "csrf-logout",
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
        if (url.endsWith("/api/v1/auth/logout")) {
          return logoutStatus === 204
            ? responseStub(null, 204)
            : responseStub({ detail: "退出接口暂时不可用。" }, logoutStatus);
        }
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/roadmap");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#nav-account-button")).not.toBeNull());
    host.querySelector<HTMLButtonElement>("#nav-account-button")?.click();
    await vi.waitFor(() =>
      expect(host.querySelector("#nav-account-button")?.getAttribute("aria-expanded")).toBe("true"),
    );
    const findLogout = () =>
      Array.from(host.querySelectorAll("button")).find(
        (button) => button.textContent?.trim() === "退出登录",
      );
    expect(host.textContent).toContain("虚构退出管理员");
    findLogout()?.click();
    await vi.waitFor(() => expect(host.textContent).toContain("退出登录没有完成"));
    expect(host.textContent).toContain("虚构退出管理员");
    expect(host.querySelector('[role="alert"]')?.textContent).toContain("退出登录没有完成");
    expect(mounted.router.currentRoute.value.path).toBe("/roadmap");

    logoutStatus = 204;
    findLogout()?.click();
    await vi.waitFor(() => expect(mounted.router.currentRoute.value.path).toBe("/"));
    expect(host.textContent).not.toContain("虚构退出管理员");
    expect(host.textContent).toContain("登录 / 注册");
    expect(findLogout()).toBeUndefined();
    unmount(mounted);
  });
});

function assertPresent<T>(value: T | null | undefined): asserts value is T {
  expect(value).toBeTruthy();
}
