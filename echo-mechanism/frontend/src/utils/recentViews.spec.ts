import { beforeEach, describe, expect, it } from "vitest";

import {
  RECENT_LOCAL_WINDOW_HOURS,
  clearRecentOriginViews,
  getRecentOriginIds,
  rememberOriginView,
} from "./recentViews";

beforeEach(() => {
  window.localStorage.clear();
});

describe("recentViews", () => {
  it("记录并返回最近的公开原声 ID，较新的排在前面", () => {
    const now = 1_800_000_000_000;
    rememberOriginView("origin-a", now - 30_000);
    rememberOriginView("origin-b", now - 10_000);
    rememberOriginView("origin-a", now);

    expect(getRecentOriginIds(RECENT_LOCAL_WINDOW_HOURS, now)).toEqual([
      "origin-a",
      "origin-b",
    ]);
    expect(getRecentOriginIds(RECENT_LOCAL_WINDOW_HOURS, now)).toHaveLength(2);
  });

  it("超过近期窗口的浏览不再参与去重，清除后列表为空", () => {
    const now = 1_800_000_000_000;
    rememberOriginView("old-origin", now - 73 * 3600 * 1000);
    rememberOriginView("fresh-origin", now - 1000);

    expect(getRecentOriginIds(72, now)).toEqual(["fresh-origin"]);
    clearRecentOriginViews();
    expect(getRecentOriginIds(72, now)).toEqual([]);
  });

  it("本地数据损坏或不是数组时当作没有浏览记录", () => {
    window.localStorage.setItem("echo-mechanism:recent-origin-views", "{not-json");
    expect(getRecentOriginIds(72)).toEqual([]);
    window.localStorage.setItem("echo-mechanism:recent-origin-views", "{\"id\":\"x\"}");
    expect(getRecentOriginIds(72)).toEqual([]);
  });
});
