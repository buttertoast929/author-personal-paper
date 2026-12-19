import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type {
  ArchiveCollection,
  ArchiveCollectionDetail,
  ArchiveEntry,
  ArchivePageDetail,
  ArchiveProofreadingWorkspace,
} from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const admin = {
  id: "admin-m2",
  email: "m2-admin@example.test",
  username: "m2_admin",
  display_name: "虚构整理管理员",
  role: "admin",
  timezone: "Asia/Shanghai",
  bio: null,
  is_active: true,
  created_at: "2026-12-19T08:00:00Z",
};
const collection: ArchiveCollection = {
  id: "collection-1",
  title: "虚构秋日漂流本",
  description: "用于自动测试的虚构漂流本",
  created_by: { display_name: admin.display_name, username: admin.username },
  created_at: "2026-12-19T09:00:00Z",
  updated_at: "2026-12-19T10:00:00Z",
  page_count: 2,
  entry_count: 0,
};
const files = [
  {
    id: "region-1",
    role: "region",
    ordinal: 1,
    display_name: "regions/page1-r1.png",
    media_type: "image/png",
    size_bytes: 10,
    sha256: "a".repeat(64),
    box: { x: 1, y: 2, width: 30, height: 40 },
  },
  {
    id: "region-2",
    role: "region",
    ordinal: 2,
    display_name: "regions/page1-r2.png",
    media_type: "image/png",
    size_bytes: 11,
    sha256: "b".repeat(64),
    box: { x: 35, y: 2, width: 30, height: 40 },
  },
] as ArchiveCollectionDetail["pages"][number]["files"];
function page(id: string, code: string): ArchiveCollectionDetail["pages"][number] {
  return {
    id,
    source_id: "source-1",
    page_id: code,
    source_file: `${code}.png`,
    processed_file: `pages/${code}.png`,
    page_type: "text",
    classification_confidence: 0.5,
    region_source: "manual",
    region_count: 1,
    historical_date: { precision: "unknown", year: null, month: null, day: null },
    proofread_status: "done",
    review_status: "pending",
    authorization_status: "missing",
    visibility: "private",
    upstream_ocr_status: null,
    upstream_manual_review_status: null,
    upstream_authorization_status: null,
    upstream_auth_label: null,
    created_at: "2026-12-19T09:00:00Z",
    files: id === "page-1" ? files : [{ ...files[0], id: "region-3", ordinal: 1 }],
  };
}
const detail: ArchiveCollectionDetail = {
  ...collection,
  pages: [page("page-1", "虚构页_001"), page("page-2", "虚构页_002")],
  entries: [],
};
function makeEntry(overrides: Partial<ArchiveEntry> = {}): ArchiveEntry {
  return {
    id: "entry-1",
    entry_code: "ARC-TEST0001",
    collection_id: collection.id,
    collection_title: collection.title,
    entry_type: "handwritten_note",
    author_display_name: "作者不详",
    author_user_id: null,
    historical_date: { precision: "unknown", year: null, month: null, day: null },
    raw_text: "虚构原始文字",
    proofread_text: "虚构校对文字\n第二行",
    notes: null,
    usage_scope: null,
    review_status: "pending",
    authorization_status: "missing",
    sources: [
      {
        id: "source-row-1",
        ordinal: 1,
        archive_page_id: "page-1",
        archive_page_code: "虚构页_001",
        region_file_id: "region-1",
        region_ordinal: 1,
        proofread_revision_id: "rev-1",
        proofread_version_no: 1,
      },
    ],
    created_by: { display_name: admin.display_name, username: admin.username },
    created_at: "2026-12-19T10:00:00Z",
    updated_at: "2026-12-19T10:00:00Z",
    ...overrides,
  };
}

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
const baseStubs = (url: string): Response | null => {
  if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: admin, csrf_token: "csrf-m2" });
  if (url.endsWith("/api/v1/admin/overview")) return responseStub({ users: [admin] });
  if (url.includes("/api/v1/admin/archive/collections?limit=100&offset=0")) {
    return responseStub({ items: [collection], total: 1, limit: 100, offset: 0 });
  }
  if (url.endsWith("/api/v1/admin/archive/collections/collection-1")) return responseStub(detail);
  if (url.includes("/api/v1/admin/archive/entries?limit=100&offset=0")) {
    return responseStub({ items: [], total: 0, limit: 100, offset: 0 });
  }
  if (url.includes("/api/v1/admin/archive/pages?limit=100&offset=0")) {
    return responseStub({ items: [], total: 0, limit: 100, offset: 0 });
  }
  return null;
};

