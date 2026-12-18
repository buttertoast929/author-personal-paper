import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchHealth, HealthRequestError } from "./health";

const healthyPayload = {
  status: "ok",
  service: "回声机制 API",
  version: "0.4.0",
  checked_at: "2026-12-17T12:00:00Z",
  database: {
    status: "ok",
    dialect: "sqlite",
    schema_revision: "0004_archive_import",
    detail: null,
  },
};

function responseStub(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("fetchHealth", () => {
  it("读取后端健康检查并返回经过校验的数据", async () => {
    const fetchMock = vi.fn().mockResolvedValue(responseStub(healthyPayload));
    vi.stubGlobal("fetch", fetchMock);

    const result = await fetchHealth();

    expect(result.status).toBe("ok");
    expect(result.database.schema_revision).toBe("0004_archive_import");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/health",
      expect.objectContaining({ headers: { Accept: "application/json" } }),
    );
  });

  it("数据库未迁移时显示后端给出的可操作提示", async () => {
    const degraded = {
      ...healthyPayload,
      status: "degraded",
      database: {
        status: "error",
        dialect: "sqlite",
        schema_revision: null,
        detail: "数据库迁移版本与当前程序不匹配，请运行数据库迁移。",
      },
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(responseStub(degraded, 503)));

    await expect(fetchHealth()).rejects.toThrow(
      "数据库迁移版本与当前程序不匹配，请运行数据库迁移。",
    );
  });

  it("后端没有启动时给出中文排查提示", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const request = fetchHealth();

    await expect(request).rejects.toBeInstanceOf(HealthRequestError);
    await expect(request).rejects.toThrow("无法连接到后端服务");
  });

  it("拒绝结构不完整或状态异常的成功响应", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(responseStub({ status: "ok" })));

    await expect(fetchHealth()).rejects.toThrow("无法识别的数据");
  });
});
