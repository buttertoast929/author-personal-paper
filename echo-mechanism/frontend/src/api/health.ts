export interface DatabaseHealth {
  status: "ok" | "error";
  dialect: string | null;
  schema_revision: string | null;
  detail: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  checked_at: string;
  database: DatabaseHealth;
}

export class HealthRequestError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "HealthRequestError";
  }
}

function isHealthResponse(value: unknown): value is HealthResponse {
  if (typeof value !== "object" || value === null) return false;
  const candidate = value as Partial<HealthResponse>;
  const database = candidate.database;
  return (
    (candidate.status === "ok" || candidate.status === "degraded") &&
    typeof candidate.service === "string" &&
    typeof candidate.version === "string" &&
    typeof candidate.checked_at === "string" &&
    typeof database === "object" &&
    database !== null &&
    (database.status === "ok" || database.status === "error")
  );
}

function apiUrl(path: string): string {
  const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
  return `${baseUrl}${path}`;
}

export async function fetchHealth(timeoutMs = 6000): Promise<HealthResponse> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(apiUrl("/api/v1/health"), {
      headers: { Accept: "application/json" },
      signal: controller.signal,
    });

    let payload: unknown;
    try {
      payload = await response.json();
    } catch {
      throw new HealthRequestError("后端返回的内容无法读取，请稍后重试。");
    }

    if (!response.ok) {
      const detail =
        isHealthResponse(payload) && typeof payload.database.detail === "string"
          ? payload.database.detail
          : `后端暂时无法提供服务（状态码 ${response.status}）。`;
      throw new HealthRequestError(detail);
    }

    if (!isHealthResponse(payload) || payload.status !== "ok") {
      throw new HealthRequestError("后端返回了无法识别的数据，请确认前端与后端版本一致。");
    }
    return payload;
  } catch (error) {
    if (error instanceof HealthRequestError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new HealthRequestError("等待后端回应超时，请确认后端服务已启动。");
    }
    throw new HealthRequestError(
      "无法连接到后端服务，请确认后端已在 127.0.0.1:8000 启动。",
    );
  } finally {
    window.clearTimeout(timeout);
  }
}
