import React, { Suspense, lazy, useEffect, useState } from "react";
import ReactDOM from "react-dom/client";
import QuantOSCockpit from "./App.jsx";
// After a deploy the previous build's hashed chunks are gone. A tab opened before it still asks for them,
// the import fails and the link looked dead (user, 2026-12-13). Reload once to pick up the new build;
// the 15-second guard stops a reload loop if the chunk is genuinely broken.
function reloadForNewBuild() {
  const last = Number(sessionStorage.getItem("quantos-chunk-reload") || 0);
  if (Date.now() - last < 15000) return false;
  sessionStorage.setItem("quantos-chunk-reload", String(Date.now()));
  window.location.reload();
  return true;
}
window.addEventListener("vite:preloadError", e => { if (reloadForNewBuild()) e.preventDefault(); });
const page = load => lazy(() => load().catch(err => {
  if (reloadForNewBuild()) return new Promise(() => {});        // the reload replaces this page
  throw err;
}));
// Lazy: the reports page pulls in recharts; the dashboard shouldn't pay for it.
const ReportsPage = page(() => import("./Reports.jsx"));
const PicksPage = page(() => import("./trading/PicksPage.jsx"));
const SpreadsPage = page(() => import("./trading/SpreadsPage.jsx"));
const IdeasPage = page(() => import("./trading/IdeasPage.jsx"));
const MapPage = page(() => import("./trading/MapPage.jsx"));
const ScreenPage = page(() => import("./trading/ScreenPage.jsx"));
const PlansPage = page(() => import("./trading/PlansPage.jsx"));
const ReleasePage = page(() => import("./trading/ReleasePage.jsx"));
const LedgerPage = page(() => import("./trading/LedgerPage.jsx"));
const BriefPage = page(() => import("./trading/BriefPage.jsx"));
const LabPage = page(() => import("./trading/LabPage.jsx"));
const BuilderPage = page(() => import("./trading/BuilderPage.jsx"));

// Hash routing, no router dependency: "#/reports" is the paper-strategy
// reports page, "#/spreads", "#/picks", "#/ideas", "#/map/SYMBOL" and "#/plans/KEY" the trading pages (cockpit/src/trading/,
// the new clean-terminal look), anything else the dashboard. Hash (not path) so nginx's
// SPA fallback and the API's path allowlist are untouched.
function Root() {
  const [hash, setHash] = useState(() => window.location.hash);
  useEffect(() => {
    const onChange = () => { setHash(window.location.hash); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  const route = hash.split("/").slice(0, 2).join("/");      // "#/map/HDFCBANK" -> "#/map"
  const Page = { "#/reports": ReportsPage, "#/picks": PicksPage, "#/spreads": SpreadsPage, "#/ideas": IdeasPage,
                 "#/map": MapPage, "#/screen": ScreenPage, "#/plans": PlansPage, "#/release": ReleasePage, "#/ledger": LedgerPage, "#/brief": BriefPage, "#/lab": LabPage, "#/builder": BuilderPage }[route];
  if (!Page) return <QuantOSCockpit />;
  return (
    <Suspense fallback={<div style={{ background: "#0A0E1A", minHeight: "100vh" }} />}>
      <Page hash={hash} />
    </Suspense>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <Root />
  </React.StrictMode>
);
