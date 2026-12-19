import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type { Echo, Invitation, OriginDetail } from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const session = {
  user: {
    id: "inviter-1",
    email: "inviter@example.test",
    username: "user_inviter",
    display_name: "虚构邀请者",
    role: "user",
    timezone: "Asia/Shanghai",
    bio: null,
    is_active: true,
    created_at: "2026-12-19T10:00:00Z",
  },
  csrf_token: "csrf-invite",
};

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
    text: vi.fn().mockResolvedValue(JSON.stringify(payload)),
  } as unknown as Response;
}

const selectedOrigin: OriginDetail = {
  id: "origin-selected-1",
  title: "写给被邀请者的虚构原声",
  excerpt: "虚构摘要",
  body: "虚构正文",
  source_type: "user_text",
  is_anonymous: false,
  author: { display_name: "虚构邀请者", username: "user_inviter" },
  content_time: { precision: "unknown", year: null, month: null, day: null },
  publish_at: null,
  published_at: null,
  created_at: "2026-12-19T10:00:00Z",
  echo_count: 0,
  tags: [],
  digitized_at: null,
  is_owner: true,
  can_manage: true,
  management: {
    lifecycle_status: "active",
    moderation_status: "pending",
    authorization_status: "missing",
    visibility: "selected",
    is_anonymous: false,
    content_time_precision: "unknown",
    members: [],
  },
};

const selectedEcho: Echo = {
  id: "echo-selected-1",
  origin_id: "origin-1",
  parent_echo_id: null,
  body: "指定成员可见的虚构回声",
  is_anonymous: false,
  author: { display_name: "虚构邀请者", username: "user_inviter" },
  depth: 0,
  created_at: "2026-12-19T10:00:00Z",
  publish_at: "2026-12-19T10:00:00Z",
  published_at: null,
  is_mine: true,
  can_manage: true,
  is_due: true,
  management: {
    lifecycle_status: "active",
    moderation_status: "pending",
    visibility: "selected",
    is_anonymous: false,
    members: [],
  },
  children: [],
};

const pendingInvitation: Invitation = {
  id: "11111111-1111-4111-8111-111111111111",
  resource_type: "origin",
  resource_id: "origin-selected-1",
  origin_id: "origin-selected-1",
  echo_id: null,
  resource_title: "写给被邀请者的虚构原声",
  status: "pending",
  permission: "view",
  max_uses: 1,
  accepted_count: 0,
  created_at: "2026-12-19T10:00:00Z",
  expires_at: "2026-12-22T10:00:00Z",
  accepted_at: null,
  revoked_at: null,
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
  vi.restoreAllMocks();
  document.body.innerHTML = "";
});

describe("成员邀请界面", () => {
  it("管理页列出邀请，可创建并复制一次性链接，也可撤销待接受邀请", async () => {
    let invitations: Invitation[] = [{ ...pendingInvitation }];
    let createBody: Record<string, unknown> | null = null;
    let revoked = false;
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(window.navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });
    vi.stubGlobal("confirm", vi.fn(() => true));

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? "GET";
        if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
        if (url.includes("/api/v1/origins/mine?")) {
          return responseStub({ items: [selectedOrigin], total: 1, limit: 100, offset: 0 });
        }
        if (url.includes("/api/v1/echoes/mine?")) {
          return responseStub({ items: [selectedEcho], total: 1, limit: 50, offset: 0 });
        }
        if (url.includes("/api/v1/invitations/mine?")) {
          return responseStub({ items: invitations, total: invitations.length, limit: 50, offset: 0 });
        }
        if (url.endsWith("/api/v1/invitations") && method === "POST") {
          createBody = JSON.parse(String(init?.body)) as Record<string, unknown>;
          return responseStub(
            {
              ...pendingInvitation,
              invite_code: "Fictional_Create_Code_000000000000000000000000000",
              invite_path: "/invitations/accept#code=Fictional_Create_Code_000000000000000000000000000",
            },
            201,
          );
        }
        if (url.endsWith(`/api/v1/invitations/${pendingInvitation.id}/revoke`) && method === "POST") {
          revoked = true;
          invitations = [{ ...pendingInvitation, status: "revoked", revoked_at: "2026-12-19T10:01:00Z" }];
          return responseStub(invitations[0]);
        }
        throw new Error(`unexpected ${method} ${url}`);
      }),
    );

    const mounted = await mountAt("/invitations");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.textContent).toContain("邀请记录"));
    expect(host.textContent).toContain("待接受");
    const select = host.querySelector<HTMLSelectElement>("#invitation-resource");
    expect(select).not.toBeNull();
    expect(select?.options.length).toBe(3);

    host.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(createBody).not.toBeNull());
    expect(createBody).toEqual({ resource_type: "origin", resource_id: "origin-selected-1" });
    await vi.waitFor(() => expect(host.textContent).toContain("邀请已创建，链接只显示这一次"));
    const link = host.querySelector<HTMLInputElement>("#invitation-created-link");
    expect(link?.value).toBe(
      `${window.location.origin}/invitations/accept#code=Fictional_Create_Code_000000000000000000000000000`,
    );
    const copyButton = Array.from(host.querySelectorAll("button")).find((button) =>
      button.textContent?.includes("复制邀请链接"),
    );
    copyButton?.click();
    await vi.waitFor(() => expect(writeText).toHaveBeenCalledWith(link?.value));
    await vi.waitFor(() => expect(host.textContent).toContain("邀请链接已复制"));

    const revokeButton = Array.from(host.querySelectorAll("button")).find((button) =>
      button.textContent?.includes("撤销邀请"),
    );
    revokeButton?.click();
    await vi.waitFor(() => expect(revoked).toBe(true));
    await vi.waitFor(() => expect(host.textContent).toContain("已撤销"));
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("接受页自动读取链接 hash 邀请码，确认后发送到接受接口并显示内容入口", async () => {
    const code = "Fictional_Accept_Code_0000000000000000000000000000";
    let acceptBody: Record<string, unknown> | null = null;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub(session);
        if (url.endsWith("/api/v1/invitations/accept") && init?.method === "POST") {
          acceptBody = JSON.parse(String(init.body)) as Record<string, unknown>;
          return responseStub({
            status: "accepted",
            resource_type: "origin",
            resource_id: "origin-selected-1",
            origin_id: "origin-selected-1",
            echo_id: null,
            message: "已加入，可在对应内容页查看。",
          });
        }
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt(`/invitations/accept#code=${code}`);
    const { host } = mounted;
    const input = await vi.waitFor(() => {
      const field = host.querySelector<HTMLInputElement>("#invitation-code");
      expect(field?.value).toBe(code);
      return field;
    });
    expect(input).not.toBeNull();
    expect(host.textContent).toContain("接受成员邀请");
    host.querySelector("form")?.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(acceptBody).not.toBeNull());
    expect(acceptBody).toEqual({ code });
    await vi.waitFor(() => expect(host.textContent).toContain("已加入"));
    expect(host.textContent).toContain("打开对应内容");
    mounted.app.unmount();
    mounted.host.remove();
  });
});
