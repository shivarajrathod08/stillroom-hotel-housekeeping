import { useCallback, useEffect, useRef, useState } from "react";
import { ApiClientError } from "../../services/apiClient";
import { fetchBoard, type BoardLoader } from "../../services/boardService";
import type { BoardRoomSummary } from "../../types/api";

export type BoardLoadStatus = "loading" | "ready" | "error";

export interface UseBoardResult {
  status: BoardLoadStatus;
  rooms: BoardRoomSummary[];
  error: ApiClientError | null;
  isRefreshing: boolean;
  refresh: () => Promise<void>;
}

function toBoardError(error: unknown): ApiClientError {
  if (error instanceof ApiClientError) {
    return error;
  }
  return new ApiClientError({
    status: null,
    code: "UNKNOWN_ERROR",
    message: "Unable to load the housekeeping board. Please try again.",
  });
}

export function useBoard(loadBoard: BoardLoader = fetchBoard): UseBoardResult {
  const [status, setStatus] = useState<BoardLoadStatus>("loading");
  const [rooms, setRooms] = useState<BoardRoomSummary[]>([]);
  const [error, setError] = useState<ApiClientError | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);
  const requestIdRef = useRef(0);

  const executeLoad = useCallback(
    async (isManualRefresh: boolean) => {
      controllerRef.current?.abort();
      const controller = new AbortController();
      controllerRef.current = controller;
      const currentRequestId = ++requestIdRef.current;

      if (isManualRefresh) {
        setIsRefreshing(true);
      } else {
        setStatus("loading");
      }

      try {
        const response = await loadBoard(controller.signal);
        if (
          controller.signal.aborted ||
          currentRequestId !== requestIdRef.current
        ) {
          return;
        }
        setRooms(response.rooms);
        setError(null);
        setStatus("ready");
      } catch (err) {
        if (
          controller.signal.aborted ||
          currentRequestId !== requestIdRef.current
        ) {
          return;
        }
        setError(toBoardError(err));
        setStatus("error");
      } finally {
        if (currentRequestId === requestIdRef.current) {
          setIsRefreshing(false);
        }
      }
    },
    [loadBoard]
  );

  useEffect(() => {
    void executeLoad(false);
    return () => {
      controllerRef.current?.abort();
    };
  }, [executeLoad]);

  const refresh = useCallback(() => {
    return executeLoad(true);
  }, [executeLoad]);

  return {
    status,
    rooms,
    error,
    isRefreshing,
    refresh,
  };
}
