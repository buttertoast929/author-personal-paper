import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type {
  ArchivePageDetail,
  ArchiveProofreadRevision,
  ArchiveProofreadingWorkspace,
} from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const adminUser = {
  id: "admin-proofread",
  email: "proofread-admin@example.test",
  username: "proofread_admin",
  display_name: "虚构校对管理员",
  role: "admin",
  timezone: "Asia/Shanghai",
  bio: null,
  is_active: true,
  created_at: "2026-12-18T08:00:00Z",
};
const token = "a".repeat(64);
const pageDetail: ArchivePageDetail = {
  id: "page-record-001",
  source_id: "batch-001",
  page_id: "虚构页_001",
  source_file: "虚构 页 001.png",
  processed_file: "pages/虚构 页 001.png",
  page_type: "text",
  classification_confidence: 0.65,
  region_source: "automatic",
  region_count: 1,
  historical_date: { precision: "day", year: 1952, month: 3, day: 12 },
  proofread_status: "done",
  review_status: "pending",
  authorization_status: "missing",
  visibility: "private",
  upstream_ocr_status: "pending",
  upstream_manual_review_status: "pending",
  upstream_authorization_status: "pending",
  upstream_auth_label: "公开",
  created_at: "2026-12-18T10:30:00Z",
  manifest_name: "manifest.json",
  manifest_sha256: token,
  classification_features: { edge_ratio: 0.04 },
  preprocess: { deskewed: false },
  files: [
    {
      id: "file-original",
      role: "original",
      ordinal: 0,
      display_name: "虚构 页 001.png",
      media_type: "image/png",
      size_bytes: 123,
      sha256: "c".repeat(64),
      box: null,
    },
    {
      id: "file-page",
      role: "page",
      ordinal: 0,
      display_name: "pages/虚构 页 001.png",
      media_type: "image/png",
      size_bytes: 124,
      sha256: "d".repeat(64),
      box: null,
    },
    {
      id: "file-region",
      role: "region",
      ordinal: 1,
      display_name: "regions/虚构页_001_r01.png",
      media_type: "image/png",
      size_bytes: 125,
      sha256: "e".repeat(64),
      box: { x: 4, y: 5, width: 20, height: 24 },
    },
  ],
  ocr_raw: {
    kind: "ocr_raw",
    text: "虚构 OCR 原始文本\n第二行原文。",
    blocks: [{ id: "b1" }],
    engine: "fictional-ocr-engine-v1",
    external_status: null,
    upstream_updated_at: null,
    created_at: "2026-12-18T10:30:00Z",
  },
  proofread: {
    kind: "manual_proofread",
    text: "虚构人工校对文本",
    blocks: null,
    engine: null,
    external_status: "done",
    upstream_updated_at: "2026-01-02T03:04:05",
    created_at: "2026-12-18T10:30:00Z",
  },
};

function makeRevision(
  version_no: number,
  status: "draft" | "submitted",
  text: string,
  overrides: Partial<ArchiveProofreadRevision> = {},
): ArchiveProofreadRevision {
  return {
    id: `rev-${version_no}`,
    version_no,
    status,
    text,
    notes: status === "submitted" ? "导入时带入的既有校对文本" : null,
    uncertain_marks: [],
    created_by: { display_name: "虚构校对管理员", username: "proofread_admin" },
    created_at: "2026-12-19T12:00:00Z",
    submitted_at: status === "submitted" ? "2026-12-19T12:00:00Z" : null,
    restored_from_revision_id: null,
    restored_from_version_no: null,
    ...overrides,
  };
}

function makeWorkspace(
  overrides: Partial<ArchiveProofreadingWorkspace> = {},
): ArchiveProofreadingWorkspace {
  const official = overrides.official ?? makeRevision(1, "submitted", "虚构人工校对文本");
  return {
    page: JSON.parse(JSON.stringify(pageDetail)) as ArchivePageDetail,
    head_version_no: official?.version_no ?? 0,
    draft: null,
    official,
    revisions: official ? [official] : [],
    previous_record_id: null,
    next_record_id: null,
    page_position: 1,
    source_page_count: 1,
    ...overrides,
  };
}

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

