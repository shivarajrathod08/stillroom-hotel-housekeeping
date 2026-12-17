import { Button } from "../../components/ui/Button";
import type { BoardStatusFilter, RoomStatusCounts } from "./boardFilters";

export interface BoardControlsProps {
  searchQuery: string;
  onSearchChange: (value: string) => void;
  statusFilter: BoardStatusFilter;
  onStatusFilterChange: (filter: BoardStatusFilter) => void;
  counts: RoomStatusCounts;
  hasActiveFilters: boolean;
  onResetFilters: () => void;
  onRefresh: () => void;
  isRefreshing: boolean;
  isInitialLoading: boolean;
}

const FILTER_OPTIONS: readonly {
  key: BoardStatusFilter;
  label: string;
}[] = [
  { key: "ALL", label: "All" },
  { key: "DIRTY", label: "Dirty" },
  { key: "OCCUPIED", label: "Occupied" },
  { key: "READY", label: "Ready" },
];

export function BoardControls({
  searchQuery,
  onSearchChange,
  statusFilter,
  onStatusFilterChange,
  counts,
  hasActiveFilters,
  onResetFilters,
  onRefresh,
  isRefreshing,
  isInitialLoading,
}: BoardControlsProps) {
  return (
    <div className="flex flex-col gap-3 rounded-sr border border-sr-border bg-sr-surface p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 sm:max-w-xs">
          <label htmlFor="board-room-search" className="sr-only">
            Search room number
          </label>
          <input
            id="board-room-search"
            type="search"
            value={searchQuery}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search room number..."
            className="min-h-touch w-full rounded-sr border border-sr-border bg-sr-canvas px-3.5 py-2 text-sm text-sr-ink placeholder:text-sr-subtle"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {hasActiveFilters ? (
            <Button variant="ghost" onClick={onResetFilters}>
              Reset filters
            </Button>
          ) : null}
          <Button
            variant="secondary"
            onClick={onRefresh}
            disabled={isInitialLoading}
            loading={isRefreshing}
            loadingLabel="Refreshing..."
          >
            Refresh
          </Button>
        </div>
      </div>

      <div
        role="group"
        aria-label="Room status filters"
        className="flex flex-wrap gap-2"
      >
        {FILTER_OPTIONS.map((option) => {
          const isActive = statusFilter === option.key;
          return (
            <button
              key={option.key}
              type="button"
              aria-pressed={isActive}
              onClick={() => onStatusFilterChange(option.key)}
              className={`sr-tabular inline-flex min-h-touch items-center rounded-full border px-4 py-2 text-xs font-semibold transition-colors ${
                isActive
                  ? "border-sr-primary bg-sr-primary text-sr-primary-text"
                  : "border-sr-border bg-sr-canvas text-sr-ink hover:bg-sr-muted"
              }`}
            >
              {option.label} ({counts[option.key]})
            </button>
          );
        })}
      </div>
    </div>
  );
}
