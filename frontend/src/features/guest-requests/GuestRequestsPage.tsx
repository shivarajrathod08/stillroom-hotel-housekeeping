import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { ErrorBanner } from "../../components/ui/ErrorBanner";
import { SkeletonCard } from "../../components/ui/SkeletonCard";
import { toClientError } from "../../lib/formatters";
import type { ApiClientError } from "../../services/apiClient";
import {
  createGuestRequest,
  decideGuestRequest,
  fetchGuestRequest,
  fetchGuestRequests,
  interpretGuestRequest,
  type FetchGuestRequestsParams,
} from "../../services/guestRequestService";
import { fetchRooms } from "../../services/roomService";
import type {
  CreateGuestRequestPayload,
  GuestRequest,
  GuestRequestDecisionPayload,
  GuestRequestListResponse,
  GuestRequestStatus,
  Room,
} from "../../types/api";
import { GuestRequestCard } from "./GuestRequestCard";
import { GuestRequestDetailsPanel } from "./GuestRequestDetailsPanel";
import { GuestRequestForm } from "./GuestRequestForm";

export type RequestStatusFilter = "ALL" | GuestRequestStatus;

const STATUS_FILTER_OPTIONS: readonly {
  key: RequestStatusFilter;
  label: string;
}[] = [
  { key: "ALL", label: "All" },
  { key: "PENDING_REVIEW", label: "Pending Review" },
  { key: "NEEDS_CLARIFICATION", label: "Needs Clarification" },
  { key: "APPROVED", label: "Approved" },
  { key: "REJECTED", label: "Rejected" },
  { key: "REVIEWED", label: "Reviewed" },
];

export interface GuestRequestsPageProps {
  onLoadRequests?: (
    params: FetchGuestRequestsParams
  ) => Promise<GuestRequestListResponse>;
  onLoadRequest?: (
    requestId: number,
    signal?: AbortSignal
  ) => Promise<GuestRequest>;
  onLoadRooms?: (signal?: AbortSignal) => Promise<Room[]>;
  onCreateRequest?: (
    payload: CreateGuestRequestPayload
  ) => Promise<GuestRequest>;
  onInterpretRequest?: (requestId: number) => Promise<GuestRequest>;
  onDecideRequest?: (
    requestId: number,
    payload: GuestRequestDecisionPayload
  ) => Promise<GuestRequest>;
}