function unmount(mounted: Mounted): void {
  mounted.app.unmount();
  mounted.host.remove();
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("档案 OCR 人工校对工作台", () => {
  it("管理员看到只读 OCR 原文、当前校对文本、原图/整页/分区切换与缩放", async () => {
    const workspace = makeWorkspace();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: adminUser, csrf_token: "csrf-proof" });
      if (url.endsWith("/api/v1/admin/archive/pages/page-record-001/proofreading")) {
        return responseStub(workspace);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/admin/archive/pages/page-record-001/proofreading");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector(".proofread-workspace-grid")).not.toBeNull());

    expect(host.querySelector("h1")?.textContent?.trim()).toBe("OCR 人工校对");
    expect(host.querySelector(".proofread-raw-text")?.textContent).toContain("虚构 OCR 原始文本\n第二行原文。");
    expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe("虚构人工校对文本");
    expect(host.querySelector(".proofread-status-bar")?.textContent).toContain("校对：人工校对完成");
    expect(host.querySelector(".proofread-status-bar")?.textContent).toContain("授权：未授权");
    const imageButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".proofread-image-choice"));
    expect(imageButtons.map((item) => item.textContent?.trim())).toEqual(["原始扫描", "处理后整页", "分区 #1"]);
    expect(host.querySelector(".proofread-image-choice--active")?.textContent?.trim()).toBe("原始扫描");
    expect(host.querySelector<HTMLImageElement>(".proofread-image-stage img")?.getAttribute("src")).toContain("file-original");

    const zoomText = host.querySelector(".proofread-zoom-value");
    expect(zoomText?.textContent?.trim()).toBe("100%");
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "放大")?.click();
    await nextTick();
    expect(zoomText?.textContent?.trim()).toBe("125%");
    expect(host.querySelector<HTMLImageElement>(".proofread-image-stage img")?.style.transform).toContain("scale(1.25)");
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "复位")?.click();
    await nextTick();
    expect(zoomText?.textContent?.trim()).toBe("100%");

    imageButtons[2].click();
    await nextTick();
    expect(imageButtons[2].getAttribute("aria-pressed")).toBe("true");
    expect(host.querySelector<HTMLImageElement>(".proofread-image-stage img")?.getAttribute("src")).toContain("file-region");
    expect(host.textContent).toContain("分区坐标（4, 5）");
    expect(host.querySelector<HTMLButtonElement>(".proofread-page-nav button")?.disabled).toBe(true);
    unmount(mounted);
  });

  it("可选中文字标注不确定/未识别，保存草稿再提交；版本号、换行、说明与 CSRF 请求体正确", async () => {
    let current = makeWorkspace();
    const draftBodies: Record<string, unknown>[] = [];
    const submitBodies: Record<string, unknown>[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: adminUser, csrf_token: "csrf-proof" });
      if (url.endsWith("/api/v1/admin/archive/pages/page-record-001/proofreading")) {
        return responseStub(current);
      }
      if (url.endsWith("/proofreading/drafts") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>;
        draftBodies.push(body);
        expect(init.headers).toMatchObject({ "X-CSRF-Token": "csrf-proof" });
        const draft = makeRevision(2, "draft", String(body.text), {
          notes: body.notes as string,
          uncertain_marks: body.uncertain_marks as ArchiveProofreadRevision["uncertain_marks"],
        });
        current = makeWorkspace({
          head_version_no: 2,
          draft,
          revisions: [draft, current.official!],
          page: { ...current.page, proofread_status: "draft" },
        });
        return responseStub(current, 201);
      }
      if (url.endsWith("/proofreading/submit") && init?.method === "POST") {
        const body = JSON.parse(String(init.body)) as Record<string, unknown>;
        submitBodies.push(body);
        const official = makeRevision(3, "submitted", String(body.text), {
          notes: body.notes as string,
          uncertain_marks: body.uncertain_marks as ArchiveProofreadRevision["uncertain_marks"],
        });
        current = makeWorkspace({
          head_version_no: 3,
          official,
          draft: null,
          revisions: [official, ...current.revisions],
          page: {
            ...current.page,
            proofread_status: "needs_review",
            proofread: { ...current.page.proofread!, text: official.text },
          },
        });
        return responseStub(current, 201);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/admin/archive/pages/page-record-001/proofreading");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#proofread-text")).not.toBeNull());
    const editor = host.querySelector<HTMLTextAreaElement>("#proofread-text")!;
    const newText = "第一段人工校对。\n\n第二段保留原始段落。";
    editor.value = newText;
    editor.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    expect(host.textContent).toContain("有尚未保存的修改");

    editor.selectionStart = 0;
    editor.selectionEnd = 3;
    Array.from(host.querySelectorAll("button"))
      .find((button) => button.textContent?.trim() === "标记所选为不确定")
      ?.click();
    await nextTick();
    expect(host.querySelector(".proofread-mark-list")?.textContent).toContain("第一段");
    expect(host.querySelector(".proofread-mark-list")?.textContent).toContain("不确定");

    const selectedWord = "第二段";
    const start = newText.indexOf(selectedWord);
    editor.selectionStart = start;
    editor.selectionEnd = start + selectedWord.length;
    Array.from(host.querySelectorAll("button"))
      .find((button) => button.textContent?.trim() === "标记所选为未识别")
      ?.click();
    await nextTick();
    expect(host.querySelectorAll(".proofread-mark-list li")).toHaveLength(2);
    expect(host.querySelector(".proofread-mark-list")?.textContent).toContain("未识别");

    const notes = host.querySelector<HTMLTextAreaElement>("#proofread-notes")!;
    notes.value = "保留原始换行；有标注待复核。";
    notes.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button"))
      .find((button) => button.textContent?.trim() === "保存草稿")
      ?.click();
    await vi.waitFor(() => expect(draftBodies).toHaveLength(1));
    expect(draftBodies[0]).toMatchObject({
      text: newText,
      notes: "保留原始换行；有标注待复核。",
      expected_version_no: 1,
      uncertain_marks: [
        { text: "第一段", kind: "uncertain" },
        { text: "第二段", kind: "unreadable" },
      ],
    });
    await vi.waitFor(() => expect(host.textContent).toContain("已保存草稿（第 2 版）"));
    expect(host.textContent).toContain("草稿 · 第 2 版");

    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    Array.from(host.querySelectorAll("button"))
      .find((button) => button.textContent?.trim() === "提交校对")
      ?.click();
    await vi.waitFor(() => expect(submitBodies).toHaveLength(1));
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining("仍有不确定或未识别标注"));
    expect(submitBodies[0]).toMatchObject({
      text: newText,
      notes: "保留原始换行；有标注待复核。",
      expected_version_no: 2,
    });
    await vi.waitFor(() => expect(host.textContent).toContain("已提交校对（第 3 版）"));
    expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe(newText);
    expect(host.querySelector(".proofread-raw-text")?.textContent).toContain("虚构 OCR 原始文本\n第二行原文。");
    expect(host.textContent).toContain("正式版 · 第 3 版");
    unmount(mounted);
  });

  it("版本历史可查看完整文本并把已提交历史恢复为新的正式版本；草稿不可直接恢复", async () => {
    const v1 = makeRevision(1, "submitted", "第一版正式校对文本。");
    const v2 = makeRevision(2, "submitted", "第二版正式校对文本。", {
      notes: "已对照原图",
      uncertain_marks: [{ text: "原图", kind: "uncertain" }],
    });
    const draft = makeRevision(3, "draft", "第三版仍未提交的草稿。");
    let current = makeWorkspace({
      head_version_no: 3,
      official: v2,
      draft,
      revisions: [draft, v2, v1],
    });
    const restoreBodies: Record<string, unknown>[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: adminUser, csrf_token: "csrf-proof" });
      if (url.includes("/proofreading/revisions/rev-1/restore") && init?.method === "POST") {
        restoreBodies.push(JSON.parse(String(init.body)) as Record<string, unknown>);
        const restored = makeRevision(4, "submitted", v1.text, {
          notes: "恢复自第 1 版",
          restored_from_revision_id: v1.id,
          restored_from_version_no: 1,
          uncertain_marks: [],
        });
        current = makeWorkspace({
          head_version_no: 4,
          official: restored,
          draft: null,
          revisions: [restored, draft, v2, v1],
          page: { ...current.page, proofread: { ...current.page.proofread!, text: restored.text } },
        });
        return responseStub(current, 201);
      }
      if (url.endsWith("/proofreading")) return responseStub(current);
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const mounted = await mountAt("/admin/archive/pages/page-record-001/proofreading/history");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelectorAll(".proofread-revision-card")).toHaveLength(3));
    expect(host.querySelector("h1")?.textContent?.trim()).toBe("校对版本历史");
    expect(host.querySelector(".proofread-history")?.textContent).toContain("第二版正式校对文本。");
    expect(host.querySelector(".proofread-history")?.textContent).toContain("已对照原图");
    expect(host.querySelector(".proofread-history")?.textContent).toContain("草稿仅供查看");
    expect(host.textContent).toContain("不能直接恢复为正式版");

    const restoreButtons = Array.from(host.querySelectorAll<HTMLButtonElement>(".proofread-revision-card button")).filter(
      (button) => button.textContent?.includes("恢复为新的正式版本"),
    );
    expect(restoreButtons).toHaveLength(2);
    const firstVersionCard = Array.from(host.querySelectorAll<HTMLElement>(".proofread-revision-card")).find(
      (card) => card.textContent?.includes("第 1 版"),
    );
    firstVersionCard?.querySelector<HTMLButtonElement>("button")?.click();
    await vi.waitFor(() => expect(restoreBodies).toHaveLength(1));
    expect(restoreBodies[0]).toEqual({ expected_version_no: 3 });
    await vi.waitFor(() => expect(host.textContent).toContain("已恢复第 1 版，并生成新的正式版本（第 4 版）"));
    expect(host.querySelectorAll(".proofread-revision-card")).toHaveLength(4);
    expect(host.querySelector(".proofread-history")?.textContent).toContain("当前正式版");
    expect(host.querySelector(".proofread-history")?.textContent).toContain("恢复自第 1 版");
    unmount(mounted);
  });

  it("并发保存冲突显示提示与读取最新版本入口，不自动提交未保存文本", async () => {
    const base = makeWorkspace();
    const latest = makeWorkspace({
      head_version_no: 2,
      draft: makeRevision(2, "draft", "别人的最新草稿。"),
      revisions: [makeRevision(2, "draft", "别人的最新草稿。"), base.official!],
    });
    let getCount = 0;
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: adminUser, csrf_token: "csrf-proof" });
      if (url.endsWith("/proofreading") && init?.method === "GET") {
        getCount += 1;
        return responseStub(getCount === 1 ? base : latest);
      }
      if (url.endsWith("/proofreading/drafts") && init?.method === "POST") {
        return responseStub(
          { detail: "这页已有新的校对保存（当前第 2 版）。请先刷新最新内容，再继续编辑；本次内容尚未保存。" },
          409,
        );
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(true);
    const mounted = await mountAt("/admin/archive/pages/page-record-001/proofreading");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#proofread-text")).not.toBeNull());
    const editor = host.querySelector<HTMLTextAreaElement>("#proofread-text")!;
    editor.value = "我的未保存编辑";
    editor.dispatchEvent(new Event("input", { bubbles: true }));
    await nextTick();
    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.trim() === "保存草稿")?.click();
    await vi.waitFor(() => expect(host.querySelector(".proofread-conflict")).not.toBeNull());
    expect(host.querySelector(".proofread-conflict")?.textContent).toContain("已被别人更新");
    expect(host.querySelector(".proofread-conflict")?.textContent).toContain("不会被自动覆盖或提交");
    expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe("我的未保存编辑");
    expect(host.querySelector(".form-message--error")).toBeNull();
    host.querySelector<HTMLButtonElement>(".proofread-conflict button")?.click();
    await vi.waitFor(() => expect(getCount).toBe(2));
    expect(confirm).toHaveBeenCalledWith("读取最新版本会放弃当前未保存的校对内容，确定继续吗？");
    await vi.waitFor(() =>
      expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe("别人的最新草稿。"),
    );
    expect(host.querySelector(".proofread-conflict")).toBeNull();
    unmount(mounted);
  });

  it("历史导入校对标为旧系统完成/原记录时间，不伪装成本次已提交时间", async () => {
    const legacy = makeRevision(1, "submitted", "旧系统人工校对文本", {
      record_origin: "legacy_import",
      created_by: null,
      submitted_at: null,
      legacy_source_table: "archive_text_versions",
      legacy_original_status: "done",
      legacy_recorded_at_raw: "2025-03-04 05:06:07.123456",
      imported_at: "2026-12-20T08:00:00Z",
      imported_by: { display_name: "虚构新管理员", username: "proofread_admin" },
    });
    const workspace = makeWorkspace({ official: legacy, revisions: [legacy] });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: adminUser, csrf_token: "csrf-proof" });
        if (url.endsWith("/api/v1/admin/archive/pages/page-record-001/proofreading")) return responseStub(workspace);
        throw new Error(`unexpected ${url}`);
      }),
    );
    const mounted = await mountAt("/admin/archive/pages/page-record-001/proofreading/history");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector(".proofread-history")).not.toBeNull());
    const history = host.querySelector(".proofread-history")?.textContent ?? "";
    const legacyCard = host.querySelector(".proofread-revision-card")?.textContent ?? "";
    expect(legacyCard).toContain("历史导入（旧系统完成）");
    expect(legacyCard).toContain("当前采用的历史校对");
    expect(legacyCard).toContain("旧系统记录于");
    expect(legacyCard).toContain("未经本系统重新提交");
    expect(legacyCard).not.toContain("已提交");
    expect(history).toContain("历史人工校对（未经本系统重新提交）");
    unmount(mounted);
  });
});
