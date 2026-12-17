export interface SkeletonCardProps {
  label?: string;
  lines?: number;
  className?: string;
}

const LINE_WIDTHS = ["w-1/3", "w-3/4", "w-1/2", "w-2/3"] as const;

export function SkeletonCard({
  label = "Loading content...",
  lines = 3,
  className = "",
}: SkeletonCardProps) {
  const lineCount = Math.max(1, Math.min(lines, 6));

  return (
    <div
      role="status"
      aria-busy="true"
      aria-label={label}
      className={`rounded-sr border border-sr-border bg-sr-surface p-4 ${className}`.trim()}
    >
      <span className="sr-only">{label}</span>
      <div className="flex flex-col gap-3">
        {Array.from({ length: lineCount }, (_, index) => {
          const widthClass = LINE_WIDTHS[index % LINE_WIDTHS.length];
          return (
            <div
              key={index}
              aria-hidden="true"
              className={`h-3.5 rounded bg-sr-muted ${widthClass}`}
            />
          );
        })}
      </div>
    </div>
  );
}
