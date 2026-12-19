import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type {
  ArchiveAuthorization,
  ArchiveEntry,
  ArchiveReview,
} from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const admin = {
  id: "admin-m3", email: "m3-admin@example.test", username: "m3_admin",
  display_name: "虚构治理管理员", role: "admin", timezone: "Asia/Shanghai",
  bio: null, is_active: true, created_at: "2026-12-19T08:00:00Z",
};
const entry: ArchiveEntry = {
  id: "entry-1", entry_code: "ARC-M3", collection_id: "collection-1",
  collection_title: "虚构 M3 漂流本", entry_type: "handwritten_note",
  author_display_name: "作者不详（虚构）", author_user_id: null,
  historical_date: { precision: "unknown", year: null, month: null, day: null },
  raw_text: "虚构原始文字", proofread_text: "虚构校对文字", notes: null,
  usage_scope: null, review_status: "pending", authorization_status: "missing",
  sources: [{ id: "s1", ordinal: 1, archive_page_id: "page-1", archive_page_code: "虚构页_001", region_file_id: null, region_ordinal: null, proofread_revision_id: "rev-1", proofread_version_no: 1 }],
  created_by: { display_name: admin.display_name, username: admin.username },
  created_at: "2026-12-19T10:00:00Z", updated_at: "2026-12-19T10:00:00Z",
};
const permissions = () => ({
  digital_save: false, internal_view: false, public_display: false,
  generate_origin: false, allow_echo: false, allow_recommendation: false,
  allow_download: false, external_ai: false,
});
function responseStub(payload: unknown, status = 200): Response {
  return { ok: status >= 200 && status < 300, status, json: vi.fn().mockResolvedValue(payload) } as unknown as Response;
}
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
function commonStubs(url: string, state: { entries: ArchiveEntry[]; pages?: unknown[]; reviews?: ArchiveReview[] }): Response | null {
  if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: admin, csrf_token: "csrf-m3" });
  if (url.includes("/api/v1/admin/archive/entries?limit=100&offset=0")) return responseStub({ items: state.entries, total: state.entries.length, limit: 100, offset: 0 });
  if (url.includes("/api/v1/admin/archive/pages?limit=100&offset=0")) return responseStub({ items: state.pages ?? [], total: (state.pages ?? []).length, limit: 100, offset: 0 });
  return null;
}

