import type { MouseEvent, ReactNode } from "react";
import { PRIMARY_NAV_ITEMS, type AppRouteKey } from "./routes";

export interface AppShellProps {
  currentRoute: AppRouteKey;
  onNavigate: (path: string) => void;
  children: ReactNode;
}

export function AppShell({
  currentRoute,
  onNavigate,
  children,
}: AppShellProps) {
  function handleLinkClick(event: MouseEvent<HTMLAnchorElement>, path: string) {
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
    onNavigate(path);
  }

  return (
    <div className="flex min-h-screen flex-col overflow-x-hidden bg-sr-canvas text-sr-ink">
      <header className="sticky top-0 z-10 border-b border-sr-border bg-sr-surface">
        <div className="mx-auto flex w-full max-w-[1360px] items-center justify-between gap-4 px-4 py-3 md:px-6">
          <div className="flex items-baseline gap-3">
            <a
              href="/"
              onClick={(event) => handleLinkClick(event, "/")}
              className="font-headline text-xl font-bold tracking-tight text-sr-ink no-underline"
            >
              Stillroom
            </a>
            <span className="hidden text-xs font-medium text-sr-subtle sm:inline">
              Rooms 101–110
            </span>
          </div>

          <nav
            aria-label="Primary navigation"
            className="hidden items-center gap-2 md:flex"
          >
            {PRIMARY_NAV_ITEMS.map((item) => {
              const isActive = currentRoute === item.key;
              return (
                <a
                  key={item.key}
                  href={item.path}
                  aria-current={isActive ? "page" : undefined}
                  onClick={(event) => handleLinkClick(event, item.path)}
                  className={`inline-flex min-h-touch items-center rounded-sr px-3.5 py-2 text-sm font-semibold transition-colors ${
                    isActive
                      ? "bg-sr-primary text-sr-primary-text"
                      : "text-sr-subtle hover:bg-sr-muted hover:text-sr-ink"
                  }`}
                >
                  {item.label}
                </a>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1360px] flex-1 px-4 py-6 pb-24 md:px-6 md:pb-8">
        {children}
      </main>

      <nav
        aria-label="Mobile navigation"
        className="fixed inset-x-0 bottom-0 z-10 border-t border-sr-border bg-sr-surface md:hidden"
      >
        <div className="grid grid-cols-2">
          {PRIMARY_NAV_ITEMS.map((item) => {
            const isActive = currentRoute === item.key;
            return (
              <a
                key={item.key}
                href={item.path}
                aria-current={isActive ? "page" : undefined}
                onClick={(event) => handleLinkClick(event, item.path)}
                className={`flex min-h-[56px] items-center justify-center px-3 text-sm font-semibold transition-colors ${
                  isActive
                    ? "border-t-2 border-sr-primary text-sr-primary"
                    : "text-sr-subtle hover:bg-sr-muted hover:text-sr-ink"
                }`}
              >
                {item.mobileLabel}
              </a>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
