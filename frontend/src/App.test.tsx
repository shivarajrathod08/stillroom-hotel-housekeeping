import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { apiClient } from "./services/apiClient";

describe("App shell and routing", () => {
  beforeEach(() => {
    window.history.replaceState({}, "", "/");
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "get").mockImplementation(async (path: string) => {
      if (path.startsWith("/api/v1/guest-requests")) {
        return { items: [], total: 0, limit: 100, offset: 0 };
      }
      if (path === "/api/v1/rooms") {
        return [];
      }
      return { rooms: [] };
    });
  });

  it("renders Stillroom application shell with primary navigation", async () => {
    render(<App />);

    expect(screen.getByText("Stillroom")).toBeInTheDocument();

    const primaryNav = screen.getByRole("navigation", {
      name: "Primary navigation",
    });
    expect(
      within(primaryNav).getByRole("link", { name: "Housekeeping Board" })
    ).toBeInTheDocument();
    expect(
      within(primaryNav).getByRole("link", { name: "Guest Requests" })
    ).toBeInTheDocument();
    expect(await screen.findByText("No rooms available")).toBeInTheDocument();
  });

  it("renders the Housekeeping Board route at /", async () => {
    window.history.replaceState({}, "", "/");
    render(<App />);

    expect(
      screen.getByRole("heading", { name: "Housekeeping Board" })
    ).toBeInTheDocument();
    const boardLinks = screen.getAllByRole("link", {
      name: "Housekeeping Board",
    });
    expect(boardLinks[0]).toHaveAttribute("aria-current", "page");
    expect(await screen.findByText("No rooms available")).toBeInTheDocument();
  });

  it("renders the Guest Requests route at /guest-requests", async () => {
    window.history.replaceState({}, "", "/guest-requests");
    render(<App />);

    expect(
      screen.getByRole("heading", { name: "Guest Requests" })
    ).toBeInTheDocument();
    const requestLinks = screen.getAllByRole("link", {
      name: "Guest Requests",
    });
    expect(requestLinks[0]).toHaveAttribute("aria-current", "page");
    expect(
      await screen.findByRole("heading", { name: "No guest requests yet" })
    ).toBeInTheDocument();
  });

  it("navigates between Housekeeping Board and Guest Requests views", async () => {
    const user = userEvent.setup();
    render(<App />);

    const primaryNav = screen.getByRole("navigation", {
      name: "Primary navigation",
    });
    await user.click(
      within(primaryNav).getByRole("link", { name: "Guest Requests" })
    );

    expect(window.location.pathname).toBe("/guest-requests");
    expect(
      screen.getByRole("heading", { name: "Guest Requests" })
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { name: "No guest requests yet" })
    ).toBeInTheDocument();

    await user.click(
      within(primaryNav).getByRole("link", { name: "Housekeeping Board" })
    );

    expect(window.location.pathname).toBe("/");
    expect(
      screen.getByRole("heading", { name: "Housekeeping Board" })
    ).toBeInTheDocument();
    expect(await screen.findByText("No rooms available")).toBeInTheDocument();
  });

  it("renders a safe fallback view with return link for unknown routes", async () => {
    const user = userEvent.setup();
    window.history.replaceState({}, "", "/unknown-area");
    render(<App />);

    expect(
      screen.getByRole("heading", { name: "Page not found" })
    ).toBeInTheDocument();

    await user.click(
      screen.getByRole("link", { name: "Return to Housekeeping Board" })
    );
    expect(window.location.pathname).toBe("/");
    expect(
      screen.getByRole("heading", { name: "Housekeeping Board" })
    ).toBeInTheDocument();
    expect(await screen.findByText("No rooms available")).toBeInTheDocument();
  });
});
