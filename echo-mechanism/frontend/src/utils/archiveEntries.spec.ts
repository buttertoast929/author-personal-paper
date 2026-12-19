import { describe, expect, it } from "vitest";

import type { ArchivePermissions } from "@/api/types";
import {
  ARCHIVE_PERMISSION_OPTIONS,
  archiveAuthorizationStatusLabel,
  emptyArchivePermissions,
  enabledArchivePermissions,
  originAuthorizationCoarseLabel,
} from "@/utils/archiveEntries";

function granted(keys: (keyof ArchivePermissions)[]): ArchivePermissions {
  const permissions = emptyArchivePermissions();
  for (const key of keys) permissions[key] = true;
  return permissions;
}

describe("档案授权与原声授权状态显示（Alpha-L01 回归）", () => {
  it("未授权不虚构任何已授权权限", () => {
    expect(archiveAuthorizationStatusLabel("missing")).toBe("未登记授权");
    expect(archiveAuthorizationStatusLabel("pending")).toBe("授权待确认");
    expect(archiveAuthorizationStatusLabel("rejected")).toBe("授权已拒绝");
    expect(enabledArchivePermissions(emptyArchivePermissions())).toEqual([]);
    expect(originAuthorizationCoarseLabel("missing")).toBe("未登记原声授权");
    expect(originAuthorizationCoarseLabel("pending")).toBe("原声授权待确认");
  });

  it("仅公开展示授权只显示真实启用的公开展示 scope", () => {
    const permissions = granted(["public_display"]);
    expect(enabledArchivePermissions(permissions)).toEqual(["公开展示"]);
    expect(archiveAuthorizationStatusLabel("partially_granted", permissions)).toBe(
      "部分授权（1/8 项）",
    );
  });

  it("部分授权按实际布尔权限计数，不根据 coarse 状态推断全部", () => {
    const permissions = granted(["internal_view", "public_display", "generate_origin"]);
    expect(archiveAuthorizationStatusLabel("partially_granted", permissions)).toBe(
      "部分授权（3/8 项）",
    );
    expect(archiveAuthorizationStatusLabel("granted", permissions)).toBe(
      "部分授权（3/8 项）",
    );
    expect(archiveAuthorizationStatusLabel("granted")).toBe(
      "已登记授权，具体范围请查看详情",
    );
  });

  it("模型支持的完整授权才显示全部 8 项", () => {
    const permissions = granted(ARCHIVE_PERMISSION_OPTIONS.map((option) => option.key));
    expect(enabledArchivePermissions(permissions)).toHaveLength(8);
    expect(archiveAuthorizationStatusLabel("granted", permissions)).toBe(
      "已授权（全部 8 项）",
    );
    expect(archiveAuthorizationStatusLabel("partially_granted", permissions)).toBe(
      "已授权（全部 8 项）",
    );
  });

  it("撤回后的授权记录仍能显示已撤回", () => {
    expect(archiveAuthorizationStatusLabel("revoked")).toBe("已撤回");
    expect(originAuthorizationCoarseLabel("revoked")).toBe("原声授权已撤回");
    expect(originAuthorizationCoarseLabel("expired")).toBe("原声授权已过期");
  });

  it("档案 8 项授权与原声 coarse 授权范围不同，原声 granted 不显示成档案全部 8 项", () => {
    const archivePartial = granted(["public_display", "generate_origin"]);
    const originLabel = originAuthorizationCoarseLabel("granted");
    expect(archiveAuthorizationStatusLabel("partially_granted", archivePartial)).toBe(
      "部分授权（2/8 项）",
    );
    expect(originLabel).toBe("已登记原声授权，具体范围请查看原声详情");
    expect(originLabel).not.toContain("全部 8 项");
  });
});
