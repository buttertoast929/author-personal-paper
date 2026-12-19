import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type { Echo } from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const session = {
  user: {
    id: "capsule-reader",
    email: "capsule-reader@example.test",
    username: "capsule_reader",
    display_name: "虚构胶囊用户",
    role: "user",
    timezone: "Asia/Shanghai",
    bio: null,
    is_active: true,
    created_at: "2026-12-18T08:00:00Z",
  },
  csrf_token: "csrf-capsules",
};
const DAY = 86400000;
const HOUR = 3600000;
const now = Date.now();

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

function makeCapsule(
  id: string,
  body: string,
  options: {
    created?: number;
    publish?: number;
    publishedAt?: string | null;
    moderation?: "approved" | "pending";
    lifecycle?: "active" | "archived";
  } = {},
): Echo {
  const created = new Date(options.created ?? now - DAY).toISOString();
  const publish = new Date(options.publish ?? now + 3 * DAY).toISOString();
  return {
    id,
    origin_id: "origin-capsule",
    parent_echo_id: null,
    body,
    is_anonymous: false,
    author: { display_name: "虚构胶囊用户", username: "capsule_reader" },
    depth: 0,
    created_at: created,
    publish_at: publish,
    published_at: options.publishedAt ?? null,
    is_mine: true,
    can_manage: true,
    is_due: new Date(publish).getTime() <= now,
    management: {
      lifecycle_status: options.lifecycle ?? "active",
      moderation_status: options.moderation ?? "approved",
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

async function mountCapsules(items: Echo[]): Promise<Mounted> {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
      if (url.includes("/api/v1/echoes/mine?")) {
        return responseStub({ items, total: items.length, limit: 50, offset: 0 });
      }
      throw new Error(`unexpected ${url}`);
    }),
  );
  const pinia = createPinia();
  setActivePinia(pinia);
  const router = createRouter({ history: createMemoryHistory(), routes });
  installAuthGuard(router);
  await router.push("/capsules");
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
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("我的时间胶囊 H1-C", () => {
  it("自然中文说明作者预览与公开条件，显示标题提示、距离开启天数、明确时区和当前状态", async () => {
    const future = makeCapsule("capsule-future", "写给三年后的自己\n这是一段还没有到开启时间的虚构文字。", {
      publish: now + 3 * DAY,
    });
    const duePending = makeCapsule("capsule-pending", "时间到了，但还在等待审核", {
      created: now - 5 * DAY,
      publish: now - HOUR,
      moderation: "pending",
    });
    const published = makeCapsule("capsule-published", "已经真正公开的一封回信", {
      created: now - 5 * DAY,
      publish: now - DAY,
      publishedAt: new Date(now - 2 * HOUR).toISOString(),
    });
    const mounted = await mountCapsules([future, duePending, published]);
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelectorAll(".capsule-card")).toHaveLength(3));
    expect(host.textContent).toContain("写给三年后的自己");
    expect(host.textContent).toContain("预计开启日期");
    expect(host.textContent).toContain("距离开启还有 3 天");
    expect(host.textContent).toContain("（北京时间）");
    expect(host.textContent).toContain("尚未开启");
    expect(host.textContent).toContain("你现在看到的是自己的作者预览");
    expect(host.textContent).toContain("已到时间 · 等待审核");
    expect(host.textContent).toContain("审核通过前不会公开给其他用户");
    expect(host.textContent).toContain("已经公开");
    expect(host.textContent).toContain("真正公开");
    expect(host.textContent).toContain("实际公开时间");
    expect(host.textContent).toContain("作者预览");
    expect(host.textContent).toContain("尚未公开");
    for (const technicalText of ["UTC", "后端", "数据库", "关系树"]) {
      expect(host.textContent).not.toContain(technicalText);
    }
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("按约定时间筛选全部/尚未开启/已经开启，不把“已经开启”误当作“已经公开”", async () => {
    const future = makeCapsule("capsule-future", "尚未开启的信", { publish: now + 3 * DAY });
    const duePending = makeCapsule("capsule-pending", "已到时间等待审核的信", {
      created: now - 5 * DAY,
      publish: now - HOUR,
      moderation: "pending",
    });
    const published = makeCapsule("capsule-published", "已经公开的回信", {
      created: now - 5 * DAY,
      publish: now - DAY,
      publishedAt: new Date(now - 2 * HOUR).toISOString(),
    });
    const mounted = await mountCapsules([future, duePending, published]);
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelectorAll(".capsule-card")).toHaveLength(3));
    const button = (label: string) =>
      Array.from(host.querySelectorAll<HTMLButtonElement>("button.capsule-filter")).find((item) =>
        item.textContent?.trim().startsWith(label),
      );

    expect(button("全部")?.getAttribute("aria-pressed")).toBe("true");
    button("尚未开启")?.click();
    await nextTick();
    expect(host.querySelectorAll(".capsule-card")).toHaveLength(1);
    expect(host.textContent).toContain("尚未开启的信");
    expect(host.textContent).not.toContain("已到时间等待审核的信");
    expect(button("尚未开启")?.getAttribute("aria-pressed")).toBe("true");

    button("已经开启")?.click();
    await nextTick();
    expect(host.querySelectorAll(".capsule-card")).toHaveLength(2);
    expect(host.textContent).toContain("已到时间 · 等待审核");
    expect(host.textContent).toContain("已经公开");
    expect(host.textContent).toContain("只表示约定的时间已到，不代表内容已经公开");
    expect(button("已经开启")?.getAttribute("aria-pressed")).toBe("true");

    button("全部")?.click();
    await nextTick();
    expect(host.querySelectorAll(".capsule-card")).toHaveLength(3);
    mounted.app.unmount();
    mounted.host.remove();
  });
});
