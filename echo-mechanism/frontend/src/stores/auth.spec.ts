import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setCsrfToken } from "@/api/client";
import type { SessionResponse } from "@/api/types";

import { useAuthStore } from "./auth";

const user = {
  id: "11111111-1111-1111-1111-111111111111",
  email: "reader@example.test",
  username: "test_reader",
  display_name: "虚构读者",
  role: "user" as const,
  timezone: "Asia/Shanghai",
  bio: null,
  is_active: true,
  created_at: "2026-12-18T08:00:00Z",
};

const session: SessionResponse = { user, csrf_token: "csrf-from-server" };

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
  setCsrfToken(null);
});

describe("auth store", () => {
  it("恢复会话后把 CSRF 令牌带到写请求，并更新个人资料", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, _init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) return responseStub(session);
      if (url.endsWith("/users/me")) {
        return responseStub({ ...user, display_name: "修改后的虚构读者" });
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const auth = useAuthStore();

    await auth.restore();

    expect(auth.initialized).toBe(true);
    expect(auth.isAuthenticated).toBe(true);
    expect(auth.user?.username).toBe("test_reader");
    expect(auth.csrfToken).toBe("csrf-from-server");

    await auth.updateProfile({ display_name: "修改后的虚构读者" });
    expect(auth.user?.display_name).toBe("修改后的虚构读者");
    const lastCall = fetchMock.mock.calls[1];
    expect(String(lastCall?.[0])).toBe("/api/v1/users/me");
    expect(lastCall?.[1]?.method).toBe("PATCH");
    expect(lastCall?.[1]?.headers).toMatchObject({ "X-CSRF-Token": "csrf-from-server" });
  });

  it("未登录的 401 不显示错误，只标记会话已检查", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(responseStub({ detail: "请先登录后再继续。" }, 401)),
    );
    const auth = useAuthStore();

    await auth.restore();

    expect(auth.initialized).toBe(true);
    expect(auth.isAuthenticated).toBe(false);
    expect(auth.restoreError).toBe("");
    expect(auth.csrfToken).toBe("");
  });

  it("登录保存会话，退出时发送 CSRF 并清空本地状态", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/login")) return responseStub(session);
      if (url.endsWith("/auth/logout")) {
        expect(init?.headers).toMatchObject({ "X-CSRF-Token": "csrf-from-server" });
        return responseStub(null, 204);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const auth = useAuthStore();

    await auth.login("reader@example.test", "FictionalPass123!");
    expect(auth.isAuthenticated).toBe(true);
    expect(auth.user?.email).toBe("reader@example.test");

    await auth.logout();
    expect(auth.isAuthenticated).toBe(false);
    expect(auth.user).toBeNull();
    expect(auth.csrfToken).toBe("");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("登录失败时保留未登录状态并抛出服务端中文原因", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(responseStub({ detail: "邮箱或密码不正确。" }, 401)),
    );
    const auth = useAuthStore();

    await expect(auth.login("reader@example.test", "wrong")).rejects.toThrow(
      "邮箱或密码不正确。",
    );
    expect(auth.isAuthenticated).toBe(false);
    expect(auth.user).toBeNull();
  });

  it("退出接口失败时保留登录态并抛出错误，不能假装已退出", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/login")) return responseStub(session);
      if (url.endsWith("/auth/logout")) {
        return responseStub({ detail: "后端暂时无法完成退出，请稍后再试。" }, 503);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const auth = useAuthStore();
    await auth.login("reader@example.test", "FictionalPass123!");

    await expect(auth.logout()).rejects.toThrow("后端暂时无法完成退出");

    expect(auth.isAuthenticated).toBe(true);
    expect(auth.user?.username).toBe("test_reader");
    expect(auth.csrfToken).toBe("csrf-from-server");
  });

  it("退出接口返回 401 时只清理已确认失效的本地会话", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/login")) return responseStub(session);
      if (url.endsWith("/auth/logout")) {
        return responseStub({ detail: "请先登录后再继续。" }, 401);
      }
      throw new Error(`unexpected ${url}`);
    });
    vi.stubGlobal("fetch", fetchMock);
    const auth = useAuthStore();
    await auth.login("reader@example.test", "FictionalPass123!");

    await auth.logout();

    expect(auth.isAuthenticated).toBe(false);
    expect(auth.user).toBeNull();
    expect(auth.csrfToken).toBe("");
  });
});
