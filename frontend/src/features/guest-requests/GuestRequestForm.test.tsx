import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiClientError } from "../../services/apiClient";
import type { GuestRequest, Room } from "../../types/api";
import { GuestRequestForm } from "./GuestRequestForm";

const SAMPLE_ROOMS: Room[] = [
  {
    id: 1,
    room_number: "101",
    status: "OCCUPIED",
    arrival_date: null,
    created_at: "2027-01-10T08:00:00Z",
    updated_at: "2027-01-10T08:00:00Z",
  },
  {
    id: 2,
    room_number: "102",
    status: "DIRTY",
    arrival_date: "2027-01-10",
    created_at: "2027-01-10T08:00:00Z",
    updated_at: "2027-01-10T08:00:00Z",
  },
];

describe("GuestRequestForm", () => {
  it("validates room selection, blank text, and 2000-character maximum", async () => {
    const user = userEvent.setup();
    const onCreateRequest = vi.fn();

    render(
      <GuestRequestForm
        rooms={SAMPLE_ROOMS}
        onCreateRequest={onCreateRequest}
        onCreated={vi.fn()}
        onCancel={vi.fn()}
      />
    );

    expect(screen.getByRole("option", { name: /Room 101/i })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /Room 102/i })).toBeInTheDocument();
    expect(screen.getByText("0 / 2000")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Save Guest Request" }));
    expect(screen.getByText("Please select a valid room.")).toBeInTheDocument();
    expect(onCreateRequest).not.toHaveBeenCalled();

    await user.selectOptions(screen.getByLabelText(/Room/i), "1");
    await user.type(screen.getByLabelText(/Guest Message/i), "   ");
    await user.click(screen.getByRole("button", { name: "Save Guest Request" }));
    expect(
      screen.getByText("Guest request message cannot be empty.")
    ).toBeInTheDocument();
    expect(onCreateRequest).not.toHaveBeenCalled();

    const longText = "a".repeat(2001);
    const textarea = screen.getByLabelText(/Guest Message/i);
    await user.clear(textarea);
    await user.click(textarea);
    await user.paste(longText);
    await user.click(screen.getByRole("button", { name: "Save Guest Request" }));

    expect(
      screen.getByText("Guest request message must be at most 2000 characters.")
    ).toBeInTheDocument();
    expect(onCreateRequest).not.toHaveBeenCalled();
  });

  it("preserves original text verbatim, prevents duplicate submit, and refreshes inbox on success", async () => {
    const user = userEvent.setup();
    let resolveCreate!: (value: GuestRequest) => void;
    const onCreateRequest = vi.fn(
      () =>
        new Promise<GuestRequest>((resolve) => {
          resolveCreate = resolve;
        })
    );
    const onCreated = vi.fn();

    render(
      <GuestRequestForm
        rooms={SAMPLE_ROOMS}
        onCreateRequest={onCreateRequest}
        onCreated={onCreated}
        onCancel={vi.fn()}
      />
    );

    const verbatim = "Can I have extra towels, and please skip cleaning today.";
    await user.selectOptions(screen.getByLabelText(/Room/i), "1");
    await user.type(screen.getByLabelText(/Guest Message/i), verbatim);

    await user.click(screen.getByRole("button", { name: "Save Guest Request" }));
    expect(onCreateRequest).toHaveBeenCalledWith({
      room_id: 1,
      original_text: verbatim,
    });

    const savingButton = screen.getByRole("button", { name: "Saving..." });
    expect(savingButton).toBeDisabled();
    await user.click(savingButton);
    expect(onCreateRequest).toHaveBeenCalledTimes(1);

    const created: GuestRequest = {
      id: 9,
      room_id: 1,
      original_text: verbatim,
      status: "PENDING_REVIEW",
      review_decision: null,
      clarification_question: null,
      interpreted_data: null,
      staff_notes: null,
      reviewed_at: null,
      created_at: "2027-01-10T10:14:00Z",
      updated_at: "2027-01-10T10:14:00Z",
    };
    resolveCreate(created);

    await waitFor(() => expect(onCreated).toHaveBeenCalledWith(created));
  });

  it("preserves form input and displays API errors when creation fails", async () => {
    const user = userEvent.setup();
    const onCreateRequest = vi.fn().mockRejectedValue(
      new ApiClientError({
        status: 404,
        code: "ROOM_NOT_FOUND",
        message: "Room 999 was not found.",
      })
    );

    render(
      <GuestRequestForm
        rooms={SAMPLE_ROOMS}
        onCreateRequest={onCreateRequest}
        onCreated={vi.fn()}
        onCancel={vi.fn()}
      />
    );

    await user.selectOptions(screen.getByLabelText(/Room/i), "2");
    await user.type(
      screen.getByLabelText(/Guest Message/i),
      "Extra blanket please."
    );
    await user.click(screen.getByRole("button", { name: "Save Guest Request" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("ROOM_NOT_FOUND");
    expect(screen.getByLabelText(/Guest Message/i)).toHaveValue(
      "Extra blanket please."
    );
  });
});
