import { getEnvConfig } from "../lib/env";
import type { ApiErrorDetail, ApiErrorResponse } from "../types/api";

export interface ApiClientErrorOptions {
  status: number | null;
  code: string;
  message: string;
  details?: ApiErrorDetail[];
  isNetworkError?: boolean;
  isTimeout?: boolean;
}

export class ApiClientError extends Error {
  readonly status: number | null;
  readonly code: string;
  readonly details: ApiErrorDetail[];
  readonly isNetworkError: boolean;
  readonly isTimeout: boolean;

  constructor(options: ApiClientErrorOptions) {
    super(options.message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code;
    this.details = options.details ?? [];
    this.isNetworkError = options.isNetworkError ?? false;
    this.isTimeout = options.isTimeout ?? false;
  }
}

export interface ApiClientConfig {
  baseUrl: string;
  timeoutMs: number;
  fetchImpl?: typeof fetch;
}

export interface RequestOptions {
  signal?: AbortSignal;
  headers?: Record<string, string>;
}

const HTTP_STATUS_FALLBACKS: Record<number, { code: string; message: string }> = {
  400: { code: "BAD_REQUEST", message: "The request could not be processed." },
  404: { code: "NOT_FOUND", message: "The requested record was not found." },
  409: { code: "CONFLICT", message: "This action conflicts with the current state." },
  422: { code: "VALIDATION_ERROR", message: "Please check the submitted fields." },
  500: { code: "INTERNAL_ERROR", message: "Unexpected server error. Please try again." },
  502: { code: "BAD_GATEWAY", message: "Unable to complete the request right now." },
  503: { code: "SERVICE_UNAVAILABLE", message: "Service is temporarily unavailable." },
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isErrorDetail(value: unknown): value is ApiErrorDetail {
  return (
    isRecord(value) &&
    typeof value.field === "string" &&
    typeof value.message === "string" &&
    typeof value.type === "string"
  );
}

function parseStandardErrorResponse(payload: unknown): ApiErrorResponse | null {
  if (!isRecord(payload) || !isRecord(payload.error)) {
    return null;
  }
  const { code, message, details } = payload.error;
  if (typeof code !== "string" || typeof message !== "string") {
    return null;
  }
  const parsedDetails = Array.isArray(details)
    ? details.filter(isErrorDetail)
    : [];
  return {
    error: {
      code,
      message,
      details: parsedDetails,
    },
  };
}

function joinUrl(baseUrl: string, path: string): string {
  const normalizedBase = baseUrl.replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${normalizedBase}${normalizedPath}`;
}

function isAbortError(error: unknown): boolean {
  return (
    (error instanceof Error || error instanceof DOMException) &&
    error.name === "AbortError"
  );
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  const fallback = HTTP_STATUS_FALLBACKS[response.status] ?? {
    code: `HTTP_${response.status}`,
    message: "Request failed. Please try again.",
  };
  let rawText = "";
  try {
    rawText = await response.text();
  } catch {
    return new ApiClientError({
      status: response.status,
      code: fallback.code,
      message: fallback.message,
    });
  }
  if (!rawText) {
    return new ApiClientError({
      status: response.status,
      code: fallback.code,
      message: fallback.message,
    });
  }
  try {
    const parsedJson: unknown = JSON.parse(rawText);
    const standardError = parseStandardErrorResponse(parsedJson);
    if (standardError) {
      return new ApiClientError({
        status: response.status,
        code: standardError.error.code,
        message: standardError.error.message,
        details: standardError.error.details,
      });
    }
  } catch {
    return new ApiClientError({
      status: response.status,
      code: fallback.code,
      message: fallback.message,
    });
  }
  return new ApiClientError({
    status: response.status,
    code: fallback.code,
    message: fallback.message,
  });
}

export function createApiClient(config: ApiClientConfig) {
  const fetchFn = config.fetchImpl ?? fetch;

  async function request<TResponse>(
    method: "GET" | "POST" | "PATCH" | "PUT" | "DELETE",
    path: string,
    body?: unknown,
    options?: RequestOptions
  ): Promise<TResponse> {
    const controller = new AbortController();
    const externalSignal = options?.signal;
    const onExternalAbort = () => controller.abort();
    if (externalSignal) {
      if (externalSignal.aborted) {
        controller.abort();
      } else {
        externalSignal.addEventListener("abort", onExternalAbort, { once: true });
      }
    }
    const timeoutId = setTimeout(() => controller.abort(), config.timeoutMs);

    const headers: Record<string, string> = {
      Accept: "application/json",
      ...options?.headers,
    };
    const requestInit: RequestInit = {
      method,
      headers,
      signal: controller.signal,
    };
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      requestInit.body = JSON.stringify(body);
    }

    let response: Response;
    try {
      response = await fetchFn(joinUrl(config.baseUrl, path), requestInit);
    } catch (error) {
      clearTimeout(timeoutId);
      if (externalSignal) {
        externalSignal.removeEventListener("abort", onExternalAbort);
      }
      if (isAbortError(error)) {
        throw new ApiClientError({
          status: null,
          code: "REQUEST_TIMEOUT",
          message: "The server took too long to respond. Please try again.",
          isTimeout: true,
        });
      }
      throw new ApiClientError({
        status: null,
        code: "NETWORK_ERROR",
        message: "Unable to reach the server. Check your connection and retry.",
        isNetworkError: true,
      });
    }

    clearTimeout(timeoutId);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    if (response.status === 204) {
      return undefined as TResponse;
    }

    const rawText = await response.text();
    if (!rawText) {
      return undefined as TResponse;
    }
    try {
      return JSON.parse(rawText) as TResponse;
    } catch {
      throw new ApiClientError({
        status: response.status,
        code: "INVALID_JSON",
        message: "Received an invalid response from the server.",
      });
    }
  }

  return {
    get<TResponse>(path: string, options?: RequestOptions): Promise<TResponse> {
      return request<TResponse>("GET", path, undefined, options);
    },
    post<TResponse, TBody = undefined>(
      path: string,
      body?: TBody,
      options?: RequestOptions
    ): Promise<TResponse> {
      return request<TResponse>("POST", path, body, options);
    },
    patch<TResponse, TBody = undefined>(
      path: string,
      body?: TBody,
      options?: RequestOptions
    ): Promise<TResponse> {
      return request<TResponse>("PATCH", path, body, options);
    },
  };
}

const envConfig = getEnvConfig();

export const apiClient = createApiClient({
  baseUrl: envConfig.apiBaseUrl,
  timeoutMs: envConfig.apiTimeoutMs,
});
