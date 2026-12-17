import { afterEach, describe, expect, it, vi } from "vitest";
import { getEnvConfig } from "./env";

describe("getEnvConfig", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("defaults apiTimeoutMs to 45000 when VITE_API_TIMEOUT_MS is unset or invalid", () => {
    vi.stubEnv("VITE_API_TIMEOUT_MS", "");
    expect(getEnvConfig().apiTimeoutMs).toBe(45000);

    vi.stubEnv("VITE_API_TIMEOUT_MS", "0");
    expect(getEnvConfig().apiTimeoutMs).toBe(45000);

    vi.stubEnv("VITE_API_TIMEOUT_MS", "-100");
    expect(getEnvConfig().apiTimeoutMs).toBe(45000);

    vi.stubEnv("VITE_API_TIMEOUT_MS", "invalid");
    expect(getEnvConfig().apiTimeoutMs).toBe(45000);
  });

  it("parses explicit VITE_API_TIMEOUT_MS and strips trailing slashes from base URL", () => {
    vi.stubEnv("VITE_API_BASE_URL", "https://api.stillroom.example///");
    vi.stubEnv("VITE_API_TIMEOUT_MS", "30000");

    const config = getEnvConfig();
    expect(config.apiBaseUrl).toBe("https://api.stillroom.example");
    expect(config.apiTimeoutMs).toBe(30000);
  });
});