export function GuestRequestsPage({
  onLoadRequests = fetchGuestRequests,
  onLoadRequest = fetchGuestRequest,
  onLoadRooms = fetchRooms,
  onCreateRequest = createGuestRequest,
  onInterpretRequest = interpretGuestRequest,
  onDecideRequest = decideGuestRequest,
}: GuestRequestsPageProps) {
  const [statusFilter, setStatusFilter] = useState<RequestStatusFilter>("ALL");
  const [roomSearch, setRoomSearch] = useState("");
  const [requests, setRequests] = useState<GuestRequest[]>([]);
  const [totalRequests, setTotalRequests] = useState(0);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [loadStatus, setLoadStatus] = useState<"loading" | "ready" | "error">(
    "loading"
  );
  const [loadError, setLoadError] = useState<ApiClientError | null>(null);
  const [roomsError, setRoomsError] = useState<ApiClientError | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [selectedRequestId, setSelectedRequestId] = useState<number | null>(
    null
  );
  const [selectedRequestFallback, setSelectedRequestFallback] =
    useState<GuestRequest | null>(null);
  const [showSubmissionForm, setShowSubmissionForm] = useState(false);
  const [bannerMessage, setBannerMessage] = useState<string | null>(null);
  const requestsControllerRef = useRef<AbortController | null>(null);
  const requestIdCounterRef = useRef(0);

  const loadInbox = useCallback(
    async (filter: RequestStatusFilter, isManual: boolean) => {
      requestsControllerRef.current?.abort();
      const controller = new AbortController();
      requestsControllerRef.current = controller;
      const seqId = ++requestIdCounterRef.current;

      if (isManual) {
        setIsRefreshing(true);
      } else {
        setLoadStatus("loading");
      }

      try {
        const response = await onLoadRequests({
          status: filter === "ALL" ? undefined : filter,
          limit: 100,
          offset: 0,
          signal: controller.signal,
        });
        if (controller.signal.aborted || seqId !== requestIdCounterRef.current) {
          return;
        }
        setRequests(response.items);
        setTotalRequests(response.total);
        setLoadError(null);
        setLoadStatus("ready");
      } catch (error) {
        if (controller.signal.aborted || seqId !== requestIdCounterRef.current) {
          return;
        }
        setLoadError(toClientError(error, "Unable to load guest requests."));
        setLoadStatus("error");
      } finally {
        if (seqId === requestIdCounterRef.current) {
          setIsRefreshing(false);
        }
      }
    },
    [onLoadRequests]
  );

  const loadRoomsList = useCallback(
    async (signal?: AbortSignal) => {
      try {
        const result = await onLoadRooms(signal);
        if (signal?.aborted) {
          return;
        }
        setRooms(result);
        setRoomsError(null);
      } catch (error) {
        if (signal?.aborted) {
          return;
        }
        setRoomsError(
          toClientError(error, "Unable to load rooms for request submission.")
        );
      }
    },
    [onLoadRooms]
  );

  useEffect(() => {
    void loadInbox(statusFilter, false);
    return () => {
      requestsControllerRef.current?.abort();
    };
  }, [statusFilter, loadInbox]);

  useEffect(() => {
    const controller = new AbortController();
    void loadRoomsList(controller.signal);
    return () => controller.abort();
  }, [loadRoomsList]);

  const roomById = useMemo(() => {
    const map = new Map<number, Room>();
    for (const room of rooms) {
      map.set(room.id, room);
    }
    return map;
  }, [rooms]);

  const filteredRequests = useMemo(() => {
    const query = roomSearch.trim().toLowerCase();
    if (!query) {
      return requests;
    }
    return requests.filter((req) => {
      const roomNumber = roomById.get(req.room_id)?.room_number ?? String(req.room_id);
      return roomNumber.toLowerCase().includes(query);
    });
  }, [requests, roomById, roomSearch]);

  const selectedRequest = useMemo(() => {
    if (selectedRequestId === null) {
      return null;
    }
    const fromInbox = requests.find((item) => item.id === selectedRequestId);
    if (fromInbox) {
      return fromInbox;
    }
    if (
      selectedRequestFallback &&
      selectedRequestFallback.id === selectedRequestId
    ) {
      return selectedRequestFallback;
    }
    return null;
  }, [requests, selectedRequestId, selectedRequestFallback]);

  const hasDetailPaneOpen = showSubmissionForm || selectedRequestId !== null;
  const hasActiveFilters = statusFilter !== "ALL" || roomSearch.trim() !== "";

  function getRoomLabel(roomId: number): string {
    return roomById.get(roomId)?.room_number ?? String(roomId);
  }

  function resetFilters() {
    setRoomSearch("");
    setStatusFilter("ALL");
  }

  async function handleRefreshInbox() {
    await loadInbox(statusFilter, true);
  }

  async function handleRefreshSingleRequest(requestId: number) {
    try {
      const fresh = await onLoadRequest(requestId);
      setSelectedRequestFallback(fresh);
      setRequests((prev) =>
        prev.map((item) => (item.id === fresh.id ? fresh : item))
      );
      await loadInbox(statusFilter, true);
    } catch {
      await loadInbox(statusFilter, true);
    }
  }

  function handleRequestUpdated(updated: GuestRequest) {
    setSelectedRequestFallback(updated);
    setRequests((prev) =>
      prev.map((item) => (item.id === updated.id ? updated : item))
    );
  }

  async function handleCreated(created: GuestRequest) {
    setShowSubmissionForm(false);
    setSelectedRequestFallback(created);
    setSelectedRequestId(created.id);
    setBannerMessage(
      `Guest request #${created.id} for Room ${getRoomLabel(created.room_id)} saved.`
    );
    if (statusFilter !== "ALL" && statusFilter !== created.status) {
      setStatusFilter("ALL");
    } else {
      await loadInbox(statusFilter, true);
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-headline text-2xl font-semibold tracking-tight text-sr-ink">
            Guest Requests
          </h1>
          <p className="mt-1 text-sm text-sr-subtle">
            Newest first — verbatim guest requests, AI review proposals, and
            staff decisions.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            onClick={() => {
              setBannerMessage(null);
              setSelectedRequestId(null);
              setShowSubmissionForm(true);
            }}
          >
            + New Request
          </Button>
          <Button
            variant="secondary"
            disabled={loadStatus === "loading"}
            loading={isRefreshing}
            loadingLabel="Refreshing..."
            onClick={() => void handleRefreshInbox()}
          >
            Refresh
          </Button>
        </div>
      </div>

      {bannerMessage ? (
        <div
          role="status"
          className="rounded-sr border border-sr-ready-border bg-sr-ready-bg p-3 text-sm font-medium text-sr-ready-text"
        >
          {bannerMessage}
        </div>
      ) : null}

      {roomsError && showSubmissionForm ? (
        <ErrorBanner
          tone="warning"
          title="Rooms unavailable"
          message={roomsError.message}
          code={roomsError.code}
          onRetry={() => void loadRoomsList()}
        />
      ) : null}

      <div className="flex flex-col gap-6 lg:flex-row lg:items-start">
        <div
          className={
            hasDetailPaneOpen
              ? "hidden flex-col gap-4 lg:flex lg:w-[420px] lg:shrink-0 xl:w-[460px]"
              : "flex w-full flex-col gap-4"
          }
        >
          <div className="flex flex-col gap-3 rounded-sr border border-sr-border bg-sr-surface p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex-1 sm:max-w-xs">
                <label htmlFor="guest-request-room-search" className="sr-only">
                  Search room number
                </label>
                <input
                  id="guest-request-room-search"
                  type="search"
                  value={roomSearch}
                  onChange={(event) => setRoomSearch(event.target.value)}
                  placeholder="Search room number..."
                  className="min-h-touch w-full rounded-sr border border-sr-border bg-sr-canvas px-3.5 py-2 text-sm text-sr-ink placeholder:text-sr-subtle"
                />
              </div>
              {loadStatus === "ready" ? (
                <span className="sr-tabular text-xs font-medium text-sr-subtle">
                  {filteredRequests.length} of {totalRequests} shown
                </span>
              ) : null}
            </div>

            <div
              role="group"
              aria-label="Guest request status filters"
              className="flex flex-wrap gap-2"
            >
              {STATUS_FILTER_OPTIONS.map((option) => {
                const isActive = statusFilter === option.key;
                return (
                  <button
                    key={option.key}
                    type="button"
                    aria-pressed={isActive}
                    onClick={() => setStatusFilter(option.key)}
                    className={`inline-flex min-h-touch items-center rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                      isActive
                        ? "border-sr-primary bg-sr-primary text-sr-primary-text"
                        : "border-sr-border bg-sr-canvas text-sr-ink hover:bg-sr-muted"
                    }`}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>
          </div>

          {loadStatus === "loading" ? (
            <div
              role="status"
              aria-busy="true"
              aria-label="Loading guest requests"
              className="flex flex-col gap-3"
            >
              <span className="sr-only">Loading guest requests</span>
              <SkeletonCard label="Loading request 1" lines={3} />
              <SkeletonCard label="Loading request 2" lines={3} />
              <SkeletonCard label="Loading request 3" lines={3} />
            </div>
          ) : null}

          {loadStatus === "error" && loadError ? (
            <ErrorBanner
              tone={
                loadError.isTimeout || loadError.isNetworkError
                  ? "warning"
                  : "error"
              }
              title="Unable to load guest requests"
              message={loadError.message}
              code={loadError.code}
              onRetry={() => void loadInbox(statusFilter, false)}
            />
          ) : null}

          {loadStatus === "ready" &&
          requests.length === 0 &&
          !hasActiveFilters ? (
            <EmptyState
              title="No guest requests yet"
              description="Submitted guest requests will appear here newest first."
              actionLabel="Refresh"
              onAction={() => void handleRefreshInbox()}
            />
          ) : null}

          {loadStatus === "ready" &&
          (requests.length > 0 || hasActiveFilters) &&
          filteredRequests.length === 0 ? (
            <EmptyState
              title="No matching guest requests"
              description="No guest requests match the current filter or room search."
              actionLabel="Reset filters"
              onAction={resetFilters}
            />
          ) : null}

          {loadStatus === "ready" && filteredRequests.length > 0 ? (
            <div className="flex flex-col gap-3">
              {filteredRequests.map((req) => (
                <GuestRequestCard
                  key={req.id}
                  request={req}
                  roomNumber={getRoomLabel(req.room_id)}
                  isSelected={req.id === selectedRequestId}
                  onSelect={(id) => {
                    setShowSubmissionForm(false);
                    setSelectedRequestFallback(req);
                    setSelectedRequestId(id);
                  }}
                />
              ))}
            </div>
          ) : null}
        </div>

        {hasDetailPaneOpen ? (
          <div className="w-full lg:min-w-0 lg:flex-1">
            {showSubmissionForm ? (
              <GuestRequestForm
                rooms={rooms}
                onCreateRequest={onCreateRequest}
                onCreated={handleCreated}
                onCancel={() => setShowSubmissionForm(false)}
              />
            ) : selectedRequest ? (
              <GuestRequestDetailsPanel
                request={selectedRequest}
                roomNumber={getRoomLabel(selectedRequest.room_id)}
                onClose={() => {
                  setSelectedRequestId(null);
                  setSelectedRequestFallback(null);
                }}
                onRefreshRequest={handleRefreshSingleRequest}
                onRefreshInbox={handleRefreshInbox}
                onInterpretRequest={onInterpretRequest}
                onDecideRequest={onDecideRequest}
                onRequestUpdated={handleRequestUpdated}
              />
            ) : (
              <EmptyState
                title="Guest request unavailable"
                description="This guest request could not be found in the current inbox."
                actionLabel="Back to Requests"
                onAction={() => {
                  setSelectedRequestId(null);
                  setSelectedRequestFallback(null);
                }}
              />
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}
