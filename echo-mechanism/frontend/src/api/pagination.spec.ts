import { afterEach, describe, expect, it, vi } from "vitest";

import { fetchAllPages } from "./pagination";

function responseStub(payload: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: vi.fn().mockResolvedValue(payload),
  } as unknown as Response;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("fetchAllPages", () => {
  it("按 total/limit/offset 取完所有分页并保留顺序", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        calls.push(url);
        const parsed = new URL(url, "http://127.0.0.1");
        const offset = Number(parsed.searchParams.get("offset"));
        expect(parsed.searchParams.get("limit")).toBe("2");
        return responseStub({
          items: offset < 4 ? [{ id: offset }, { id: offset + 1 }] : [{ id: 4 }],
          total: 5,
          limit: 2,
          offset,
        });
      }),
    );

    const items = await fetchAllPages<{ id: number }>("/echoes/mine", 2);

    expect(items.map((item) => item.id)).toEqual([0, 1, 2, 3, 4]);
    expect(calls).toEqual([
      "/api/v1/echoes/mine?limit=2&offset=0",
      "/api/v1/echoes/mine?limit=2&offset=2",
      "/api/v1/echoes/mine?limit=2&offset=4",
    ]);
  });

  it("total 小于实际数据或最后返回空页时停止，不无限请求", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input), "http://127.0.0.1");
      const offset = Number(url.searchParams.get("offset"));
      if (offset === 0) return responseStub({ items: [{ id: 1 }, { id: 2 }], total: 2, limit: 2, offset });
      return responseStub({ items: [], total: 2, limit: 2, offset });
    });
    vi.stubGlobal("fetch", fetchMock);
    expect(await fetchAllPages<{ id: number }>("/origins/mine", 2)).toHaveLength(2);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const alwaysEmpty = vi.fn(async () =>
      responseStub({ items: [], total: 10, limit: 2, offset: 0 }),
    );
    vi.stubGlobal("fetch", alwaysEmpty);
    expect(await fetchAllPages<{ id: number }>("/echoes/mine", 2)).toEqual([]);
    expect(alwaysEmpty).toHaveBeenCalledTimes(1);
  });

  it("异常 total 导致超过安全页数上限时明确报错，而非无限加载", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        responseStub({ items: [{ id: 1 }], total: 9999, limit: 1, offset: 0 }),
      ),
    );
    await expect(fetchAllPages("/echoes/mine", 1, 2)).rejects.toThrow("安全加载上限");
  });
});
