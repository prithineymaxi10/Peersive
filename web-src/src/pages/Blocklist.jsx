import { useEffect, useRef, useState } from "react";
import { GatewayCard } from "../components/MlCards.jsx";
import { useSearchParams } from "react-router-dom";
import { AlertCircle, AppWindow, Bell, CheckCircle2, Clock, Eye, Globe, Plus, Power, Shield, Tag, Trash2, Type, Upload, XCircle } from "lucide-react";
import * as Lucide from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useDebounced, useFetch } from "../hooks.js";
import { Avatar, Btn, Card, CardHead, Chip, Empty, Field, PageHead, Switch } from "../components/ui.jsx";
import { BlockInput, Dropdown } from "../components/Combo.jsx";
import { cx, shortDT } from "../util.js";
import { TimeField } from "../components/Pickers.jsx";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const KIND = { website: "Website", app: "App", keyword: "Keyword" };
const MODES = {
  notify: ["Notify only", "Show a message, but leave windows alone."],
  close: ["Close the tab or window", "Closes the tab, or asks the app to close so it can offer to save."],
  terminate: ["End the app", "Ends the process immediately. Unsaved work in that app is lost."],
};
const HINTS = {
  website: ["Website", "youtube.com", "Blocks the site and its subdomains. Use the address, like reddit.com."],
  app: ["App", "Start typing, e.g. discord", "Pick a program that's running or that you've used. Matched exactly, never as a fragment."],
  keyword: ["Keyword", "fifa", "Blocks any window, tab or search containing this whole word. At least 3 letters."],
};
const pascal = (n) => n.split("-").map((w) => w[0].toUpperCase() + w.slice(1)).join("");
const scheduleText = (s) => {
  if (!s) return "Always";
  const d = s.days.length === 7 ? "Every day" : s.days.length === 5 && s.days.every((x, i) => x === i) ? "Mon–Fri" : s.days.map((x) => DAYS[x]).join(", ");
  return s.mode === "allow" ? `Allowed only · ${d}, ${s.start}–${s.end}` : `${d}, ${s.start}–${s.end}`;
};

const PRESETS = [
  ["Work hours", { days: [0, 1, 2, 3, 4], start: "09:00", end: "17:00" }],
  ["Evenings", { days: [0, 1, 2, 3, 4, 5, 6], start: "18:00", end: "23:00" }],
  ["Overnight", { days: [0, 1, 2, 3, 4, 5, 6], start: "22:00", end: "06:00" }],
  ["Weekends", { days: [5, 6], start: "00:00", end: "23:59" }],
  ["All day", { days: [0, 1, 2, 3, 4, 5, 6], start: "00:00", end: "23:59" }],
];
const same = (a, b) => a.start === b.start && a.end === b.end && a.days.join() === b.days.join();
function ScheduleEditor({ value, onChange, idp = "s" }) {
  const { days, start, end } = value;
  const allow = value.mode === "allow";
  const set = (patch) => onChange({ ...value, ...patch });
  const toggle = (i) => set({ days: days.includes(i) ? days.filter((x) => x !== i) : [...days, i].sort() });
  return (
    <div className="sched-ed">
      <div className="sched-presets" role="group" aria-label="Quick schedules">{PRESETS.map(([n, v]) => <button key={n} type="button" className="chip chip-btn" aria-pressed={same(value, v)} onClick={() => onChange({ ...v, mode: value.mode })}>{n}</button>)}</div>
      <div className="field"><span className="label">When it applies</span>
        <div className="row" role="group" aria-label="Schedule mode" style={{ gap: 8, flexWrap: "wrap" }}>
          <button type="button" className="chip chip-btn" aria-pressed={!allow} onClick={() => set({ mode: "block" })}>Block during these times</button>
          <button type="button" className="chip chip-btn" aria-pressed={allow} onClick={() => set({ mode: "allow" })}>Allow only during these times</button>
        </div></div>
      <div className="field"><span className="label">Days</span><div className="dayrow">{DAYS.map((d, i) => <button key={d} type="button" aria-pressed={days.includes(i)} onClick={() => toggle(i)}>{d}</button>)}</div></div>
      <div className="row" style={{ gap: 18, alignItems: "flex-end", flexWrap: "wrap" }}>
        <Field label="From" htmlFor={`${idp}1`}><TimeField id={`${idp}1`} value={start} onChange={(v) => set({ start: v })} style={{ width: 140 }} label="From" /></Field>
        <Field label="Until" htmlFor={`${idp}2`}><TimeField id={`${idp}2`} value={end} onChange={(v) => set({ end: v })} style={{ width: 140 }} label="Until" /></Field>
      </div>
      <div className={cx("hint", !days.length && "bad")} role={days.length ? undefined : "alert"}>
        {!days.length ? "Pick at least one day." : allow
          ? (start === end ? "Same start and end means the whole day." : `Usable only ${end < start ? `from ${start} until ${end} the next morning` : "between these times"}, on the days you picked. Blocked at every other time, including the days you did not pick.`)
          : start === end ? "Same start and end means the whole day." : end < start ? `Overnight: blocks from ${start} until ${end} the next morning.` : "Blocks only between these times, on the days you picked."}
      </div>
    </div>
  );
}

