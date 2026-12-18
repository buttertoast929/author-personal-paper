import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest, setCsrfToken } from "./client";

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
  setCsrfToken(null);
});

describe("apiRequest", () => {
  it("非 GET 请求自动携带凭据与 CSRF 令牌", async () => {
    const fetchMock = vi.fn().mockResolvedValue(responseStub({ ok: true }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("test-csrf-token");

    await apiRequest("/origins", { method: "POST", body: { title: "虚构标题" } });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/v1/origins");
    expect(init.credentials).toBe("include");
    expect(init.method).toBe("POST");
    expect(init.headers).toMatchObject({
      "Content-Type": "application/json",
      "X-CSRF-Token": "test-csrf-token",
    });
    expect(init.body).toBe(JSON.stringify({ title: "虚构标题" }));
  });

  it("GET 请求不附带 CSRF 令牌", async () => {
    const fetchMock = vi.fn().mockResolvedValue(responseStub({ items: [] }));
    vi.stubGlobal("fetch", fetchMock);
    setCsrfToken("should-not-be-sent");

    await apiRequest("/origins");

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(init.method).toBe("GET");
    expect(init.headers).not.toHaveProperty("X-CSRF-Token");
    expect(init.body).toBeUndefined();
  });

  it("把后端中文 detail 转成 ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(responseStub({ detail: "请先登录后再继续。" }, 401)),
    );

    await expect(apiRequest("/auth/me")).rejects.toMatchObject({
      name: "ApiError",
      status: 401,
      message: "请先登录后再继续。",
    });
  });

  it("网络错误时给出可操作的中文提示", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const error = await apiRequest("/origins").catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as ApiError).message).toContain("无法连接到后端服务");
  });

  it("204 无内容响应返回 undefined", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: true, status: 204 } as unknown as Response),
    );
    await expect(apiRequest<void>("/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });
});
