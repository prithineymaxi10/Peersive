import { Suspense, lazy, useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useApp } from "./store.jsx";
import { BottomNav, Sidebar, TopBar } from "./components/Shell.jsx";
import { BlockOverlay, CommandPalette, Shortcuts } from "./components/Overlays.jsx";
import { Onboarding } from "./components/Onboarding.jsx";
import { DailyHost } from "./components/Daily.jsx";
import { PlayerHost } from "./components/Player.jsx";
import { ConfirmHost, Skeleton, Toasts, TooltipHost } from "./components/ui.jsx";
import { useFetch } from "./hooks.js";

const pages = {
  overview: lazy(() => import("./pages/Overview.jsx")),
  activity: lazy(() => import("./pages/Activity.jsx")),
  insights: lazy(() => import("./pages/Insights.jsx")),
  lab: lazy(() => import("./pages/Lab.jsx")),
  focus: lazy(() => import("./pages/Focus.jsx")),
  blocklist: lazy(() => import("./pages/Blocklist.jsx")),
  limits: lazy(() => import("./pages/Limits.jsx")),
  forest: lazy(() => import("./pages/Forest.jsx")),
  wellbeing: lazy(() => import("./pages/Wellbeing.jsx")),
  timemachine: lazy(() => import("./pages/TimeMachine.jsx")),
  notebook: lazy(() => import("./pages/Notebook.jsx")),
  daily: lazy(() => import("./pages/Daily.jsx")),
  settings: lazy(() => import("./pages/Settings.jsx")),
};

const Loading = () => <div className="page"><div className="stack"><Skeleton h={54} w="40%" /><Skeleton h={220} /><div className="grid"><div className="col-6"><Skeleton h={200} /></div><div className="col-6"><Skeleton h={200} /></div></div></div></div>;

export default function App() {
  const { boot, failed, settings } = useApp();
  const loc = useLocation();
  const { data: water } = useFetch("/hydration", { interval: 60000, silent: true });
  useEffect(() => { window.scrollTo(0, 0); document.documentElement.dataset.route = loc.pathname.split("/")[1] || "overview"; }, [loc.pathname]);
  if (failed) return <div style={{ padding: 48, font: "16px system-ui" }}>Peersive can't reach its server. Start it with <code>python run.py</code> and reload.</div>;
  if (!boot) return <Loading />;
  return (
    <>
      <div className="app">
        <Sidebar hydrationPct={water?.today?.pct} />
        <div className="main">
          <TopBar />
          <Suspense fallback={<Loading />}>
            <Routes>
              <Route path="/" element={<Navigate to="/overview" replace />} />
              <Route path="/hydration" element={<Navigate to="/wellbeing?tab=water" replace />} />
              {Object.entries(pages).map(([id, P]) => <Route key={id} path={`/${id}`} element={<P />} />)}
              <Route path="*" element={<Navigate to="/overview" replace />} />
            </Routes>
          </Suspense>
        </div>
      </div>
      <BottomNav />
      <BlockOverlay /><DailyHost /><PlayerHost /><CommandPalette /><Shortcuts /><ConfirmHost /><Toasts /><TooltipHost />
      {!settings.onboarded && <Onboarding />}
    </>
  );
}
