import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiClientError } from "../../services/apiClient";
import type { GuestRequest } from "../../types/api";
import { GuestRequestDetailsPanel } from "./GuestRequestDetailsPanel";

const PENDING_REQUEST: GuestRequest = {
  id: 8,
  room_id: 1,
  original_text: "Can I have extra towels, and please skip cleaning today.",
  status: "PENDING_REVIEW",
  review_decision: null,
  clarification_question: null,
  interpreted_data: null,
  staff_notes: null,
  reviewed_at: null,
  created_at: "2027-01-10T10:14:00Z",
  updated_at: "2027-01-10T10:14:00Z",
};

const INTERPRETED_REQUEST: GuestRequest = {
  ...PENDING_REQUEST,
  interpreted_data: {
    summary: "Guest requests extra towels and asks to skip today's room cleaning.",
    requested_items: [
      { item_name: "extra towels", quantity: null, notes: "Deliver before evening" },
      { item_name: "still water", quantity: 2, notes: null },
    ],
    cleaning_preference: "SKIP_CLEANING",
    special_instructions: "Knock softly before leaving items.",
    confidence: 0.78,
    needs_clarification: true,
    clarification_reason: "Quantity of extra towels was not specified by the guest.",
  },
};

const CLARIFICATION_REQUEST: GuestRequest = {
  ...INTERPRETED_REQUEST,
  status: "NEEDS_CLARIFICATION",
  review_decision: "NEEDS_CLARIFICATION",
  clarification_question: "How many extra towels would you like?",
  staff_notes: "Quantity was not specified.",
  reviewed_at: "2027-01-10T10:20:00Z",
};

const APPROVED_REQUEST: GuestRequest = {
  ...INTERPRETED_REQUEST,
  status: "APPROVED",
  review_decision: "APPROVE",
  staff_notes: "Delivered two extra towels.",
  reviewed_at: "2027-01-10T10:30:00Z",
};

