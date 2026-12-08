import { Logo } from "./Logo.jsx";
import { useEffect, useRef, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { Bell, CircleHelp, Wind, KeyRound, LogOut, Lock, GlassWater, Moon, Pause, Play, Search, Sparkles, Sprout, Sun, Trash2, Trophy } from "lucide-react";
import { useApp } from "../store.jsx";
import { useFetch } from "../hooks.js";
import { ALL_PAGES, GROUPS, MOBILE_NAV, SETTINGS_PAGE, pageById } from "../nav.js";
import { Btn, Switch } from "./ui.jsx";
import { api } from "../api.js";
import { useAuth } from "../auth/Auth.jsx";
import { clock, cx, liters } from "../util.js";
import { playWellbeing } from "./Player.jsx";

export const Mark = ({ size = 18 }) => <Logo size={size} />;

function ForestWidget() {
  const { settings, toast } = useApp();
  const nav = useNavigate();
  const { data: f, reload } = useFetch("/forest", { interval: 45000, silent: true });
  const glass = settings?.hydration_glass_ml || 250;
  if (!f) return null;
  const hot = f.weather.state === "dry" || f.weather.state === "drought";
  const drink = async (e) => { e.stopPropagation(); await api.post("/hydration", { ml: glass }); toast({ tone: "good", title: `+${liters(glass)}`, ms: 1800, quiet: true }); reload(); };
  return (
    <div className={cx("side-forest", f.weather.state)} role="link" tabIndex={0} onClick={() => nav("/forest")} onKeyDown={(e) => e.key === "Enter" && nav("/forest")} aria-label="Open your forest">
      <div className="sf-top"><span className="sf-ico"><Trophy size={14} /></span><b>{f.level.name}</b><small>{f.unlocked_count}/{f.total_animals}</small></div>
      <div className="sf-bar"><i style={{ width: `${f.level.progress}%` }} /></div>
      <div className="sf-foot"><span>{f.weather.label}</span><button className={cx("sf-btn", hot && "hot")} onClick={drink} aria-label={`Log a glass, ${glass} ml`}><GlassWater size={13} />+{glass}</button></div>
    </div>
  );
}

export function Sidebar({ hydrationPct }) {
  const { settings, saveSettings } = useApp();
  const on = settings?.blocking_enabled;
  const link = (p) => (
    <NavLink key={p.id} to={`/${p.id}`} className={({ isActive }) => (isActive ? "active" : "")}>
      <p.icon size={19} strokeWidth={1.9} /><span>{p.title}</span>
      {p.id === "wellbeing" && hydrationPct != null && hydrationPct < 100 && <span className="badge">{hydrationPct}%</span>}
    </NavLink>
  );
  return (
    <aside className="side">
      <NavLink to="/overview" className="brand"><span className="brand-mark"><Mark size={30} /></span><span>Peersive</span></NavLink>
      <nav className="nav" aria-label="Primary">
        {GROUPS.map((g) => <div key={g.label}><div className="nav-label">{g.label}</div>{g.pages.map(link)}</div>)}
      </nav>
      <div className="side-foot">
        <ForestWidget />
        <nav className="nav">{link(SETTINGS_PAGE)}</nav>
        <div className={cx("protect", !on && "off")}>
          <span className="dot" /><div className="grow"><b>{on ? "Protection on" : "Protection off"}</b><small>{settings?.tracking_enabled ? "Tracking activity" : "Tracking paused"}</small></div>
          <Switch checked={on} onChange={(v) => saveSettings({ blocking_enabled: v })} label="Blocking" />
        </div>
      </div>
    </aside>
  );
}

function Bell_() {
  const { notes, unread, markRead, clearNotes } = useApp();
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => { if (!open) return; const f = (e) => !ref.current?.contains(e.target) && setOpen(false); const k = (e) => e.key === "Escape" && setOpen(false); document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  const ago = (ts) => { const s = Math.round((Date.now() - ts) / 1000); return s < 60 ? "just now" : s < 3600 ? `${Math.floor(s / 60)}m ago` : `${Math.floor(s / 3600)}h ago`; };
  return (
    <div className="menu-wrap" ref={ref}>
      <Btn icon variant="quiet" aria-label={`Notifications${unread ? `, ${unread} new` : ""}`} aria-expanded={open} onClick={() => { setOpen((o) => !o); markRead(); }}><Bell size={18} />{unread > 0 && <i className="bell-dot" />}</Btn>
      {open && (
        <div className="pop" role="dialog" aria-label="Notifications">
          <div className="pop-head"><b>Notifications</b>{notes.length > 0 && <button className="btn quiet sm right" onClick={clearNotes}><Trash2 size={14} />Clear</button>}</div>
          <div className="pop-list">
            {notes.map((n) => <div key={n.id} className={cx("pop-item", n.tone)}><i /><div className="grow"><b>{n.title}</b>{n.message && <span>{n.message}</span>}</div><small>{ago(n.ts)}</small></div>)}
            {!notes.length && <div className="empty" style={{ padding: "26px 10px" }}><Bell size={26} strokeWidth={1.6} /><p>Nothing yet. Blocks, new animals and reminders show up here.</p></div>}
          </div>
        </div>
      )}
    </div>
  );
}

function UserMenu() {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const ref = useRef(null);
  useEffect(() => { if (!open) return; const f = (e) => !ref.current?.contains(e.target) && setOpen(false); const k = (e) => e.key === "Escape" && setOpen(false); document.addEventListener("mousedown", f); document.addEventListener("keydown", k); return () => { document.removeEventListener("mousedown", f); document.removeEventListener("keydown", k); }; }, [open]);
  if (!user) return null;
  return (
    <div className="menu-wrap" ref={ref} style={{ position: "relative" }}>
      <button className="user-chip" onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open} aria-label={`Account: ${user}`}><span className="user-av">{user[0].toUpperCase()}</span><span className="who">{user}</span></button>
      {open && (
        <div className="user-menu" role="menu">
          <div className="who-line"><b>{user}</b><small><Lock size={12} />Data encrypted</small></div>
          <button role="menuitem" onClick={() => { setOpen(false); localStorage.setItem("peersive-settings-tab", JSON.stringify("security")); nav("/settings"); }}><KeyRound size={16} />Security settings</button>
          <button role="menuitem" onClick={signOut}><LogOut size={16} />Sign out</button>
        </div>
      )}
    </div>
  );
}

export function TopBar() {
  const { live, settings, saveSettings, setPaletteOpen, setHelpOpen, setDailyOpen } = useApp();
  const loc = useLocation(), nav = useNavigate();
  const page = pageById(loc.pathname.split("/")[1]);
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => { const f = () => setScrolled(scrollY > 6); addEventListener("scroll", f, { passive: true }); return () => removeEventListener("scroll", f); }, []);
  const dark = document.documentElement.dataset.theme === "dark";
  const paused = live?.paused;
  const f = live?.focus;
  const label = f?.active ? `Focus ${clock(f.remaining_sec)}` : paused ? "Paused" : live?.state === "idle" ? `Away ${Math.max(1, Math.round((live.idle?.away_sec || 0) / 60))}m` : live?.website || live?.app || "Waiting";
  return (
    <header className={cx("topbar", scrolled && "scrolled")}>
      <div className="crumbs"><span>Peersive</span><span>/</span><b>{page?.title}</b></div>
      <div className="right row" style={{ gap: 10 }}>
        <button className={cx("live-chip", f?.active ? "focus" : live?.state === "tracking" && "on", live?.state === "idle" && "away")} onClick={() => nav(f?.active ? "/focus" : "/overview")} title={live?.state === "idle" ? "You look away. Tracking is paused until you're back." : "What's being tracked right now"}>
          <span className="dot" /><span className="ellipsis">{label}</span>
        </button>
        <button className="search-pill" onClick={() => setPaletteOpen(true)} aria-label="Search and commands"><Search size={16} /><span>Search or jump to…</span><span className="kbd">Ctrl K</span></button>
        <Btn icon variant="quiet" className="daily-btn" onClick={() => setDailyOpen(true)} aria-label="Today's quote and story" data-tip="Today's quote and story"><Sparkles size={18} /></Btn>
        <Btn icon variant="quiet" className="breathe-btn" onClick={() => playWellbeing({ mode: "breathe", minutes: 1 })} aria-label="Quick breathe" data-tip="Quick breathe, one minute"><Wind size={18} /></Btn>
        <Bell_ />
        <UserMenu />
        <Btn icon variant="quiet" className="hide-sm" onClick={() => setHelpOpen(true)} aria-label="Keyboard shortcuts"><CircleHelp size={18} /></Btn>
        <Btn icon variant="quiet" onClick={() => saveSettings({ theme: dark ? "light" : "dark" })} aria-label="Toggle theme">{dark ? <Sun size={18} /> : <Moon size={18} />}</Btn>
        <Btn onClick={() => api.post("/control", { action: paused ? "resume" : "pause" }).then(() => {})}>{paused ? <Play size={15} /> : <Pause size={15} />}<span className="hide-sm">{paused ? "Resume tracking" : "Pause tracking"}</span></Btn>
      </div>
    </header>
  );
}

export function BottomNav() {
  return (
    <nav className="bottom-nav" aria-label="Primary">
      {MOBILE_NAV.map((id) => { const p = pageById(id); return <NavLink key={id} to={`/${id}`} className={({ isActive }) => (isActive ? "active" : "")}><p.icon size={20} /><span>{p.title}</span></NavLink>; })}
      <NavLink to="/settings" className={({ isActive }) => (isActive ? "active" : "")}><SETTINGS_PAGE.icon size={20} /><span>More</span></NavLink>
    </nav>
  );
}
