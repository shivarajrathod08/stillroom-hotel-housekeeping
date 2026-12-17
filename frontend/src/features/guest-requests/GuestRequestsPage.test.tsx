import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiClientError } from "../../services/apiClient";
import type {
  GuestRequest,
  GuestRequestListResponse,
  Room,
} from "../../types/api";
import { GuestRequestsPage } from "./GuestRequestsPage";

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
    room_number: "105",
    status: "DIRTY",
    arrival_date: null,
    created_at: "2027-01-10T08:00:00Z",
    updated_at: "2027-01-10T08:00:00Z",
  },
];

const SAMPLE_REQUESTS: GuestRequest[] = [
  {
    id: 8,
    room_id: 1,
    original_text: "Can I have extra towels, and please skip cleaning today.",
    status: "NEEDS_CLARIFICATION",
    review_decision: "NEEDS_CLARIFICATION",
    clarification_question: "How many towels would you like?",
    interpreted_data: {
      summary: "Extra towels requested and skip cleaning today.",
      requested_items: [{ item_name: "extra towels", quantity: null, notes: null }],
      cleaning_preference: "SKIP_CLEANING",
      special_instructions: null,
      confidence: 0.78,
      needs_clarification: true,
      clarification_reason: "Quantity unspecified.",
    },
    staff_notes: null,
    reviewed_at: "2027-01-10T10:18:00Z",
    created_at: "2027-01-10T10:14:00Z",
    updated_at: "2027-01-10T10:18:00Z",
  },
  {
    id: 7,
    room_id: 2,
    original_text: "Could someone bring a feather-free pillow this afternoon?",
    status: "PENDING_REVIEW",
    review_decision: null,
    clarification_question: null,
    interpreted_data: null,
    staff_notes: null,
    reviewed_at: null,
    created_at: "2027-01-10T09:50:00Z",
    updated_at: "2027-01-10T09:50:00Z",
  },
];

describe("GuestRequestsPage", () => {
  it("shows loading skeletons while fetching requests", () => {
    const neverResolving = vi.fn(
      () => new Promise<GuestRequestListResponse>(() => undefined)
    );

    render(
      <GuestRequestsPage
        onLoadRequests={neverResolving}
        onLoadRooms={() => new Promise<Room[]>(() => undefined)}
      />
    );

    expect(
      screen.getByRole("status", { name: "Loading guest requests" })
    ).toBeInTheDocument();
  });

  it("loads inbox requests with room numbers, status badges, timestamps, and supports status/room filtering", async () => {
    const user = userEvent.setup();
    const onLoadRequests = vi
      .fn()
      .mockResolvedValueOnce({
        items: SAMPLE_REQUESTS,
        total: 2,
        limit: 100,
        offset: 0,
      })
      .mockResolvedValueOnce({
        items: [SAMPLE_REQUESTS[1]],
        total: 1,
        limit: 100,
        offset: 0,
      });

    render(
      <GuestRequestsPage
        onLoadRequests={onLoadRequests}
        onLoadRooms={vi.fn().mockResolvedValue(SAMPLE_ROOMS)}
      />
    );

    expect(await screen.findByText(/Room 101/i)).toBeInTheDocument();
    expect(screen.getByText(/Room 105/i)).toBeInTheDocument();
    expect(
      screen.getByText(
        "Can I have extra towels, and please skip cleaning today."
      )
    ).toBeInTheDocument();
    expect(screen.getByText("2027-01-10 10:14 UTC")).toBeInTheDocument();
    expect(screen.getByText("AI Interpreted")).toBeInTheDocument();
    expect(screen.getByText("Not Interpreted")).toBeInTheDocument();

    const searchInput = screen.getByLabelText("Search room number");
    await user.type(searchInput, "105");
    expect(screen.queryByText(/Room 101/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Room 105/i)).toBeInTheDocument();

    await user.clear(searchInput);
    await user.click(screen.getByRole("button", { name: "Pending Review" }));

    await waitFor(() =>
      expect(onLoadRequests).toHaveBeenLastCalledWith(
        expect.objectContaining({ status: "PENDING_REVIEW" })
      )
    );
    expect(await screen.findByText(/Room 105/i)).toBeInTheDocument();
  });

  it("handles empty inbox, API failure, and retry cleanly", async () => {
    const user = userEvent.setup();
    const onLoadRequests = vi
      .fn()
      .mockRejectedValueOnce(
        new ApiClientError({
          status: 503,
          code: "DATABASE_UNAVAILABLE",
          message: "Database service is temporarily unavailable.",
        })
      )
      .mockResolvedValueOnce({
        items: [],
        total: 0,
        limit: 100,
        offset: 0,
      });

    render(
      <GuestRequestsPage
        onLoadRequests={onLoadRequests}
        onLoadRooms={vi.fn().mockResolvedValue(SAMPLE_ROOMS)}
      />
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("DATABASE_UNAVAILABLE");

    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(
      await screen.findByRole("heading", { name: "No guest requests yet" })
    ).toBeInTheDocument();
  });

  it("submits a new guest request, refreshes the inbox, and opens details cleanly", async () => {
    const user = userEvent.setup();
    const createdRequest: GuestRequest = {
      id: 9,
      room_id: 1,
      original_text: "Need a baby crib please.",
      status: "PENDING_REVIEW",
      review_decision: null,
      clarification_question: null,
      interpreted_data: null,
      staff_notes: null,
      reviewed_at: null,
      created_at: "2027-01-10T11:00:00Z",
      updated_at: "2027-01-10T11:00:00Z",
    };

    const onLoadRequests = vi
      .fn()
      .mockResolvedValueOnce({
        items: SAMPLE_REQUESTS,
        total: 2,
        limit: 100,
        offset: 0,
      })
      .mockResolvedValueOnce({
        items: [createdRequest, ...SAMPLE_REQUESTS],
        total: 3,
        limit: 100,
        offset: 0,
      });
    const onCreateRequest = vi.fn().mockResolvedValue(createdRequest);

    render(
      <GuestRequestsPage
        onLoadRequests={onLoadRequests}
        onLoadRooms={vi.fn().mockResolvedValue(SAMPLE_ROOMS)}
        onCreateRequest={onCreateRequest}
      />
    );

    await screen.findByText(/Room 101/i);
    await user.click(screen.getByRole("button", { name: /\+ New Request/i }));

    await user.selectOptions(screen.getByLabelText(/^Room/i), "1");
    await user.type(
      screen.getByLabelText(/Guest Message/i),
      "Need a baby crib please."
    );
    await user.click(screen.getByRole("button", { name: "Save Guest Request" }));

    await waitFor(() => expect(onLoadRequests).toHaveBeenCalledTimes(2));
    expect(
      await screen.findByRole("heading", { name: /Request #9 · Room 101/i })
    ).toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: /Back to Requests/i })
    );
    expect(
      screen.queryByRole("heading", { name: /Request #9 · Room 101/i })
    ).not.toBeInTheDocument();

    await user.click(
      screen.getByRole("button", { name: /Inspect Request #7/i })
    );
    const details = screen.getByRole("article", {
      name: "Guest Request #7 details",
    });
    expect(
      within(details).getByText(
        "Could someone bring a feather-free pillow this afternoon?"
      )
    ).toBeInTheDocument();
  });
});
