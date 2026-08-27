/**
 * A minimal hash router -- no library needed for four pages. Keeps real,
 * bookmarkable/back-button-able URLs (#/plan, #/campaigns, #/history)
 * without pulling in react-router, which isn't installable in every
 * environment this might get built in.
 */
import { useEffect, useState } from "react";

export function useHashRoute(defaultRoute) {
  const read = () => window.location.hash.replace(/^#\/?/, "") || defaultRoute;
  const [route, setRoute] = useState(read);

  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener("hashchange", onChange);
    if (!window.location.hash) window.location.hash = `#/${defaultRoute}`;
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  const navigate = (next) => { window.location.hash = `#/${next}`; };
  return [route, navigate];
}

/** "campaigns/C201" -> ["campaigns", "C201"]. Used by pages that need a
 * detail view (a specific campaign or business) without pulling in a
 * real router just for one param segment. */
export function parseRoute(route) {
  const [base, ...rest] = route.split("/");
  return [base, rest.join("/") || null];
}