export default function Blocklist() {
  const { settings, saveSettings, toast, confirm, setOverlay, refresh } = useApp();
  const { data, reload } = useFetch("/blocklist");
  const ev = useFetch("/events?kind=block&limit=6", { silent: true });
  const [params] = useSearchParams();
  useEffect(() => { if (params.get("add")) setTimeout(() => document.getElementById("bv")?.focus(), 250); }, []);
  const [kind, setKind] = useState("website"), [value, setValue] = useState("");
  const [sched, setSched] = useState(false), [win, setWin] = useState({ days: [0, 1, 2, 3, 4], start: "09:00", end: "17:00" });
  const [editing, setEditing] = useState(null), [draftWin, setDraftWin] = useState(null);
  const [filter, setFilter] = useState("all");
  const [status, setStatus] = useState({ state: "idle" });
  const dv = useDebounced(value, 250);
  const [msg, setMsg] = useState(settings.trigger_message || ""), [hobby, setHobby] = useState(settings.hobby || "");

  useEffect(() => {
    if (!dv.trim()) { setStatus({ state: "idle" }); return; }
    let live = true;
    api.post("/validate-block", { kind, value: dv }, { silent: true }).then((r) => live && setStatus(r.ok ? { state: "ok", value: r.value } : { state: "bad", error: r.error })).catch(() => {});
    return () => { live = false; };
  }, [kind, dv]);
  useEffect(() => { setValue(""); setStatus({ state: "idle" }); }, [kind]);

  const add = async () => {
    if (sched && !win.days.length) { toast({ tone: "warn", title: "Pick at least one day", message: "Choose the days this block should run." }); return; }
    if (status.state !== "ok" || dv !== value) { if (!value.trim()) return; }
    try {
      await api.post("/blocklist", { kind, value, schedule: sched ? win : null });
      toast({ tone: "good", title: sched ? (win.mode === "allow" ? "Allowed-only schedule saved" : "Scheduled block saved") : "Added to your blocklist", message: status.value || value }); setValue(""); setStatus({ state: "idle" }); reload();
    } catch {  }
  };
  const items = data?.items || [];
  const manual = items.filter((i) => !i.source.startsWith("pack:"));
  const rows = manual.filter((i) => filter === "all" || (filter === "scheduled" ? !!i.schedule : i.kind === filter));
  const packCount = items.length - manual.length;
  const mode = settings.enforcement;
  const grace = settings.block_grace_seconds ?? 5;

  const togglePack = async (p) => { await api.post(`/packs/${p.key}`, { enabled: !p.enabled }); toast({ tone: "good", title: `${p.title} ${p.enabled ? "removed" : "added"}` }); reload(); };
  const remove = async (it) => { if (await confirm({ title: `Remove ${it.value}?`, body: "It will no longer be blocked.", confirm: "Remove", danger: true })) { await api.del(`/blocklist/${it.id}`); reload(); } };
  const upload = async (e) => { const f = e.target.files[0]; if (!f) return; const fd = new FormData(); fd.append("image", f); await api.upload("/trigger-image", fd); await refresh(); toast({ tone: "good", title: "Picture saved" }); };

  return (
    <div className="page">
      <PageHead title="Blocklist" sub="Sites, apps and words you don't want in the way." />
      <div className="grid">
        <Card className="col-12">
          <CardHead title="Add to your blocklist" />
          <div className="row wrap" style={{ alignItems: "flex-start" }}>
            <Field label="Type" style={{ width: 170 }}><Dropdown id="bl-type" label="Type" value={kind} onChange={setKind} options={[{ value: "website", label: "Website", icon: Globe, hint: "A site and its subdomains" }, { value: "app", label: "App", icon: AppWindow, hint: "A program on this computer" }, { value: "keyword", label: "Keyword", icon: Type, hint: "A word in a window or search" }]} /></Field>
            <Field label={HINTS[kind][0]} className="grow" style={{ minWidth: 260 }} htmlFor="bv"
              error={status.state === "bad" ? status.error : null} ok={status.state === "ok" ? <><CheckCircle2 size={14} />{kind === "keyword" ? `Will block the word “${status.value}”` : `Will block ${status.value}`}</> : null} hint={status.state === "idle" ? HINTS[kind][2] : null}>
              <BlockInput kind={kind} value={value} onChange={setValue} status={status} onEnter={add} />
            </Field>
            <div style={{ paddingTop: 26 }} className="row"><label className="row" style={{ gap: 8 }}><Switch checked={sched} onChange={setSched} label="Schedule" /><span>Only on a schedule</span></label>
              <Btn variant="primary" onClick={add} disabled={status.state !== "ok"}><Plus size={16} />Block it</Btn></div>
          </div>
          {sched && <div style={{ marginTop: 16, paddingTop: 16, borderTop: "1px solid var(--line)" }}><ScheduleEditor value={win} onChange={setWin} idp="ns" /></div>}
        </Card>

        <Card className="col-12"><CardHead title="Quick packs" sub="One tap adds a curated set of keywords. Matching is whole-word, so “line” won't block “online”." />
          <div className="cards">{data?.packs.map((p) => { const I = Lucide[pascal(p.icon)] || Lucide.Tag; return (
            <button key={p.key} className={cx("tile", p.enabled && "on")} aria-pressed={p.enabled} onClick={() => togglePack(p)}>
              <span className="ti"><I size={18} /></span><span style={{ flex: 1 }}><b>{p.title}</b><small>{p.description}</small><small style={{ marginTop: 4 }}>{p.keywords.length} keywords{p.enabled ? " · on" : ""}</small></span></button>); })}</div></Card>

        <div className="col-12"><GatewayCard onAdded={reload} /></div>

        <Card flush className="col-7 keep">
          <div className="row wrap" style={{ padding: "16px 20px", borderBottom: "1px solid var(--line)" }}><h2 style={{ fontSize: 15.5, fontWeight: 650 }}>Your blocklist</h2>
            <div className="right row" role="group" aria-label="Filter">{[["all", "All"], ["website", "Websites"], ["app", "Apps"], ["keyword", "Keywords"], ["scheduled", `Scheduled${manual.filter((x) => x.schedule).length ? ` · ${manual.filter((x) => x.schedule).length}` : ""}`]].map(([k, l]) => <button key={k} className="chip chip-btn" aria-pressed={k === filter} onClick={() => setFilter(k)}>{l}</button>)}</div></div>
          <div style={{ padding: "4px 20px 10px" }}>
            {rows.map((i) => (
              <div key={i.id} className="blk-item">
              <div className="list-row">
                {i.kind === "keyword" ? <span className="avatar neutral"><Tag size={15} /></span> : <Avatar name={i.value} />}
                <div className="grow"><div style={{ fontWeight: 580 }} className="ellipsis">{i.value}</div>
                  <div className="hint">{KIND[i.kind]} · {i.schedule ? scheduleText(i.schedule) : "Always"}</div>
                  {i.schedule && i.enabled && <div className={cx("sched-state", i.active_now && "on")}><span className="dot" />{i.schedule.mode === "allow"
                    ? (i.active_now ? `Blocked now · allowed again ${i.next?.label}` : `Allowed now · blocked again ${i.next?.label}`)
                    : (i.active_now ? `Blocking now · until ${i.next?.label}` : `Waiting · starts ${i.next?.label}`)}</div>}
                  {i.schedule && !i.enabled && <div className="sched-state">Paused</div>}</div>
                <Btn variant="quiet" size="sm" aria-label={`${i.schedule ? "Change schedule of" : "Schedule"} ${i.value}`} onClick={() => { if (editing === i.id) { setEditing(null); return; } setEditing(i.id); setDraftWin(i.schedule ? { ...i.schedule } : { days: [0, 1, 2, 3, 4], start: "09:00", end: "17:00" }); }}><Clock size={15} />{i.schedule ? "Edit" : "Schedule"}</Btn>
                <Switch checked={i.enabled} label={`Enable ${i.value}`} onChange={async (v) => { await api.patch(`/blocklist/${i.id}`, { enabled: v }); reload(); }} />
                <Btn variant="quiet" icon size="sm" aria-label={`Remove ${i.value}`} onClick={() => remove(i)}><Trash2 size={16} /></Btn>
              </div>
              {editing === i.id && draftWin && <div className="sched-panel">
                <ScheduleEditor value={draftWin} onChange={setDraftWin} idp={`e${i.id}`} />
                <div className="row" style={{ marginTop: 12 }}>
                  <Btn variant="primary" size="sm" disabled={!draftWin.days.length} onClick={async () => { await api.patch(`/blocklist/${i.id}`, { schedule: draftWin }); setEditing(null); toast({ tone: "good", title: "Schedule saved", message: i.value }); reload(); }}>Save schedule</Btn>
                  {i.schedule && <Btn size="sm" onClick={async () => { await api.patch(`/blocklist/${i.id}`, { schedule: null }); setEditing(null); toast({ tone: "good", title: "Now blocked all the time", message: i.value }); reload(); }}>Block all the time</Btn>}
                  <Btn size="sm" variant="quiet" onClick={() => setEditing(null)}>Cancel</Btn></div>
              </div>}
              </div>))}
            {data && !rows.length && <Empty icon={Shield} title={filter === "all" ? "Nothing on your blocklist" : filter === "scheduled" ? "No scheduled blocks yet" : "No matches for this filter"} body={filter === "scheduled" ? "Add something above with “Only on a schedule” on, or press Schedule on any item in your list." : "Add a website, app or keyword above, or switch on a pack."} />}
            {packCount > 0 && filter === "all" && <div className="hint" style={{ padding: "10px 0" }}>Plus {packCount} keywords from your active packs.</div>}
          </div>
        </Card>

        <div className="col-5 keep stack">
          <Card><CardHead title="When something is blocked" />
            <Field label="What should Peersive do?" hint={MODES[mode]?.[1]}><Dropdown id="bl-mode" label="Enforcement mode" value={mode} onChange={(v) => saveSettings({ enforcement: v }).then(() => toast({ tone: "good", title: "Saved", ms: 1500 }))} options={[["notify", Bell], ["close", XCircle], ["terminate", Power]].map(([k, icon]) => ({ value: k, label: MODES[k][0], hint: MODES[k][1], icon }))} /></Field>
            {mode !== "notify" && <Field label={`Warning time: ${grace === 0 ? "none" : `${grace} seconds`}`} hint="You get a notice first. With the browser extension it appears on the blocked page itself, then the tab moves to the block screen. Without it, a desktop notification appears and the tab closes after this delay." style={{ marginTop: 16 }}>
              <input type="range" min="0" max="15" value={grace} onChange={(e) => saveSettings({ block_grace_seconds: +e.target.value })} aria-label="Warning time in seconds" className="range" /></Field>}
          </Card>
          <Card><CardHead title="Recently stopped" sub="Your last few blocks" />
            {ev.data?.events.map((e) => <div className="list-row" key={e.id}><Avatar name={e.payload.name || "?"} size="sm" /><div className="grow"><b style={{ fontWeight: 580 }}>{e.payload.name}</b><div className="hint">{e.payload.source} · {shortDT(e.ts)}</div></div></div>)}
            {ev.data && !ev.data.events.length && <div className="hint">Nothing blocked yet. When something is, it shows up here.</div>}</Card>
          <Card><CardHead title="The block screen" />
            <div className="stack">
              <Field label="Message" htmlFor="msg"><input id="msg" className="input" maxLength={200} value={msg} onChange={(e) => setMsg(e.target.value)} /></Field>
              <Field label="Suggest something else to do" htmlFor="hb"><div className="row"><span className="muted">Instead,</span><input id="hb" className="input" maxLength={100} value={hobby} onChange={(e) => setHobby(e.target.value)} /></div></Field>
              <Field label="Picture (optional)"><div className="row">
                {settings.trigger_image && <img src={settings.trigger_image} alt="Block screen" style={{ width: 56, height: 40, objectFit: "cover", borderRadius: 8 }} />}
                <label className="btn sm"><Upload size={15} />Choose image<input type="file" accept="image/png,image/jpeg,image/gif,image/webp" className="sr" onChange={upload} /></label>
                {settings.trigger_image && <Btn size="sm" variant="quiet" onClick={async () => { await api.del("/trigger-image"); await refresh(); }}>Remove</Btn>}</div></Field>
              <div className="row"><Btn variant="primary" onClick={() => saveSettings({ trigger_message: msg, hobby }).then(() => toast({ tone: "good", title: "Block screen saved" }))}>Save</Btn>
                <Btn onClick={() => setOverlay({ preview: true, ev: { name: "example.com", source: "blocklist", message: msg, hobby, image: settings.trigger_image, action: "closing", grace } })}><Eye size={16} />Preview</Btn></div>
            </div></Card>
        </div>
      </div>
    </div>
  );
}
