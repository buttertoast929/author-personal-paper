import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useSystemStore } from "./system";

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

beforeEach(() => {
  setActivePinia(createPinia());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("系统状态仓库", () => {
  it("从空闲进入就绪状态并保存健康检查结果", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(responseStub(healthyPayload)));
    const store = useSystemStore();

    expect(store.state).toBe("idle");
    expect(store.isBusy).toBe(true);

    await store.refresh();

    expect(store.state).toBe("ready");
    expect(store.isBusy).toBe(false);
    expect(store.health?.database.dialect).toBe("sqlite");
    expect(store.errorMessage).toBe("");
  });

  it("失败时清空旧健康数据并允许再次重试", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(responseStub(healthyPayload));
    vi.stubGlobal("fetch", fetchMock);
    const store = useSystemStore();

    await store.refresh();
    expect(store.state).toBe("error");
    expect(store.health).toBeNull();
    expect(store.errorMessage).toContain("无法连接到后端服务");

    await store.refresh();
    expect(store.state).toBe("ready");
    expect(store.errorMessage).toBe("");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
