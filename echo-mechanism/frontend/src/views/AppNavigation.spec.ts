import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import { installAuthGuard, routes } from "@/router";

const adminSession = {
  user: {
    id: "nav-admin-1",
    email: "nav-admin@example.test",
    username: "nav_admin",
    display_name: "虚构管理员",
    role: "admin",
    timezone: "Asia/Shanghai",
    bio: null,
    is_active: true,
    created_at: "2026-12-19T08:00:00Z",
  },
  csrf_token: "csrf-nav-admin",
};

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

interface Mounted {
  host: HTMLElement;
  router: Router;
  app: VueApp<Element>;
}

async function mountAt(path: string, session: typeof adminSession | null): Promise<Mounted> {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) {
        return responseStub(session ?? { detail: "请先登录后再继续。" }, session ? 200 : 401);
      }
      throw new Error(`unexpected ${url}`);
    }),
  );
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
  return { host, router, app };
}

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("H1-A 顶部导航", () => {
  it("未登录只显示首页、发现、关于回声、登录入口；发现菜单可点击并可用 Escape/外部点击关闭", async () => {
    const mounted = await mountAt("/", null);
    const { host } = mounted;
    const header = host.querySelector("header");
    expect(header).not.toBeNull();
    expect(
      Array.from(header?.querySelectorAll<HTMLAnchorElement>(".site-nav__primary > a") ?? []).map(
        (item) => item.textContent?.trim(),
      ),
    ).toEqual(["首页", "关于回声", "登录 / 注册"]);
    expect(
      Array.from(header?.querySelectorAll<HTMLButtonElement>(".nav-disclosure__trigger") ?? []).map(
        (item) => item.textContent?.replace(/\s+/g, " ").trim(),
      ),
    ).toEqual(["发现 ⌄"]);
    expect(header?.textContent).not.toContain("项目蓝图");
    expect(header?.textContent).not.toContain("接口文档");
    expect(header?.textContent).not.toContain("我的信笺");
    expect(header?.textContent).not.toContain("管理后台");

    const discover = host.querySelector<HTMLButtonElement>("#nav-discover-button");
    expect(discover?.getAttribute("aria-expanded")).toBe("false");
    discover?.click();
    await nextTick();
    expect(discover?.getAttribute("aria-expanded")).toBe("true");
    expect(
      Array.from(host.querySelectorAll<HTMLAnchorElement>("#discover-menu a")).map((item) => [
        item.textContent?.replace(/\s+/g, " ").trim(),
        item.getAttribute("href"),
      ]),
    ).toEqual([
      ["回声池", "/echo-pool"],
      ["公开原声", "/origins"],
      ["等待回声", "/echo-pool?unanswered=1"],
      ["历史上的今天", "/echo-pool?today=1"],
    ]);
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await nextTick();
    expect(discover?.getAttribute("aria-expanded")).toBe("false");
    discover?.click();
    await nextTick();
    document.body.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
    await nextTick();
    expect(discover?.getAttribute("aria-expanded")).toBe("false");
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("登录后的个人菜单收纳我的内容入口，管理员入口单独显示，移动端菜单可开关", async () => {
    const mounted = await mountAt("/about", adminSession);
    const { host } = mounted;
    const topLinks = Array.from(
      host.querySelectorAll<HTMLAnchorElement>(".site-nav__primary > a"),
    ).map((item) => item.textContent?.trim());
    expect(topLinks).toEqual(["首页", "时间胶囊", "管理后台", "关于回声"]);
    expect(host.querySelectorAll(".site-nav__primary > a")).toHaveLength(4);
    expect(host.querySelector(".site-nav")?.textContent).not.toContain("接口文档");
    expect(host.querySelector(".site-nav")?.textContent).not.toContain("项目蓝图");
    expect(host.querySelector(".site-nav")?.textContent).not.toContain("登录 / 注册");
    const accountButton = host.querySelector<HTMLButtonElement>("#nav-account-button");
    expect(accountButton).not.toBeNull();
    expect(accountButton?.getAttribute("aria-label")).toContain("虚构管理员");
    accountButton?.click();
    await nextTick();
    expect(accountButton?.getAttribute("aria-expanded")).toBe("true");
    expect(
      Array.from(host.querySelectorAll<HTMLAnchorElement>("#account-menu a")).map((item) => [
        item.textContent?.trim(),
        item.getAttribute("href"),
      ]),
    ).toEqual([
      ["我的原声", "/me/origins"],
      ["我的回声", "/me/echoes"],
      ["我的授权", "/authorizations"],
      ["我的邀请", "/invitations"],
      ["个人资料", "/settings"],
    ]);
    expect(host.querySelector("#account-menu")?.textContent).toContain("虚构管理员");
    expect(host.querySelector("#account-menu")?.textContent).toContain("退出登录");
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await nextTick();
    expect(accountButton?.getAttribute("aria-expanded")).toBe("false");

    const mobileToggle = host.querySelector<HTMLButtonElement>("#nav-toggle");
    expect(mobileToggle?.getAttribute("aria-expanded")).toBe("false");
    mobileToggle?.click();
    await nextTick();
    expect(mobileToggle?.getAttribute("aria-expanded")).toBe("true");
    expect(host.querySelector("#primary-navigation")?.classList.contains("site-nav--open")).toBe(true);
    mobileToggle?.click();
    await nextTick();
    expect(mobileToggle?.getAttribute("aria-expanded")).toBe("false");
    expect(host.querySelector("#primary-navigation")?.classList.contains("site-nav--open")).toBe(false);
    mounted.app.unmount();
    mounted.host.remove();
  });
});
