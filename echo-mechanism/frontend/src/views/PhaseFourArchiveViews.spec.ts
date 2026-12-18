import { createPinia, setActivePinia } from "pinia";
import { createApp, nextTick, type App as VueApp } from "vue";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createMemoryHistory, createRouter, type Router } from "vue-router";

import App from "@/App.vue";
import { installAuthGuard, routes } from "@/router";

const adminUser = {
  id: "admin-archive",
  email: "archive-admin@example.test",
  username: "archive_admin",
  display_name: "虚构档案管理员",
  role: "admin",
  timezone: "Asia/Shanghai",
  bio: null,
  is_active: true,
  created_at: "2026-12-18T08:00:00Z",
};
const token = "a".repeat(64);

const previewPayload = {
  manifest_name: "manifest.json",
  manifest_sha256: token,
  manifest_version: "1.0",
  preview_token: "b".repeat(64),
  total_pages: 3,
  new_pages: 1,
  duplicate_pages: 1,
  failed_pages: 1,
  pages: [
    {
      page_index: 1,
      page_id: "虚构页_001",
      source_file: "虚构 页 001.png",
      page_type: "text",
      classification_confidence: 0.65,
      region_count: 1,
      proofread_status: "done",
      historical_date: { precision: "day", year: 1952, month: 3, day: 12 },
      upstream_auth_label: "公开",
      status: "new",
      existing_page_record_id: null,
    },
    {
      page_index: 2,
      page_id: "虚构页_002",
      source_file: "虚构 页 002.png",
      page_type: "text",
      classification_confidence: 0.65,
      region_count: 1,
      proofread_status: "missing",
      historical_date: { precision: "unknown", year: null, month: null, day: null },
      upstream_auth_label: null,
      status: "duplicate",
      existing_page_record_id: "page-record-existing",
    },
  ],
  failures: [
    {
      page_index: 3,
      page_id: "坏页_003",
      source_file: "坏 页 003.jpg",
      stage: "preprocess",
      error_code: "upstream_error",
      message: "无法读取图片：<输入目录>/坏 页 003.jpg",
    },
  ],
};

const importResult = {
  id: "batch-001",
  operator_user_id: adminUser.id,
  manifest_name: "manifest.json",
  manifest_sha256: token,
  manifest_version: "1.0",
  manifest_pages: 3,
  imported_pages: 1,
  duplicate_pages: 1,
  failed_pages: 1,
  created_at: "2026-12-18T10:30:00Z",
  failures: previewPayload.failures,
};

const pageDetail = {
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
    text: "虚构 OCR 原始文本",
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

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  document.body.innerHTML = "";
});

function emptyList(limit = 10) {
  return { items: [], total: 0, limit, offset: 0 };
}

function archiveFetch(options: { returnExistingHistory?: boolean } = {}) {
  let imported = false;
  return vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.endsWith("/api/v1/auth/me")) {
      return responseStub({ user: adminUser, csrf_token: "csrf-admin" });
    }
    if (url.endsWith("/api/v1/admin/archive/imports/preview")) {
      return responseStub(previewPayload);
    }
    if (url.endsWith("/api/v1/admin/archive/imports") && init?.method === "POST") {
      imported = true;
      return responseStub(importResult, 201);
    }
    if (url.includes("/api/v1/admin/archive/imports?")) {
      return responseStub(options.returnExistingHistory && imported ? { items: [importResult], total: 1, limit: 10, offset: 0 } : emptyList());
    }
    if (url.includes("/api/v1/admin/archive/pages?")) {
      if (options.returnExistingHistory && imported) {
        return responseStub({
          items: [
            {
              id: pageDetail.id,
              source_id: pageDetail.source_id,
              page_id: pageDetail.page_id,
              source_file: pageDetail.source_file,
              processed_file: pageDetail.processed_file,
              page_type: pageDetail.page_type,
              classification_confidence: pageDetail.classification_confidence,
              region_source: pageDetail.region_source,
              region_count: pageDetail.region_count,
              historical_date: pageDetail.historical_date,
              proofread_status: pageDetail.proofread_status,
              review_status: pageDetail.review_status,
              authorization_status: pageDetail.authorization_status,
              visibility: pageDetail.visibility,
              upstream_ocr_status: pageDetail.upstream_ocr_status,
              upstream_manual_review_status: pageDetail.upstream_manual_review_status,
              upstream_authorization_status: pageDetail.upstream_authorization_status,
              upstream_auth_label: pageDetail.upstream_auth_label,
              created_at: pageDetail.created_at,
            },
          ],
          total: 1,
          limit: 10,
          offset: 0,
        });
      }
      return responseStub(emptyList());
    }
    if (url.endsWith(`/api/v1/admin/archive/pages/${pageDetail.id}`)) {
      return responseStub(pageDetail);
    }
    throw new Error(`unexpected ${url}`);
  });
}

