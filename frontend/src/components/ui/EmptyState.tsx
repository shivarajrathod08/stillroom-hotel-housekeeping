import { Button } from "./Button";

export interface EmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  className?: string;
}

export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
  className = "",
}: EmptyStateProps) {
  return (
    <section
      className={`rounded-sr border border-sr-border bg-sr-surface p-6 text-center ${className}`.trim()}
    >
      <h2 className="font-headline text-base font-semibold text-sr-ink">
        {title}
      </h2>
      <p className="mt-1.5 text-sm text-sr-subtle">{description}</p>
      {actionLabel && onAction ? (
        <div className="mt-4 flex justify-center">
          <Button variant="secondary" onClick={onAction}>
            {actionLabel}
          </Button>
        </div>
      ) : null}
    </section>
  );
}