describe("GuestRequestDetailsPanel", () => {
  it("displays verbatim original text separated from AI proposal and structured interpretation fields", () => {
    render(
      <GuestRequestDetailsPanel
        request={INTERPRETED_REQUEST}
        roomNumber="101"
        onClose={vi.fn()}
        onRefreshRequest={vi.fn()}
        onRefreshInbox={vi.fn()}
      />
    );

    expect(
      screen.getByRole("heading", { name: /Request #8 · Room 101/i })
    ).toBeInTheDocument();

    const originalRegion = screen.getByRole("region", {
      name: "Original Guest Message",
    });
    expect(originalRegion).toHaveTextContent(
      "Can I have extra towels, and please skip cleaning today."
    );

    const aiRegion = screen.getByRole("region", {
      name: "AI Interpretation Proposal",
    });
    expect(aiRegion).toHaveTextContent(
      /review-only|proposal/i
    );
    expect(aiRegion).toHaveTextContent(
      "Guest requests extra towels and asks to skip today's room cleaning."
    );
    expect(aiRegion).toHaveTextContent("extra towels");
    expect(aiRegion).toHaveTextContent("Quantity: Unspecified");
    expect(aiRegion).toHaveTextContent("Deliver before evening");
    expect(aiRegion).toHaveTextContent("still water");
    expect(aiRegion).toHaveTextContent("Quantity: 2");
    expect(aiRegion).toHaveTextContent("Skip Cleaning");
    expect(aiRegion).toHaveTextContent("Knock softly before leaving items.");
    expect(aiRegion).toHaveTextContent("0.78");
    expect(aiRegion).toHaveTextContent(
      "Quantity of extra towels was not specified by the guest."
    );
  });

  it("triggers AI interpretation, prevents duplicate clicks, and handles provider failures while preserving original text", async () => {
    const user = userEvent.setup();
    let resolveInterpret!: (value: GuestRequest) => void;
    const onInterpretRequest = vi
      .fn()
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          code: "AI_PROVIDER_UNAVAILABLE",
          message:
            "AI interpretation is currently unavailable. The guest request remains saved for manual staff review.",
        })
      )
      .mockImplementationOnce(
        () =>
          new Promise<GuestRequest>((resolve) => {
            resolveInterpret = resolve;
          })
      );
    const onRefreshInbox = vi.fn().mockResolvedValue(undefined);
    const onRequestUpdated = vi.fn();

    render(
      <GuestRequestDetailsPanel
        request={PENDING_REQUEST}
        roomNumber="101"
        onClose={vi.fn()}
        onRefreshRequest={vi.fn()}
        onRefreshInbox={onRefreshInbox}
        onInterpretRequest={onInterpretRequest}
        onRequestUpdated={onRequestUpdated}
      />
    );

    await user.click(
      screen.getByRole("button", { name: "Run AI Interpretation" })
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("AI_PROVIDER_UNAVAILABLE");
    expect(
      screen.getByRole("region", { name: "Original Guest Message" })
    ).toHaveTextContent(PENDING_REQUEST.original_text);

    await user.click(
      screen.getByRole("button", { name: "Retry Interpretation" })
    );
    const pendingBtn = screen.getByRole("button", { name: "Interpreting..." });
    expect(pendingBtn).toBeDisabled();
    await user.click(pendingBtn);
    expect(onInterpretRequest).toHaveBeenCalledTimes(2);

    resolveInterpret(INTERPRETED_REQUEST);

    await waitFor(() => expect(onRequestUpdated).toHaveBeenCalledWith(INTERPRETED_REQUEST));
    expect(onRefreshInbox).toHaveBeenCalledTimes(1);
  });

  it("requires confirmation for APPROVE and REJECT and refreshes server state without duplicates", async () => {
    const user = userEvent.setup();
    let resolveDecision!: (value: GuestRequest) => void;
    const onDecideRequest = vi.fn(
      () =>
        new Promise<GuestRequest>((resolve) => {
          resolveDecision = resolve;
        })
    );
    const onRefreshInbox = vi.fn().mockResolvedValue(undefined);
    const onRequestUpdated = vi.fn();

    render(
      <GuestRequestDetailsPanel
        request={PENDING_REQUEST}
        roomNumber="101"
        onClose={vi.fn()}
        onRefreshRequest={vi.fn()}
        onRefreshInbox={onRefreshInbox}
        onDecideRequest={onDecideRequest}
        onRequestUpdated={onRequestUpdated}
      />
    );

    await user.type(
      screen.getByLabelText(/Staff Notes/i),
      "Delivered two extra towels."
    );
    await user.click(screen.getByRole("button", { name: "Approve" }));

    expect(
      screen.getByRole("dialog", { name: /Confirm Approval/i })
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onDecideRequest).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Approve" }));
    await user.click(screen.getByRole("button", { name: "Confirm Approval" }));

    expect(onDecideRequest).toHaveBeenCalledTimes(1);
    expect(onDecideRequest).toHaveBeenCalledWith(8, {
      decision: "APPROVE",
      clarification_question: null,
      staff_notes: "Delivered two extra towels.",
    });

    const submittingBtn = screen.getByRole("button", { name: "Submitting..." });
    expect(submittingBtn).toBeDisabled();
    await user.click(submittingBtn);
    expect(onDecideRequest).toHaveBeenCalledTimes(1);

    resolveDecision(APPROVED_REQUEST);
    await waitFor(() => expect(onRequestUpdated).toHaveBeenCalledWith(APPROVED_REQUEST));
    expect(onRefreshInbox).toHaveBeenCalledTimes(1);
  });

  it("enforces required 500-char clarification question for NEEDS_CLARIFICATION and supports REJECT", async () => {
    const user = userEvent.setup();
    const onDecideRequest = vi.fn().mockResolvedValue(CLARIFICATION_REQUEST);
    const onRequestUpdated = vi.fn();

    const { rerender } = render(
      <GuestRequestDetailsPanel
        request={PENDING_REQUEST}
        roomNumber="101"
        onClose={vi.fn()}
        onRefreshRequest={vi.fn()}
        onRefreshInbox={vi.fn()}
        onDecideRequest={onDecideRequest}
        onRequestUpdated={onRequestUpdated}
      />
    );

    await user.click(
      screen.getByRole("button", { name: "Needs Clarification" })
    );

    await user.click(
      screen.getByRole("button", { name: "Submit Clarification Request" })
    );
    expect(
      screen.getByText(
        "Clarification question is required for NEEDS_CLARIFICATION."
      )
    ).toBeInTheDocument();
    expect(onDecideRequest).not.toHaveBeenCalled();

    const questionBox = screen.getByLabelText(/Clarification Question/i);
    await user.click(questionBox);
    await user.paste("x".repeat(501));
    await user.click(
      screen.getByRole("button", { name: "Submit Clarification Request" })
    );
    expect(
      screen.getByText(
        "Clarification question must be at most 500 characters."
      )
    ).toBeInTheDocument();
    expect(onDecideRequest).not.toHaveBeenCalled();

    await user.clear(questionBox);
    await user.type(questionBox, "How many extra towels would you like?");
    await user.click(
      screen.getByRole("button", { name: "Submit Clarification Request" })
    );

    expect(onDecideRequest).toHaveBeenCalledWith(8, {
      decision: "NEEDS_CLARIFICATION",
      clarification_question: "How many extra towels would you like?",
      staff_notes: null,
    });

    rerender(
      <GuestRequestDetailsPanel
        request={CLARIFICATION_REQUEST}
        roomNumber="101"
        onClose={vi.fn()}
        onRefreshRequest={vi.fn()}
        onRefreshInbox={vi.fn()}
        onDecideRequest={onDecideRequest}
        onRequestUpdated={onRequestUpdated}
      />
    );

    expect(
      screen.queryByRole("button", { name: "Needs Clarification" })
    ).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Approve" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reject" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Reject" }));
    await user.click(screen.getByRole("button", { name: "Confirm Rejection" }));
    expect(onDecideRequest).toHaveBeenLastCalledWith(8, {
      decision: "REJECT",
      clarification_question: null,
      staff_notes: "Quantity was not specified.",
    });
  });

  it("hides decision actions on terminal APPROVED/REJECTED states and refreshes on 409 conflict", async () => {
    const user = userEvent.setup();
    const onRefreshRequest = vi.fn().mockResolvedValue(undefined);
    const onDecideRequest = vi.fn().mockRejectedValue(
      new ApiClientError({
        status: 409,
        code: "INVALID_GUEST_REQUEST_TRANSITION",
        message:
          "Cannot apply decision APPROVE to guest request 8 in status APPROVED.",
      })
    );

    const { rerender } = render(
      <GuestRequestDetailsPanel
        request={PENDING_REQUEST}
        roomNumber="101"
        onClose={vi.fn()}
        onRefreshRequest={onRefreshRequest}
        onRefreshInbox={vi.fn()}
        onDecideRequest={onDecideRequest}
      />
    );

    await user.click(screen.getByRole("button", { name: "Approve" }));
    await user.click(screen.getByRole("button", { name: "Confirm Approval" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("INVALID_GUEST_REQUEST_TRANSITION");
    await waitFor(() => expect(onRefreshRequest).toHaveBeenCalledWith(8));

    rerender(
      <GuestRequestDetailsPanel
        request={APPROVED_REQUEST}
        roomNumber="101"
        onClose={vi.fn()}
        onRefreshRequest={onRefreshRequest}
        onRefreshInbox={vi.fn()}
        onDecideRequest={onDecideRequest}
      />
    );

    expect(
      screen.queryByRole("button", { name: "Approve" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Reject" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Run AI Interpretation" })
    ).not.toBeInTheDocument();

    const decisionRegion = screen.getByRole("region", {
      name: "Recorded Staff Decision",
    });
    expect(within(decisionRegion).getByText("Approved")).toBeInTheDocument();
    expect(
      within(decisionRegion).getByText("Delivered two extra towels.")
    ).toBeInTheDocument();
  });
});
