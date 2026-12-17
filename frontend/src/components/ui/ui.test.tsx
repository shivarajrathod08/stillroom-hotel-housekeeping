import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Button } from "./Button";
import { EmptyState } from "./EmptyState";
import { ErrorBanner } from "./ErrorBanner";
import { FormField } from "./FormField";
import { SkeletonCard } from "./SkeletonCard";
import { StatusBadge } from "./StatusBadge";

describe("StatusBadge", () => {
  it.each([
    ["OCCUPIED", "Occupied", "occupied"],
    ["DIRTY", "Dirty", "dirty"],
    ["READY", "Ready", "ready"],
    ["PENDING", "Pending", "dirty"],
    ["IN_PROGRESS", "In Progress", "occupied"],
    ["COMPLETED", "Completed", "ready"],
    ["PENDING_REVIEW", "Pending Review", "occupied"],
    ["NEEDS_CLARIFICATION", "Needs Clarification", "dirty"],
    ["APPROVED", "Approved", "ready"],
    ["REJECTED", "Rejected", "error"],
    ["REVIEWED", "Reviewed", "occupied"],
  ] as const)(
    "renders semantic label and tone for %s",
    (status, expectedLabel, expectedTone) => {
      render(<StatusBadge status={status} />);
      const badge = screen.getByText(expectedLabel).closest("[data-status]");
      expect(badge).toHaveAttribute("data-status", status);
      expect(badge).toHaveAttribute("data-tone", expectedTone);
    }
  );
});

describe("Button", () => {
  it("prevents clicks when disabled", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(
      <Button disabled onClick={onClick}>
        Check Out Guest
      </Button>
    );

    const button = screen.getByRole("button", { name: "Check Out Guest" });
    expect(button).toBeDisabled();
    await user.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("sets aria-busy and blocks clicks while loading", async () => {
    const user = userEvent.setup();
    const onClick = vi.fn();
    render(
      <Button loading loadingLabel="Submitting..." onClick={onClick}>
        Submit
      </Button>
    );

    const button = screen.getByRole("button", { name: "Submitting..." });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    await user.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe("SkeletonCard", () => {
  it("renders accessible loading indicator", () => {
    render(<SkeletonCard label="Loading rooms..." lines={2} />);
    const region = screen.getByRole("status", { name: "Loading rooms..." });
    expect(region).toHaveAttribute("aria-busy", "true");
  });
});

describe("EmptyState", () => {
  it("renders heading, message, and optional action button", async () => {
    const user = userEvent.setup();
    const onAction = vi.fn();
    render(
      <EmptyState
        title="No dirty rooms right now"
        description="All guest rooms are occupied or ready."
        actionLabel="Refresh"
        onAction={onAction}
      />
    );

    expect(
      screen.getByRole("heading", { name: "No dirty rooms right now" })
    ).toBeInTheDocument();
    expect(
      screen.getByText("All guest rooms are occupied or ready.")
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Refresh" }));
    expect(onAction).toHaveBeenCalledTimes(1);
  });
});

describe("ErrorBanner", () => {
  it("renders alert role, message, and optional retry action", async () => {
    const user = userEvent.setup();
    const onRetry = vi.fn();
    render(
      <ErrorBanner
        title="Unable to load rooms"
        message="The server is taking longer than expected."
        code="REQUEST_TIMEOUT"
        onRetry={onRetry}
      />
    );

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Unable to load rooms");
    expect(alert).toHaveTextContent("The server is taking longer than expected.");
    expect(alert).toHaveTextContent("REQUEST_TIMEOUT");

    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});

describe("FormField", () => {
  it("wires label, hint, and error text accessibly", () => {
    render(
      <FormField
        id="clarification-question"
        label="Clarification Question"
        required
        hint="0 / 500"
        error="Clarification question is required."
      >
        {(props) => <textarea {...props} />}
      </FormField>
    );

    const input = screen.getByLabelText(/Clarification Question/i);
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("0 / 500")).toBeInTheDocument();
    expect(
      screen.getByText("Clarification question is required.")
    ).toBeInTheDocument();
  });
});