describe("阶段 4 北秋档案导入页面", () => {
  it("只读预览后确认导入，请求携带匹配的摘要与预览令牌", async () => {
    const fetchMock = archiveFetch({ returnExistingHistory: true });
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt("/admin/archive");
    const { host } = mounted;
    await vi.waitFor(() => expect(host.querySelector("#archive-manifest-path")).not.toBeNull());

    const setInput = (selector: string, value: string) => {
      const element = host.querySelector<HTMLInputElement>(selector);
      if (!element) throw new Error(`missing ${selector}`);
      element.value = value;
      element.dispatchEvent(new Event("input", { bubbles: true }));
    };
    setInput("#archive-manifest-path", "D:\\虚构资料\\预处理输出\\manifest.json");
    setInput("#archive-output-dir", "D:\\虚构资料\\预处理输出");
    setInput("#archive-ocr-dir", "D:\\虚构资料\\ocr_proof");
    host.querySelector("form[aria-label='档案导入预览表单']")?.dispatchEvent(
      new Event("submit", { bubbles: true, cancelable: true }),
    );
    await vi.waitFor(() => expect(host.textContent).toContain("可新增"));
    expect(host.textContent).toContain("预览结果 · 尚未写入");
    expect(host.textContent).toContain("虚构页_001");
    expect(host.textContent).toContain("已存在，跳过");
    expect(host.textContent).toContain("upstream_error");
    expect(host.textContent).toContain("无法读取图片");
    const previewCall = fetchMock.mock.calls.find(([input]) => String(input).endsWith("/admin/archive/imports/preview"));
    expect(previewCall).toBeTruthy();
    const previewBody = JSON.parse(String(previewCall?.[1]?.body));
    expect(previewBody).toEqual({
      manifest_path: "D:\\虚构资料\\预处理输出\\manifest.json",
      output_dir: "D:\\虚构资料\\预处理输出",
      ocr_data_dir: "D:\\虚构资料\\ocr_proof",
    });
    const confirmButton = Array.from(host.querySelectorAll("button")).find((button) =>
      button.textContent?.includes("确认导入 1 页"),
    );
    if (!confirmButton) throw new Error("confirm button missing");
    expect(confirmButton.disabled).toBe(false);
    confirmButton.click();
    await vi.waitFor(() => expect(host.textContent).toContain("导入完成：新增 1 页"));
    expect(host.textContent).toContain("所有内容保持私有，不会自动进入回声池");
    expect(host.textContent).toContain("最近一次导入结果");
    const importCall = fetchMock.mock.calls.find(
      ([input, init]) => String(input).endsWith("/admin/archive/imports") && init?.method === "POST",
    );
    expect(importCall).toBeTruthy();
    expect(JSON.parse(String(importCall?.[1]?.body))).toMatchObject({
      manifest_path: "D:\\虚构资料\\预处理输出\\manifest.json",
      output_dir: "D:\\虚构资料\\预处理输出",
      expected_manifest_sha256: token,
      expected_preview_token: "b".repeat(64),
    });
    await vi.waitFor(() => expect(host.textContent).toContain("虚构页_001"));
    mounted.app.unmount();
    mounted.host.remove();
  });

  it("私有档案详情显示原图/整页/分区关联、OCR 原文、人工校对与独立的授权状态", async () => {
    // 预览部署没有 Vite 代理：受保护图片与非 JSON 链接也必须跟随统一的 API 基地址。
    vi.stubEnv("VITE_API_BASE_URL", "http://127.0.0.1:8000/");
    const fetchMock = archiveFetch();
    vi.stubGlobal("fetch", fetchMock);
    const mounted = await mountAt(`/admin/archive/pages/${pageDetail.id}`);
    const { host } = mounted;
    await vi.waitFor(() => expect(host.textContent).toContain("虚构 OCR 原始文本"));
    expect(host.textContent).toContain("私有档案页");
    expect(host.textContent).toContain("虚构人工校对文本");
    expect(host.textContent).toContain("内容授权");
    expect(host.textContent).toContain("未授权");
    expect(host.textContent).toContain("上游授权字段");
    expect(host.textContent).toContain("原始扫描图片");
    expect(host.textContent).toContain("完整页面图片");
    expect(host.textContent).toContain("分区图片（1）");
    expect(host.textContent).toContain("box: x=4, y=5, 20 × 24");
    const images = Array.from(host.querySelectorAll<HTMLImageElement>(".archive-file-card img"));
    expect(images.map((image) => image.getAttribute("src"))).toEqual([
      "http://127.0.0.1:8000/api/v1/admin/archive/files/file-original",
      "http://127.0.0.1:8000/api/v1/admin/archive/files/file-page",
      "http://127.0.0.1:8000/api/v1/admin/archive/files/file-region",
    ]);
    const links = Array.from(host.querySelectorAll<HTMLAnchorElement>(".archive-file-card a"));
    expect(links.map((link) => link.getAttribute("href"))).toEqual(images.map((image) => image.getAttribute("src")));
    mounted.app.unmount();
    mounted.host.remove();
  });
});
