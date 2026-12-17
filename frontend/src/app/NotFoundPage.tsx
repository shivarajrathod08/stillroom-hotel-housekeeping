import type { MouseEvent } from "react";
import { APP_ROUTES } from "./routes";

export interface NotFoundPageProps {
  onNavigate: (path: string) => void;
}

export function NotFoundPage({ onNavigate }: NotFoundPageProps) {
  function handleReturn(event: MouseEvent<HTMLAnchorElement>) {
    if (
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      event.button !== 0
    ) {
      return;
    }
    event.preventDefault();
    onNavigate(APP_ROUTES.board);
  }

  return (
    <section className="rounded-sr border border-sr-border bg-sr-surface p-6 text-center">
      <h1 className="font-headline text-xl font-semibold text-sr-ink">
        Page not found
      </h1>
      <p className="mt-1.5 text-sm text-sr-subtle">
        The requested Stillroom view does not exist.
      </p>
      <div className="mt-4">
        <a
          href={APP_ROUTES.board}
          onClick={handleReturn}
          className="inline-flex min-h-touch items-center justify-center rounded-sr bg-sr-primary px-4 py-2 text-sm font-semibold text-sr-primary-text hover:bg-sr-primary-hover"
        >
          Return to Housekeeping Board
        </a>
      </div>
    </section>
  );
}
