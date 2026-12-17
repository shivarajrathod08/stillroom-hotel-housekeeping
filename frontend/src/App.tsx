import { useEffect, useState } from "react";
import { AppShell } from "./app/AppShell";
import { NotFoundPage } from "./app/NotFoundPage";
import { matchRoute } from "./app/routes";
import { GuestRequestsFoundationPage } from "./features/guest-requests/GuestRequestsFoundationPage";
import { HousekeepingBoardPage } from "./features/rooms/HousekeepingBoardPage";

export default function App() {
  const [pathname, setPathname] = useState<string>(
    () => window.location.pathname
  );

  useEffect(() => {
    function handlePopState() {
      setPathname(window.location.pathname);
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  function navigate(nextPath: string) {
    if (nextPath !== window.location.pathname) {
      window.history.pushState({}, "", nextPath);
    }
    setPathname(nextPath);
  }

  const currentRoute = matchRoute(pathname);

  return (
    <AppShell currentRoute={currentRoute} onNavigate={navigate}>
      {currentRoute === "board" ? <HousekeepingBoardPage /> : null}
      {currentRoute === "guestRequests" ? (
        <GuestRequestsFoundationPage />
      ) : null}
      {currentRoute === "notFound" ? (
        <NotFoundPage onNavigate={navigate} />
      ) : null}
    </AppShell>
  );
}
