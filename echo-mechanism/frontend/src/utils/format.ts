import type { ContentTime, Visibility } from "@/api/types";

const DATE_TIME_OPTIONS: Intl.DateTimeFormatOptions = {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
};

export function formatDateTime(value: string | null | undefined, timeZone = "Asia/Shanghai"): string {
  if (!value) return "未记录";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  try {
    return new Intl.DateTimeFormat("zh-CN", { ...DATE_TIME_OPTIONS, timeZone }).format(date);
  } catch {
    return new Intl.DateTimeFormat("zh-CN", DATE_TIME_OPTIONS).format(date);
  }
}

export function formatHistoricalTime(value: ContentTime): string {
  if (value.precision === "unknown") return "时间不详";
  if (value.precision === "year") return `${value.year} 年`;
  if (value.precision === "month") return `${value.year} 年 ${value.month} 月`;
  return `${value.year} 年 ${value.month} 月 ${value.day} 日`;
}

export function toLocalInput(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const offset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

export function fromLocalInput(value: string): string | null {
  if (!value.trim()) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toISOString();
}

const MODERATION: Record<string, string> = {
  pending: "待审核",
  approved: "审核通过",
  rejected: "未通过",
  changes_requested: "需修改",
};

const AUTHORIZATION: Record<string, string> = {
  missing: "未授权",
  pending: "授权待确认",
  granted: "已授权",
  revoked: "已撤回",
  expired: "已过期",
};

export const VISIBILITY_LABEL: Record<Visibility, string> = {
  private: "私有",
  selected: "指定成员",
  public: "公开",
};

export function moderationLabel(status: string): string {
  return MODERATION[status] ?? status;
}

export function authorizationLabel(status: string): string {
  return AUTHORIZATION[status] ?? status;
}

export function visibilityLabel(status: string): string {
  return VISIBILITY_LABEL[status as Visibility] ?? status;
}

export function lifecycleLabel(status: string): string {
  const labels: Record<string, string> = {
    active: "有效",
    archived: "已归档",
    withdrawn: "已撤回",
    deleted: "已删除",
  };
  return labels[status] ?? status;
}

export function authorLabel(author: { display_name: string; username: string } | null, anonymous: boolean): string {
  if (anonymous && !author) return "匿名作者";
  if (!author) return "匿名作者";
  return `${author.display_name} · @${author.username}`;
}

export function statusTone(status: string): string {
  if (["approved", "granted", "active", "done"].includes(status)) return "ok";
  if (["rejected", "revoked", "archived"].includes(status)) return "danger";
  if (["pending", "changes_requested", "missing", "expired", "draft", "needs_review"].includes(status)) return "warm";
  return "neutral";
}

export function proofreadLabel(status: string): string {
  const labels: Record<string, string> = {
    missing: "未提供人工校对",
    draft: "校对草稿",
    needs_review: "校对存疑",
    done: "人工校对完成",
  };
  return labels[status] ?? status;
}
