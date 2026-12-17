import type { MouseEvent } from "react";

export const APP_ROUTES = {
  board: "/",
  guestRequests: "/guest-requests",
} as const;

export type AppRouteKey = "board" | "guestRequests" | "notFound";

export interface NavItem {
  key: Exclude<AppRouteKey, "notFound">;
  label: string;
  mobileLabel: string;
  path: string;
}

export const PRIMARY_NAV_ITEMS: readonly NavItem[] = [
  {
    key: "board",
    label: "Housekeeping Board",
    mobileLabel: "Board",
    path: APP_ROUTES.board,
  },
  {
    key: "guestRequests",
    label: "Guest Requests",
    mobileLabel: "Requests",
    path: APP_ROUTES.guestRequests,
  },
];

export function matchRoute(pathname: string): AppRouteKey {
  const normalized =
    pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  if (normalized === "" || normalized === "/") {
    return "board";
  }
  if (normalized === APP_ROUTES.guestRequests) {
    return "guestRequests";
  }
  return "notFound";
}

export function handleClientNavigation(
  event: MouseEvent<HTMLAnchorElement>,
  path: string,
  onNavigate: (nextPath: string) => void
): void {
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
