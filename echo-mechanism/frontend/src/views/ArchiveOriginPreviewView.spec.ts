import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type {
  ArchiveEntry,
  ArchiveEntryOriginLink,
  ArchiveOriginPreview,
} from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const admin = { id: "admin-m4", email: "m4-admin@example.test", username: "m4_admin", display_name: "虚构原声管理员", role: "admin", timezone: "Asia/Shanghai", bio: null, is_active: true, created_at: "2026-12-19T08:00:00Z" };
const entry: ArchiveEntry = {
  id: "entry-1", entry_code: "ARC-M4", collection_id: "collection-1", collection_title: "虚构 M4 漂流本",
  entry_type: "letter", author_display_name: "作者不详（虚构）", author_user_id: null,
  historical_date: { precision: "year", year: 1952, month: null, day: null }, raw_text: "虚构原始", proofread_text: "虚构校对正文\n第二行", notes: null, usage_scope: null,
  review_status: "approved", authorization_status: "granted",
  sources: [{ id: "s1", ordinal: 1, archive_page_id: "page-1", archive_page_code: "虚构页_001", region_file_id: "region-1", region_ordinal: 1, proofread_revision_id: "rev-1", proofread_version_no: 1 }],
  created_by: { display_name: admin.display_name, username: admin.username }, created_at: "2026-12-19T10:00:00Z", updated_at: "2026-12-19T10:00:00Z",
};
const preview: ArchiveOriginPreview = {
  entry_id: "entry-1", linked: null, eligible: true, blockers: [], warnings: [],
  default_title: "ARC-M4 · 作者不详（虚构）", default_body: entry.proofread_text, default_is_anonymous: true,
  review_status: "approved",
  authorization: { id: "auth-1", target_type: "entry", target_id: "entry-1", version_no: 2, status: "partially_granted", permissions: { digital_save: false, internal_view: false, public_display: false, generate_origin: true, allow_echo: false, allow_recommendation: false, allow_download: false, external_ai: false }, basis_text: "虚构：允许生成原声草稿", basis_reference: "M4-REF", expires_at: null, recorded_by: { display_name: admin.display_name, username: admin.username }, created_at: "2026-12-19T11:00:00Z", revoked_at: null, revoked_by: null, revocation_reason: null },
};
const link: ArchiveEntryOriginLink = {
  id: "link-1", entry_id: "entry-1", entry_code: "ARC-M4", origin_id: "origin-1", origin_title: "虚构生成原声", origin_is_anonymous: true, origin_visibility: "private", origin_moderation_status: "pending", origin_authorization_status: "missing", relation_type: "generated", authorization_id: "auth-1", authorization_version_no: 2, linked_by: { display_name: admin.display_name, username: admin.username }, created_at: "2026-12-19T12:00:00Z",
  provenance_snapshot: { entry_code: "ARC-M4", collection_title: "虚构 M4 漂流本", sources: [{ ordinal: 1, archive_page_code: "虚构页_001", region_ordinal: 1, proofread_version_no: 1 }], authorization: { version_no: 2, status: "partially_granted", basis_text: "虚构：允许生成原声草稿", basis_reference: "M4-REF", permissions: { generate_origin: true } } },
};
function responseStub(payload: unknown, status = 200): Response { return { ok: status >= 200 && status < 300, status, json: vi.fn().mockResolvedValue(payload) } as unknown as Response; }
interface Mounted { host: HTMLElement; router: Router; app: VueApp<Element> }
async function mountAt(path: string): Promise<Mounted> {
  const pinia = createPinia(); setActivePinia(pinia);
  const router = createRouter({ history: createMemoryHistory(), routes });
  installAuthGuard(router); await router.push(path); await router.isReady();
  const host = document.createElement("div"); document.body.appendChild(host);
  const app = createApp(App); app.use(pinia); app.use(router); app.mount(host);
  await new Promise((resolve) => window.setTimeout(resolve, 0)); await nextTick();
  await new Promise((resolve) => window.setTimeout(resolve, 0)); await nextTick();
  return { host, router, app };
}
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); document.body.innerHTML = ""; });
function baseFetch(url: string): Response | null {
  if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: admin, csrf_token: "csrf-m4" });
  if (url.endsWith("/api/v1/admin/archive/entries/entry-1")) return responseStub(entry);
  if (url.endsWith("/api/v1/admin/archive/entries/entry-1/origin-preview")) return responseStub(preview);
  if (url.includes("/api/v1/admin/archive/origin-candidates?limit=100&offset=0")) return responseStub({ items: [{ id: "origin-existing", title: "已有虚构原声", is_anonymous: false, visibility: "private", moderation_status: "pending", authorization_status: "missing", linked_to_entry: false, created_at: "2026-12-19T09:00:00Z" }], total: 1, limit: 100, offset: 0 });
  return null;
}

