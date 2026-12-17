const DEFAULT_API_TIMEOUT_MS = 45000;

export interface FrontendEnvConfig {
  apiBaseUrl: string;
  apiTimeoutMs: number;
}

function normalizeBaseUrl(rawUrl: string | undefined): string {
  const trimmed = (rawUrl ?? "").trim();
  if (trimmed) {
    return trimmed.replace(/\/+$/, "");
  }
  if (import.meta.env.DEV) {
    return "http://localhost:8000";
  }
  return "";
}

function parseTimeoutMs(rawTimeout: string | undefined): number {
  const parsed = Number(rawTimeout);
  if (Number.isFinite(parsed) && parsed > 0) {
    return Math.floor(parsed);
  }
  return DEFAULT_API_TIMEOUT_MS;
}

export function getEnvConfig(): FrontendEnvConfig {
  return {
    apiBaseUrl: normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL),
    apiTimeoutMs: parseTimeoutMs(import.meta.env.VITE_API_TIMEOUT_MS),
  };
}
