import type {
  ArchiveEntry,
  ArchiveEntryType,
  ArchivePermissions,
} from "@/api/types";

export const ARCHIVE_ENTRY_TYPE_OPTIONS: { value: ArchiveEntryType; label: string }[] = [
  { value: "handwritten_note", label: "手写便条" },
  { value: "long_text", label: "长文/日记" },
  { value: "letter", label: "书信" },
  { value: "drawing", label: "绘画/涂鸦" },
  { value: "photo_caption", label: "照片与题注" },
  { value: "mixed", label: "混合内容" },
  { value: "other", label: "其他" },
];

export function archiveEntryTypeLabel(value: string): string {
  return ARCHIVE_ENTRY_TYPE_OPTIONS.find((item) => item.value === value)?.label ?? value;
}

export function archiveEntrySourceLabel(entry: ArchiveEntry): string {
  return entry.sources
    .slice()
    .sort((a, b) => a.ordinal - b.ordinal)
    .map((source) =>
      source.region_ordinal
        ? `${source.archive_page_code} · 分区 #${source.region_ordinal}`
        : `${source.archive_page_code} · 整页`,
    )
    .join("；");
}

export const ARCHIVE_PERMISSION_OPTIONS: {
  key: keyof ArchivePermissions;
  label: string;
  hint: string;
}[] = [
  { key: "digital_save", label: "数字化保存", hint: "保存扫描/数字化备份与元数据" },
  { key: "internal_view", label: "内部查看", hint: "仅授权内部整理或馆藏人员查看" },
  { key: "public_display", label: "公开展示", hint: "允许公开展示经审核的指定文本/图片；不是自动公开" },
  { key: "generate_origin", label: "生成原声", hint: "允许以条目内容起草 Echo 原声；仍需独立审核/授权检查" },
  { key: "allow_echo", label: "他人回应", hint: "允许其他人在符合规则时创建回声" },
  { key: "allow_recommendation", label: "随机推荐", hint: "允许进入符合公开条件的推荐/随机展示候选" },
  { key: "allow_download", label: "下载", hint: "允许下载获准公开的附件/展示版本" },
  { key: "external_ai", label: "外部 AI 处理", hint: "仅记录许可；当前没有调用任何外部 AI 功能" },
];

export function emptyArchivePermissions(): ArchivePermissions {
  return {
    digital_save: false,
    internal_view: false,
    public_display: false,
    generate_origin: false,
    allow_echo: false,
    allow_recommendation: false,
    allow_download: false,
    external_ai: false,
  };
}

/**
 * 档案 8 项授权的显示标签。
 *
 * granted 必须结合实际 permissions 显示，不能只凭 coarse 状态声称“全部 8 项”。
 * 旧数据/调用方若没有提供细粒度权限，也只显示“已登记授权”，不推断具体范围。
 */
export function archiveAuthorizationStatusLabel(
  status: string,
  permissions?: ArchivePermissions,
): string {
  if (status === "granted") {
    if (!permissions) return "已登记授权，具体范围请查看详情";
    const enabledCount = enabledArchivePermissions(permissions).length;
    if (enabledCount === 8) return "已授权（全部 8 项）";
    if (enabledCount > 0) return `部分授权（${enabledCount}/8 项）`;
    return "已登记授权，未勾选具体权限";
  }
  if (status === "partially_granted" && permissions) {
    const enabledCount = enabledArchivePermissions(permissions).length;
    if (enabledCount === 8) return "已授权（全部 8 项）";
    if (enabledCount > 0) return `部分授权（${enabledCount}/8 项）`;
    return "已登记授权，未勾选具体权限";
  }
  const labels: Record<string, string> = {
    missing: "未登记授权",
    pending: "授权待确认",
    partially_granted: "部分授权",
    rejected: "授权已拒绝",
    revoked: "已撤回",
    expired: "已过期",
  };
  return labels[status] ?? status;
}

/**
 * 原声自身的粗粒度 authorization_status 与档案 8 项授权是两个模型。
 * API 这里只提供 coarse 状态，不据此推断原声登记了哪些 scope。
 */
export function originAuthorizationCoarseLabel(status: string): string {
  const labels: Record<string, string> = {
    missing: "未登记原声授权",
    pending: "原声授权待确认",
    granted: "已登记原声授权，具体范围请查看原声详情",
    revoked: "原声授权已撤回",
    expired: "原声授权已过期",
  };
  return labels[status] ?? `原声授权状态：${status}`;
}

export function enabledArchivePermissions(
  permissions: ArchivePermissions,
): string[] {
  return ARCHIVE_PERMISSION_OPTIONS.filter(
    (option) => permissions[option.key],
  ).map((option) => option.label);
}