describe("M2 档案工作台视图", () => {
  it("新建条目可同时选择同页多个分区和跨页来源，并提交真实来源列表", async () => {
    const bodies: Record<string, unknown>[] = [];
    const created = makeEntry({
      entry_code: "ARC-CREATED",
      author_display_name: "作者不详",
      entry_type: "letter",
      historical_date: { precision: "year", year: 1952, month: null, day: null },
      sources: [
        { ...makeEntry().sources[0] },
        { ...makeEntry().sources[0], id: "source-row-2", ordinal: 2, region_file_id: "region-2", region_ordinal: 2 },
        { ...makeEntry().sources[0], id: "source-row-3", ordinal: 3, archive_page_id: "page-2", archive_page_code: "虚构页_002", region_file_id: null, region_ordinal: null },
      ],
      raw_text: "自动拼接触发前的占位",
      proofread_text: "自动拼接触发前的占位",
    });
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const base = baseStubs(url); if (base) return base;
      if (url.endsWith("/api/v1/admin/archive/entries") && init?.method === "POST") {
        bodies.push(JSON.parse(String(init.body)) as Record<string, unknown>);
        expect(init.headers).toMatchObject({ "X-CSRF-Token": "csrf-m2" });
        return responseStub(created, 201);
      }
      throw new Error(`unexpected ${url}`);
    }));
    const mounted = await mountAt("/admin/archive/entries/new?collection_id=collection-1");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelectorAll(".archive-source-page")).toHaveLength(2));
    const pageFields = Array.from(host.querySelectorAll<HTMLFieldSetElement>(".archive-source-page"));
    // 页 1：整页 / 分区#1 / 分区#2；选择两个分区。
    const page1Boxes = Array.from(pageFields[0].querySelectorAll<HTMLInputElement>("input[type=checkbox]"));
    expect(page1Boxes).toHaveLength(3);
    page1Boxes[1].click(); page1Boxes[2].click();
    // 页 2：整页 / 分区#1；选择整页。
    const page2Boxes = Array.from(pageFields[1].querySelectorAll<HTMLInputElement>("input[type=checkbox]"));
    page2Boxes[0].click();
    await nextTick();
    expect(host.textContent).toContain("已选择 3 个来源记录");
    const authorInput = host.querySelector<HTMLInputElement>("#entry-author")!;
    authorInput.value = "作者不详"; authorInput.dispatchEvent(new Event("input", { bubbles: true }));
    const typeSelect = host.querySelector<HTMLSelectElement>("#entry-type")!;
    typeSelect.value = "letter"; typeSelect.dispatchEvent(new Event("change", { bubbles: true }));
    const precisionSelect = host.querySelector<HTMLSelectElement>("#entry-precision")!;
    precisionSelect.value = "year"; precisionSelect.dispatchEvent(new Event("change", { bubbles: true }));
    await nextTick();
    const yearInput = host.querySelector<HTMLInputElement>("#entry-year")!;
    yearInput.value = "1952"; yearInput.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "创建内容条目")?.click();
    await vi.waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]).toMatchObject({
      collection_id: "collection-1",
      entry_type: "letter",
      author_display_name: "作者不详",
      author_user_id: null,
      entry_code: null,
      historical_date: { precision: "year", year: 1952, month: null, day: null },
      raw_text: null,
      proofread_text: null,
    });
    expect(bodies[0].sources).toEqual([
      { archive_page_id: "page-1", region_file_id: "region-1" },
      { archive_page_id: "page-1", region_file_id: "region-2" },
      { archive_page_id: "page-2", region_file_id: null },
    ]);
    await vi.waitFor(() => expect(host.textContent).toContain("内容条目已创建"));
    expect(mounted.router.currentRoute.value.name).toBe("archive-entry-edit");
    expect(host.querySelector<HTMLInputElement>("#entry-code")?.value).toBe("ARC-CREATED");
    mounted.app.unmount(); mounted.host.remove();
  });

  it("编辑条目保留已采用的校对版本并 PATCH 新来源/文字，不改变编号", async () => {
    const original = makeEntry({ notes: "旧说明" });
    const bodies: Record<string, unknown>[] = [];
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const base = baseStubs(url); if (base) return base;
      if (url.endsWith("/api/v1/admin/archive/entries/entry-1") && (!init?.method || init.method === "GET")) return responseStub(original);
      if (url.endsWith("/api/v1/admin/archive/entries/entry-1") && init?.method === "PATCH") {
        bodies.push(JSON.parse(String(init.body)) as Record<string, unknown>);
        return responseStub(makeEntry({ author_display_name: "作者不详（已改）", notes: "新说明", review_status: "pending" }));
      }
      throw new Error(`unexpected ${url}`);
    }));
    const mounted = await mountAt("/admin/archive/entries/entry-1/edit");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#entry-author")).not.toBeNull());
    expect(host.querySelector<HTMLInputElement>("#entry-code")?.value).toBe("ARC-TEST0001");
    expect(host.querySelector<HTMLInputElement>("#entry-code")?.disabled).toBe(true);
    const authorInput = host.querySelector<HTMLInputElement>("#entry-author")!;
    authorInput.value = "作者不详（已改）"; authorInput.dispatchEvent(new Event("input", { bubbles: true }));
    const notes = host.querySelector<HTMLTextAreaElement>("#entry-notes")!;
    notes.value = "新说明"; notes.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "保存条目与来源")?.click();
    await vi.waitFor(() => expect(bodies).toHaveLength(1));
    expect(bodies[0]).toMatchObject({
      entry_type: "handwritten_note",
      author_display_name: "作者不详（已改）",
      author_user_id: null,
      raw_text: "虚构原始文字",
      proofread_text: "虚构校对文字\n第二行",
      notes: "新说明",
      sources: [{ archive_page_id: "page-1", region_file_id: "region-1", proofread_revision_id: "rev-1" }],
    });
    expect(bodies[0]).not.toHaveProperty("entry_code");
    expect(bodies[0]).not.toHaveProperty("collection_id");
    await vi.waitFor(() => expect(host.textContent).toContain("条目与来源已保存"));
    mounted.app.unmount(); mounted.host.remove();
  });

  it("页面浏览器显示受保护图片/分区/只读OCR/当前正式版并可切换页面", async () => {
    const basePage = detail.pages[0];
    const workspace: ArchiveProofreadingWorkspace = {
      page: { ...(basePage as unknown as ArchivePageDetail), manifest_name: "虚构 manifest", manifest_sha256: "c".repeat(64), classification_features: null, preprocess: null, ocr_raw: { kind: "ocr_raw", text: "虚构 OCR 原文\n第二行", blocks: null, engine: "fictional", external_status: null, upstream_updated_at: null, created_at: "2026-12-19T09:00:00Z" }, proofread: { kind: "manual_proofread", text: "当前正式校对文字", blocks: null, engine: "manual_workspace", external_status: null, upstream_updated_at: null, created_at: "2026-12-19T10:00:00Z" } },
      head_version_no: 1, official: { id: "rev-1", version_no: 1, status: "submitted", text: "当前正式校对文字", notes: null, uncertain_marks: [], created_by: { display_name: admin.display_name, username: admin.username }, created_at: "2026-12-19T10:00:00Z", submitted_at: "2026-12-19T10:00:00Z", restored_from_revision_id: null, restored_from_version_no: null }, draft: null, revisions: [], previous_record_id: null, next_record_id: "page-2", page_position: 1, source_page_count: 2,
    };
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: admin, csrf_token: "csrf-m2" });
      if (url.endsWith("/api/v1/admin/archive/pages/page-1/proofreading")) return responseStub(workspace);
      if (url.endsWith("/api/v1/admin/archive/pages/page-2/proofreading")) return responseStub({ ...workspace, page: { ...workspace.page, id: "page-2", page_id: "虚构页_002" }, previous_record_id: "page-1", next_record_id: null, page_position: 2 });
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/admin/archive/pages/page-1/browse");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector(".archive-browser-stage img")).not.toBeNull());
    expect(host.querySelector("h1")?.textContent).toContain("虚构页_001");
    expect(host.querySelector(".archive-browser-stage img")?.getAttribute("src")).toContain("region-1");
    expect(host.querySelector(".proofread-raw-text")?.textContent).toContain("虚构 OCR 原文\n第二行");
    expect(host.querySelector(".archive-browser-proofread-text")?.textContent).toBe("当前正式校对文字");
    const regionButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".archive-browser-region"));
    expect(regionButtons).toHaveLength(2);
    regionButtons[1].click(); await nextTick();
    expect(regionButtons[1].classList).toContain("archive-browser-region--active");
    expect(host.querySelector(".archive-browser-stage img")?.getAttribute("src")).toContain("region-2");
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.includes("下一页"))?.click();
    await vi.waitFor(() => expect(mounted.router.currentRoute.value.params.id).toBe("page-2"));
    await vi.waitFor(() => expect(host.querySelector("h1")?.textContent).toContain("虚构页_002"));
    mounted.app.unmount(); mounted.host.remove();
  });
});