describe("M4 原声生成预览视图", () => {
  it("显示来源、授权、正文预览；可生成私有原声草稿并展示关联快照", async () => {
    const bodies: Record<string, unknown>[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input); const common = baseFetch(url); if (common) return common;
      if (url.endsWith("/api/v1/admin/archive/entries/entry-1/generate-origin") && init?.method === "POST") {
        bodies.push(JSON.parse(String(init.body)) as Record<string, unknown>);
        return responseStub(link, 201);
      }
      throw new Error(`unexpected ${url}`);
    }));
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const mounted = await mountAt("/admin/archive/entries/entry-1/origin");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#origin-title")).not.toBeNull());
    expect(host.textContent).toContain("ARC-M4 · 书信");
    expect(host.textContent).toContain("虚构校对正文\n第二行");
    expect(host.textContent).toContain("虚构：允许生成原声草稿");
    expect(host.textContent).toContain("可以生成私有原声草稿");
    const title = host.querySelector<HTMLInputElement>("#origin-title")!;
    title.value = "虚构生成原声"; title.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.includes("生成私有原声草稿") && button.getAttribute("type") === "submit")?.click();
    await vi.waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]).toEqual({ title: "虚构生成原声", is_anonymous: true });
    await vi.waitFor(() => expect(host.textContent).toContain("已生成私有的待审核原声草稿"));
    expect(host.textContent).toContain("已经关联原声");
    expect(host.querySelector(".archive-origin-linked-card")?.textContent).toContain("虚构生成原声");
    expect(host.querySelector(".archive-origin-linked-card")?.textContent).toContain("校对第 1 版");
    expect(host.querySelector<HTMLAnchorElement>(".archive-origin-linked-card a")?.getAttribute("href")).toContain("/origins/origin-1");
    mounted.app.unmount(); mounted.host.remove();
  });

  it("关联已有原声只发送 origin_id，不生成新原声", async () => {
    const bodies: Record<string, unknown>[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input); const common = baseFetch(url); if (common) return common;
      if (url.endsWith("/api/v1/admin/archive/entries/entry-1/link-origin") && init?.method === "POST") {
        bodies.push(JSON.parse(String(init.body)) as Record<string, unknown>);
        return responseStub({ ...link, origin_id: "origin-existing", origin_title: "已有虚构原声", relation_type: "linked" }, 201);
      }
      throw new Error(`unexpected ${url}`);
    }));
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const mounted = await mountAt("/admin/archive/entries/entry-1/origin");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#origin-candidate")).not.toBeNull());
    expect(host.querySelector<HTMLSelectElement>("#origin-candidate")?.value).toBe("origin-existing");
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "关联已有原声")?.click();
    await vi.waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]).toEqual({ origin_id: "origin-existing" });
    await vi.waitFor(() => expect(host.textContent).toContain("已关联已有原声并保存来源与授权快照"));
    expect(host.querySelector(".archive-origin-linked-card")?.textContent).toContain("已有虚构原声");
    expect(host.querySelector(".archive-origin-linked-card")?.textContent).toContain("关联已有原声");
    mounted.app.unmount(); mounted.host.remove();
  });

  it("原声自身 coarse granted 不显示成档案全部 8 项授权（Alpha-L01 回归）", async () => {
    const linkedWithOriginGrant: ArchiveEntryOriginLink = {
      ...link,
      origin_authorization_status: "granted",
      origin_moderation_status: "approved",
      origin_visibility: "public",
    };
    const partialPreview: ArchiveOriginPreview = {
      ...preview,
      linked: linkedWithOriginGrant,
      eligible: false,
      authorization: {
        ...preview.authorization!,
        status: "partially_granted",
        permissions: {
          digital_save: false,
          internal_view: false,
          public_display: true,
          generate_origin: true,
          allow_echo: false,
          allow_recommendation: false,
          allow_download: false,
          external_ai: false,
        },
      },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/admin/archive/entries/entry-1/origin-preview")) return responseStub(partialPreview);
      const common = baseFetch(url);
      if (common) return common;
      throw new Error(`unexpected ${url} ${init?.method ?? ""}`);
    }));
    const mounted = await mountAt("/admin/archive/entries/entry-1/origin");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector(".archive-origin-linked-card")).not.toBeNull());
    const linkedText = host.querySelector(".archive-origin-linked-card")?.textContent ?? "";
    expect(linkedText).toContain("原声授权：已登记原声授权，具体范围请查看原声详情");
    expect(linkedText).not.toContain("全部 8 项");
    expect(host.textContent).toContain("档案授权：部分授权（2/8 项）");
    expect(host.textContent).toContain("原声自身授权与档案 8 项授权分别判断");
    mounted.app.unmount(); mounted.host.remove();
  });

  it("档案授权撤回后关联卡明确档案公开闸门未满足，不把原声字段当成当前实际公开", async () => {
    const revokedPreview: ArchiveOriginPreview = {
      ...preview,
      linked: {
        ...link,
        origin_visibility: "public",
        origin_moderation_status: "approved",
        origin_authorization_status: "granted",
      },
      eligible: false,
      authorization: {
        ...preview.authorization!,
        status: "revoked",
      },
    };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/admin/archive/entries/entry-1/origin-preview")) return responseStub(revokedPreview);
      const common = baseFetch(url);
      if (common) return common;
      throw new Error(`unexpected ${url}`);
    }));
    const mounted = await mountAt("/admin/archive/entries/entry-1/origin");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector(".archive-origin-linked-card")).not.toBeNull());
    const linkedText = host.querySelector(".archive-origin-linked-card")?.textContent ?? "";
    expect(linkedText).toContain("当前档案公开闸门：未满足（不会公开展示）");
    expect(linkedText).toContain("上方三项是原声自身记录字段，不等于经档案闸门后的当前实际公开");
    expect(linkedText).toContain("具体范围请查看原声详情");
    expect(linkedText).not.toContain("全部 8 项");
    mounted.app.unmount(); mounted.host.remove();
  });
});
