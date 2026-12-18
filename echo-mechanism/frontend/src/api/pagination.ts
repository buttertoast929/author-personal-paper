import { apiRequest } from "./client";

export interface OffsetPage<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

/**
 * 按 total/limit/offset 取完所有分页。
 *
 * “我的原声/回声/时间胶囊/授权”原先固定只取第一页，超过 50/100 条后的记录无法到达。
 * 这里逐页读取全部（有安全页数上限，避免服务端 total 异常时无限请求）。
 */
export async function fetchAllPages<T>(
  path: string,
  pageSize = 100,
  maxPages = 200,
): Promise<T[]> {
  const all: T[] = [];
  const separator = path.includes("?") ? "&" : "?";
  let offset = 0;
  for (let pageNumber = 0; pageNumber < maxPages; pageNumber += 1) {
    const page = await apiRequest<OffsetPage<T>>(
      `${path}${separator}limit=${pageSize}&offset=${offset}`,
    );
    all.push(...page.items);
    const nextOffset = offset + page.items.length;
    if (page.items.length === 0 || nextOffset >= page.total) return all;
    if (nextOffset <= offset) return all;
    offset = nextOffset;
  }
  throw new Error(`列表超过 ${maxPages * pageSize} 条的安全加载上限，请缩小范围或联系管理员。`);
}
