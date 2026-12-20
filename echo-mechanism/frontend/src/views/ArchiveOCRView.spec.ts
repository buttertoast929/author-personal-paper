import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import type {
  ArchiveOcrProviderStatus,
  ArchiveOcrRun,
  ArchivePageDetail,
  ArchiveProofreadRevision,
  ArchiveProofreadingWorkspace,
} from "@/api/types";
import { installAuthGuard, routes } from "@/router";

const adminUser = {
  id: "admin-ocr", email: "ocr-admin@example.test", username: "ocr_admin",
  display_name: "虚构 OCR 管理员", role: "admin", timezone: "Asia/Shanghai",
  bio: null, is_active: true, created_at: "2026-12-20T01:00:00Z",
};
const csrf = "csrf-ocr";
const pageId = "ocr-page-record-001";

const providers: ArchiveOcrProviderStatus[] = [
  {
    key: "local", label: "本地 OCR（虚构测试显示）", available: true, configured: true, reason: null,
    model: "PP-OCRv6 small", model_version: "rapidocr 3.10.1", is_external: false,
    costs_may_apply: false, supports_images: ["image/png"], requires_confirmation: false,
    requires_external_basis: false,
  },
  {
    key: "qwen", label: "千问视觉 OCR", available: false, configured: false,
    reason: "外部 OCR 默认关闭", model: "qwen3.5-ocr", model_version: null,
    is_external: true, costs_may_apply: true, supports_images: ["image/png"],
    requires_confirmation: true, requires_external_basis: true,
  },
];

function makePage(withOcr: boolean): ArchivePageDetail {
  return {
    id: pageId, source_id: "source-001", page_id: "虚构 OCR 页_001", source_file: "虚构扫描.png",
    processed_file: "pages/虚构扫描.png", page_type: "text", classification_confidence: 0.8,
    region_source: "automatic", region_count: 1,
    historical_date: { precision: "unknown", year: null, month: null, day: null },
    proofread_status: withOcr ? "done" : "missing", review_status: "pending",
    authorization_status: "missing", visibility: "private", upstream_ocr_status: "pending",
    upstream_manual_review_status: "pending", upstream_authorization_status: "pending",
    upstream_auth_label: null, created_at: "2026-12-20T01:00:00Z",
    manifest_name: "manifest.json", manifest_sha256: "a".repeat(64),
    classification_features: null, preprocess: null,
    files: [
      { id: "file-original", role: "original", ordinal: 0, display_name: "原始扫描.png", media_type: "image/png", size_bytes: 10, sha256: "b".repeat(64), box: null },
      { id: "file-page", role: "page", ordinal: 0, display_name: "processed.png", media_type: "image/png", size_bytes: 10, sha256: "c".repeat(64), box: null },
      { id: "file-region", role: "region", ordinal: 1, display_name: "region-r01.png", media_type: "image/png", size_bytes: 10, sha256: "d".repeat(64), box: { x: 1, y: 2, width: 3, height: 4 } },
    ],
    ocr_raw: null, ocr_current: null, proofread: null,
  };
}

function makeOfficial(text: string): ArchiveProofreadRevision {
  return {
    id: "rev-001", version_no: 1, status: "submitted", text,
    notes: "完全虚构的人工校对", uncertain_marks: [],
    created_by: { display_name: "虚构 OCR 管理员", username: "ocr_admin" },
    created_at: "2026-12-20T01:00:00Z", submitted_at: "2026-12-20T01:00:00Z",
    restored_from_revision_id: null, restored_from_version_no: null,
  };
}

function makeWorkspace(withManual: boolean): ArchiveProofreadingWorkspace {
  const official = withManual ? makeOfficial("虚构原有人工校对文本，保持不变。") : null;
  return {
    page: makePage(withManual), head_version_no: official?.version_no ?? 0,
    draft: null, official, revisions: official ? [official] : [],
    previous_record_id: null, next_record_id: null, page_position: 1, source_page_count: 1,
    ocr_runs: [], ocr_providers: providers,
  };
}

