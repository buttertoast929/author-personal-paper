const STORAGE_KEY = "echo-mechanism:recent-origin-views";
export const RECENT_LOCAL_WINDOW_HOURS = 72;
const MAX_ENTRIES = 80;

interface RecentView {
  id: string;
  viewedAt: number;
}

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

function readEntries(): RecentView[] {
  const target = storage();
  if (!target) return [];
  try {
    const raw = JSON.parse(target.getItem(STORAGE_KEY) ?? "[]") as unknown;
    if (!Array.isArray(raw)) return [];
    return raw.filter(
      (item): item is RecentView =>
        typeof item === "object" &&
        item !== null &&
        typeof (item as RecentView).id === "string" &&
        typeof (item as RecentView).viewedAt === "number",
    );
  } catch {
    return [];
  }
}

function writeEntries(entries: RecentView[]): void {
  const target = storage();
  if (!target) return;
  try {
    target.setItem(STORAGE_KEY, JSON.stringify(entries.slice(0, MAX_ENTRIES)));
  } catch {
    // 隐私模式或存储已满时只失去本地去重，不影响页面与权限。
  }
}

/** 返回近期浏览过的公开原声 ID，较新的在前。 */
export function getRecentOriginIds(
  windowHours = RECENT_LOCAL_WINDOW_HOURS,
  now = Date.now(),
): string[] {
  const cutoff = now - windowHours * 3600 * 1000;
  return readEntries()
    .filter((item) => item.viewedAt > cutoff)
    .sort((a, b) => b.viewedAt - a.viewedAt)
    .map((item) => item.id);
}

/** 打开公开原声详情时记入本地近期浏览；不记录任何正文或身份信息。 */
export function rememberOriginView(originId: string, now = Date.now()): void {
  const cutoff = now - RECENT_LOCAL_WINDOW_HOURS * 3600 * 1000;
  const entries = readEntries().filter(
    (item) => item.id !== originId && item.viewedAt > cutoff,
  );
  entries.unshift({ id: originId, viewedAt: now });
  writeEntries(entries);
}

export function clearRecentOriginViews(): void {
  const target = storage();
  if (!target) return;
  try {
    target.removeItem(STORAGE_KEY);
  } catch {
    // 忽略存储被禁用的环境。
  }
}

export const recentViewStorageKey = STORAGE_KEY;
