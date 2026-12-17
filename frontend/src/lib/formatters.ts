import { ApiClientError } from "../services/apiClient";

export function toClientError(
  error: unknown,
  fallbackMessage: string
): ApiClientError {
  if (error instanceof ApiClientError) {
    return error;
  }
  return new ApiClientError({
    status: null,
    code: "UNKNOWN_ERROR",
    message: fallbackMessage,
  });
}

export function formatUtcTimestamp(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) {
    return isoTimestamp;
  }
  const iso = parsed.toISOString();
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)} UTC`;
}