describe("M3 档案审核与授权登记视图", () => {
  it("审核页选择待审核条目：拒绝无说明被拦截，通过后 POST 审核决定并刷新历史", async () => {
    const state = { entries: [{ ...entry }], pages: [], reviews: [] as ArchiveReview[] };
    const bodies: Record<string, unknown>[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const common = commonStubs(url, state); if (common) return common;
      if (url.includes("/api/v1/admin/archive/reviews?limit=100&offset=0")) return responseStub({ items: state.reviews, total: state.reviews.length, limit: 100, offset: 0 });
      if (url.endsWith("/api/v1/admin/archive/reviews") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>; bodies.push(body);
        const review: ArchiveReview = { id: "review-1", target_type: "entry", target_id: "entry-1", decision: "approved", notes: "虚构：通过", reviewer: { display_name: admin.display_name, username: admin.username }, created_at: "2026-12-19T11:00:00Z" };
        state.reviews = [review]; state.entries = [{ ...entry, review_status: "approved" }];
        return responseStub(review, 201);
      }
      throw new Error(`unexpected ${url}`);
    }));
    const mounted = await mountAt("/admin/archive/reviews?target_type=entry&target_id=entry-1");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#review-decision")).not.toBeNull());
    const decision = host.querySelector<HTMLSelectElement>("#review-decision")!;
    decision.value = "rejected"; decision.dispatchEvent(new Event("change", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "记录审核决定")?.click();
    await nextTick();
    expect(host.querySelector(".form-message--error")?.textContent).toContain("拒绝或要求修改时必须填写审核说明");
    expect(bodies).toHaveLength(0);
    decision.value = "approved"; decision.dispatchEvent(new Event("change", { bubbles: true }));
    await nextTick();
    const notes = host.querySelector<HTMLTextAreaElement>("#review-notes")!;
    notes.value = "虚构：通过"; notes.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "记录审核决定")?.click();
    await vi.waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]).toEqual({ target_type: "entry", target_id: "entry-1", decision: "approved", notes: "虚构：通过" });
    await vi.waitFor(() => expect(host.querySelector(".archive-review-history")?.textContent).toContain("虚构：通过"));
    expect(host.textContent).toContain("审核决定已追加记录");
    mounted.app.unmount(); mounted.host.remove();
  });

  it("授权页显示 8 个独立权限，提交部分授权并撤回当前版本，请求携带权限/依据/原因", async () => {
    const state = { entries: [{ ...entry }], pages: [] as unknown[], records: [] as ArchiveAuthorization[] };
    const bodies: Record<string, unknown>[] = [];
    const putRecord = (record: ArchiveAuthorization) => { state.records = [record, ...state.records]; state.entries = [{ ...entry, authorization_status: record.status === "revoked" ? "revoked" : "granted" }]; };
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const common = commonStubs(url, state); if (common) return common;
      if (url.includes("/api/v1/admin/archive/authorizations?target_type=entry&target_id=entry-1&limit=100&offset=0")) {
        return responseStub({ items: state.records, total: state.records.length, limit: 100, offset: 0 });
      }
      if (url.endsWith("/api/v1/admin/archive/authorizations") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>; bodies.push(body);
        const record: ArchiveAuthorization = { id: "auth-1", target_type: "entry", target_id: "entry-1", version_no: 1, status: "partially_granted", permissions: { ...permissions(), digital_save: true, internal_view: true }, basis_text: "虚构：只允许保存与内部查看", basis_reference: "虚构-REF-01", expires_at: null, recorded_by: { display_name: admin.display_name, username: admin.username }, created_at: "2026-12-19T11:00:00Z", revoked_at: null, revoked_by: null, revocation_reason: null };
        putRecord(record); return responseStub(record, 201);
      }
      if (url.endsWith("/api/v1/admin/archive/authorizations/auth-1/revoke") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>; bodies.push(body);
        const record: ArchiveAuthorization = { ...state.records[0], id: "auth-2", version_no: 2, status: "revoked", revoked_at: "2026-12-19T12:00:00Z", revoked_by: { display_name: admin.display_name, username: admin.username }, revocation_reason: String(body.reason), created_at: "2026-12-19T12:00:00Z" };
        putRecord(record); return responseStub(record, 201);
      }
      throw new Error(`unexpected ${url} ${init?.method ?? ""}`);
    }));
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const mounted = await mountAt("/admin/archive/authorizations?target_type=entry&target_id=entry-1");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelectorAll(".archive-auth-permission input[type=checkbox]")).toHaveLength(8));
    const boxes = Array.from(host.querySelectorAll<HTMLInputElement>(".archive-auth-permission input[type=checkbox]"));
    boxes[0].click(); boxes[1].click();
    const basis = host.querySelector<HTMLTextAreaElement>("#auth-basis")!;
    basis.value = "虚构：只允许保存与内部查看"; basis.dispatchEvent(new Event("input", { bubbles: true }));
    const ref = host.querySelector<HTMLInputElement>("#auth-reference")!;
    ref.value = "虚构-REF-01"; ref.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    expect(host.textContent).toContain("已勾选 2 / 8 项");
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "登记授权状态")?.click();
    await vi.waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]).toMatchObject({ target_type: "entry", target_id: "entry-1", outcome: "granted", basis_text: "虚构：只允许保存与内部查看", basis_reference: "虚构-REF-01", expires_at: null });
    expect(bodies[0].permissions).toEqual({ ...permissions(), digital_save: true, internal_view: true });
    await vi.waitFor(() => expect(host.textContent).toContain("授权登记已保存为新版本"));
    expect(host.textContent).toContain("部分授权");
    expect(host.querySelector(".archive-auth-record")?.textContent).toContain("数字化保存");
    expect(host.querySelector(".archive-auth-record")?.textContent).toContain("虚构-REF-01");
    const reason = host.querySelector<HTMLTextAreaElement>("#auth-revoke-reason")!;
    reason.value = "虚构：权利人撤回"; reason.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.includes("撤回第 1 版授权"))?.click();
    await vi.waitFor(() => expect(bodies).toHaveLength(2));
    expect(bodies[1]).toEqual({ reason: "虚构：权利人撤回" });
    await vi.waitFor(() => expect(host.textContent).toContain("授权已撤回"));
    expect(host.querySelector(".archive-auth-record")?.textContent).toContain("已撤回");
    expect(host.querySelector(".archive-auth-record")?.textContent).toContain("虚构：权利人撤回");
    mounted.app.unmount(); mounted.host.remove();
  });
});
