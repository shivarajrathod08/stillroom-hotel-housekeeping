import type {
  CleaningPreference,
  GuestRequestStatus,
  ReviewDecision,
  RoomStatus,
  TaskStatus,
} from "../../types/api";

export type StillroomBadgeStatus =
  | RoomStatus
  | TaskStatus
  | GuestRequestStatus
  | CleaningPreference
  | ReviewDecision;

type SemanticTone = "ready" | "dirty" | "occupied" | "error";

interface StatusMetadata {
  label: string;
  tone: SemanticTone;
  symbol: string;
}

const STATUS_METADATA: Record<StillroomBadgeStatus, StatusMetadata> = {
  OCCUPIED: { label: "Occupied", tone: "occupied", symbol: "•" },
  DIRTY: { label: "Dirty", tone: "dirty", symbol: "!" },
  READY: { label: "Ready", tone: "ready", symbol: "✓" },
  PENDING: { label: "Pending", tone: "dirty", symbol: "◦" },
  IN_PROGRESS: { label: "In Progress", tone: "occupied", symbol: "▸" },
  COMPLETED: { label: "Completed", tone: "ready", symbol: "✓" },
  PENDING_REVIEW: { label: "Pending Review", tone: "occupied", symbol: "•" },
  NEEDS_CLARIFICATION: {
    label: "Needs Clarification",
    tone: "dirty",
    symbol: "?",
  },
  APPROVED: { label: "Approved", tone: "ready", symbol: "✓" },
  REJECTED: { label: "Rejected", tone: "error", symbol: "×" },
  REVIEWED: { label: "Reviewed", tone: "occupied", symbol: "✓" },
  APPROVE: { label: "Approve", tone: "ready", symbol: "✓" },
  REJECT: { label: "Reject", tone: "error", symbol: "×" },
  CLEAN_ROOM: { label: "Clean Room", tone: "ready", symbol: "•" },
  SKIP_CLEANING: { label: "Skip Cleaning", tone: "dirty", symbol: "•" },
  NO_PREFERENCE: { label: "No Preference", tone: "occupied", symbol: "•" },
  UNCLEAR: { label: "Unclear", tone: "dirty", symbol: "?" },
};

const TONE_CLASSES: Record<SemanticTone, string> = {
  ready: "bg-sr-ready-bg text-sr-ready-text border-sr-ready-border",
  dirty: "bg-sr-dirty-bg text-sr-dirty-text border-sr-dirty-border",
  occupied: "bg-sr-occupied-bg text-sr-occupied-text border-sr-occupied-border",
  error: "bg-sr-error-bg text-sr-error-text border-sr-error-border",
};

export interface StatusBadgeProps {
  status: StillroomBadgeStatus;
  className?: string;
}

export function StatusBadge({ status, className = "" }: StatusBadgeProps) {
  const metadata = STATUS_METADATA[status];
  const toneClass = TONE_CLASSES[metadata.tone];

  return (
    <span
      data-status={status}
      data-tone={metadata.tone}
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold leading-none tracking-wide ${toneClass} ${className}`.trim()}
    >
      <span aria-hidden="true" className="text-[11px] font-bold leading-none">
        {metadata.symbol}
      </span>
      <span>{metadata.label}</span>
    </span>
  );
}
