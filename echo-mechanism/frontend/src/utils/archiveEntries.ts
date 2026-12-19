import type { ArchiveEntry, ArchiveEntryType } from "@/api/types";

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