function makeRun(): ArchiveOcrRun {
  return {
    id: "ocr-run-001", archive_page_id: pageId, archive_file_id: "file-page",
    input_sha256: "c".repeat(64), input_media_type: "image/png", source_type: "page",
    page_id: "虚构 OCR 页_001", region_id: null, region_ordinal: null, version_no: 1,
    provider: "local", model: "PP-OCRv6 small", model_version: "rapidocr 3.10.1",
    prompt_version: null, raw_text: "虚构新识别原文⟦存疑⟧。\n第二行。", raw_response: null,
    blocks: [], uncertain_marks: [{ text: "存疑", kind: "uncertain" }], confidence: 0.99,
    structured_result: {
      page_type: "mixed", author_guess: "虚构候选作者（未确认）", date_guess: null,
      confidence: "medium", uncertain_chars: 0, issues: [],
    },
    status: "succeeded", error_type: null, error_message: null, external_confirmed: false,
    external_processing_basis: null, started_at: "2026-12-20T01:10:00Z",
    finished_at: "2026-12-20T01:10:02Z", created_by: adminUser, created_at: "2026-12-20T01:10:02Z",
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
  await new Promise((resolve) => window.setTimeout(resolve, 0));
  await nextTick(); await new Promise((resolve) => window.setTimeout(resolve, 0)); await nextTick();
  return { host, router, app };
}

function unmount(mounted: Mounted): void {
  mounted.app.unmount();
  mounted.host.remove();
}

afterEach(() => {
  vi.restoreAllMocks(); vi.unstubAllGlobals(); document.body.innerHTML = "";
});

describe("R4-OCR 单页识别工作台", () => {
  it("无 OCR 页可选择真实引擎布局并点击识别；自动预填工作副本，刷新不会自动再次识别", async () => {
    let current = makeWorkspace(false);
    const run = makeRun();
    let recognizeCount = 0;
    let bodies: Record<string, unknown>[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: adminUser, csrf_token: csrf });
      if (url.endsWith(`/api/v1/admin/archive/pages/${pageId}/proofreading`)) return responseStub(current);
      if (url.endsWith(`/api/v1/admin/archive/pages/${pageId}/ocr/recognize`)) {
        recognizeCount += 1;
        bodies.push(JSON.parse(String(init?.body ?? "{}")) as Record<string, unknown>);
        current = { ...current, ocr_runs: [run], page: { ...current.page, ocr_current: run } };
        return responseStub(current, 201);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt(`/admin/archive/pages/${pageId}/proofreading`);
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector(".proofread-workspace-grid")).not.toBeNull());

    expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe("");
    expect(host.textContent).toContain("这页没有 OCR 原始记录");
    expect(host.querySelector<HTMLSelectElement>("#ocr-provider")?.value).toBe("local");
    expect(host.querySelector<HTMLButtonElement>("#ocr-recognize-page")?.textContent?.trim()).toBe("识别本页");
    expect(recognizeCount).toBe(0); // 打开页面/刷新不自动执行

    host.querySelector<HTMLButtonElement>("#ocr-recognize-page")?.click();
    await vi.waitFor(() => expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toContain("虚构新识别原文"));
    expect(recognizeCount).toBe(1);
    expect(bodies[0]).toEqual({ provider: "local", source_type: "page", region_file_id: null });
    expect(host.querySelector("#ocr-recognition-result .proofread-raw-text")?.textContent).toContain("虚构新识别原文");
    expect(host.querySelector<HTMLButtonElement>("#ocr-recognize-page")?.textContent?.trim()).toBe("重新识别本页");
    expect(host.textContent).toContain("预填不等于人工校对完成");
    expect(host.textContent).toContain("第 1 次识别");
    expect(host.textContent).toContain("模型自评 confidence = medium");
    expect(host.textContent).toContain("主观自评，不是真实 OCR 准确率百分比");
    expect(host.textContent).toContain("作者候选（未确认）：虚构候选作者（未确认）");

    Array.from(host.querySelectorAll("button")).find((button) => button.textContent?.includes("查看识别历史"))?.click();
    await nextTick();
    expect(host.querySelector("#ocr-history-panel")?.textContent).toContain("虚构新识别原文");
    expect(host.querySelector("#ocr-history-panel")?.textContent).toContain("local/PP-OCRv6 small");
    unmount(mounted);
  });

  it("已有正式人工校对时识别只更新 OCR 区域；显式载入需确认，取消不会覆盖编辑内容", async () => {
    let current = makeWorkspace(true);
    const run = makeRun();
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return responseStub({ user: adminUser, csrf_token: csrf });
      if (url.endsWith(`/api/v1/admin/archive/pages/${pageId}/proofreading`)) return responseStub(current);
      if (url.endsWith(`/api/v1/admin/archive/pages/${pageId}/ocr/recognize`)) {
        current = { ...current, ocr_runs: [run], page: { ...current.page, ocr_current: run } };
        return responseStub(current, 201);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    const mounted = await mountAt(`/admin/archive/pages/${pageId}/proofreading`);
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe("虚构原有人工校对文本，保持不变。"));

    host.querySelector<HTMLButtonElement>("#ocr-recognize-page")?.click();
    await vi.waitFor(() => expect(host.querySelector("#ocr-recognition-result .proofread-raw-text")?.textContent).toContain("虚构新识别原文"));
    expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe("虚构原有人工校对文本，保持不变。");
    expect(host.querySelector<HTMLButtonElement>("#ocr-recognize-page")?.textContent?.trim()).toBe("重新识别本页");
    expect(host.textContent).toContain("已有或正在编辑的人工校对内容已保留");

    host.querySelector<HTMLButtonElement>("#ocr-load-editor")?.click();
    await nextTick();
    expect(confirm).toHaveBeenCalledTimes(1);
    expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toBe("虚构原有人工校对文本，保持不变。");
    confirm.mockReturnValue(true);
    host.querySelector<HTMLButtonElement>("#ocr-load-editor")?.click();
    await nextTick();
    expect(host.querySelector<HTMLTextAreaElement>("#proofread-text")?.value).toContain("虚构新识别原文");
    expect(host.textContent).toContain("有尚未保存的修改");
    unmount(mounted);
  });
});
