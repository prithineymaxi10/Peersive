import { useMemo, useState } from "react";
import qrcode from "qrcode-generator";
import { Copy, Plug, Plus, RefreshCw, Smartphone, Trash2, TriangleAlert } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch } from "../hooks.js";
import { Btn, Card, CardHead, Chip, Empty, Switch } from "./ui.jsx";
import { dur } from "../util.js";

const Option = ({ title, hint, children }) => <div className="option"><div className="grow"><b>{title}</b>{hint && <div className="hint">{hint}</div>}</div>{children}</div>;

export function QR({ text, size = 176 }) {
  const svg = useMemo(() => {
    try {
      const q = qrcode(0, "M"); q.addData(text); q.make();
      const n = q.getModuleCount(); let d = "";
      for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) d += `M${c + 4} ${r + 4}h1v1h-1z`;
      return { n: n + 8, d };
    } catch { return null; }
  }, [text]);
  if (!svg) return null;
  return <svg role="img" aria-label={`QR code for ${text}`} width={size} height={size} viewBox={`0 0 ${svg.n} ${svg.n}`} shapeRendering="crispEdges" style={{ background: "#fff", borderRadius: 12 }}><path d={svg.d} fill="#0b0f1a" /></svg>;
}

const phoneJson = (device = "My phone") => `{"device": "${device}", "event": "open", "app": "%app"}`;

export default function Connections() {
  const { toast, confirm } = useApp();
  const c = useFetch("/connections");
  const d = c.data;
  const [name, setName] = useState(""), [fresh, setFresh] = useState(null), [busy, setBusy] = useState(false);
  const copy = (t, what = "Copied") => navigator.clipboard?.writeText(t).then(() => toast({ tone: "good", title: what }), () => {});
  const url = d?.lan?.urls?.[0] || "";

  const make = async () => {
    setBusy(true);
    try { const r = await api.post("/connections/tokens", { name: name.trim() || "My phone" }); setFresh(r); setName(""); c.reload(); }
    catch { toast({ tone: "bad", title: "Couldn't make a token" }); }
    setBusy(false);
  };
  const revoke = async (t) => {
    if (await confirm({ title: `Remove “${t.name}”?`, body: "Anything using this token stops being able to send data.", confirm: "Remove", danger: true })) { await api.del(`/connections/tokens/${t.id}`); c.reload(); }
  };
  const lan = async (v) => { const r = await api.post("/connections/lan", { enabled: v }); toast({ tone: "good", title: v ? "Phone access will turn on next start" : "Phone access will turn off next start", message: r.restart_needed ? "Quit Peersive from the tray icon and open it again." : undefined }); c.reload(); };
  const plug = async (v) => { await api.post("/plugins/enable", { enabled: v }); c.reload(); };
  const reload = async () => { await api.post("/plugins/reload", {}); toast({ tone: "good", title: "Plugins reloaded" }); c.reload(); };

  return (<>
    <Card><CardHead title="Phone and tablet" sub="Beta"><Chip tone={d?.lan?.enabled ? "good" : ""}>{d?.lan?.enabled ? "Reachable on your Wi-Fi" : "Computer only"}</Chip></CardHead>
      <p className="ink2">Open Peersive on your phone, and send your phone's own app time into the same charts, forest and limits. Your data stays on your computer: the phone only talks to it over your home Wi-Fi.</p>
      <Option title="Let my phone reach Peersive" hint="Peersive normally listens on this computer only. This lets devices on your Wi-Fi sign in too. Use it on a network you trust (your home, not a café); the sign-in password still applies. Takes effect the next time Peersive starts.">
        <Switch checked={!!d?.lan?.next_start} label="Let my phone reach Peersive" onChange={lan} /></Option>
      {d?.lan?.enabled && url && <div className="conn-pair">
        <QR text={url} />
        <div><b>Scan with your phone's camera</b><div className="hint">Both devices must be on the same Wi-Fi. Then sign in, and add it to your home screen: <b>Android Chrome</b> menu → <i>Install app</i> or <i>Add to Home screen</i>; <b>iPhone Safari</b> Share → <i>Add to Home Screen</i>.</div>
          <div className="row" style={{ marginTop: 10 }}><input className="input grow mono" readOnly value={url} aria-label="Address for your phone" onFocus={(e) => e.target.select()} /><Btn onClick={() => copy(url, "Address copied")}><Copy size={15} />Copy</Btn></div>
          {d.lan.urls.length > 1 && <div className="hint" style={{ marginTop: 6 }}>Other addresses: {d.lan.urls.slice(1).join(", ")}</div>}</div></div>}
      {d?.lan?.enabled && url && d.lan.listening === false && <div className="hint conn-note" role="alert"><TriangleAlert size={14} /> Peersive is not accepting connections at {url}. The copy running now (version {d.lan.version}) is probably an older one that only listens on this computer. Quit every Peersive (check Task Manager), install the latest version, and start it again.</div>}
      {d?.lan?.enabled && !url && <div className="hint conn-note"><TriangleAlert size={14} /> Phone access is on, but this computer has no Wi-Fi or network address right now. Connect to your Wi-Fi (or plug in a cable), then reopen this page.</div>}
      {d?.lan?.next_start && !d?.lan?.enabled && <div className="hint conn-note"><TriangleAlert size={14} /> Turned on. Quit Peersive completely (right-click the tray icon, then Quit; check Task Manager for any Peersive still running) and open it again to show the QR code.</div>}
      {!d?.lan?.next_start && d?.lan?.enabled && <div className="hint conn-note"><TriangleAlert size={14} /> Turned off. This takes effect after the next restart.</div>}
      <div className="hint conn-note"><TriangleAlert size={14} /> Over plain Wi-Fi the connection is not encrypted. Away from home, use a private network such as Tailscale rather than opening your router.</div>
    </Card>

    <Card style={{ marginTop: 18 }}><CardHead title="Send app usage from other devices" sub="API tokens" />
      <p className="ink2">A token lets one phone, script or program add screen time. Make one for each, name it after the device, and remove it any time. Rows from other devices are marked with the device's name in Activity.</p>
      <div className="row wrap" style={{ gap: 10 }}>
        <input className="input grow" value={name} maxLength={40} placeholder="Name, e.g. Pixel 8" aria-label="Token name" onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && make()} />
        <Btn variant="primary" disabled={busy} onClick={make}><Plus size={15} />Make a token</Btn></div>
      {fresh && <div className="conn-fresh" role="status"><b>Copy it now. It is shown only once.</b>
        <div className="row" style={{ marginTop: 8 }}><input className="input grow mono" readOnly value={fresh.token} aria-label="New token" onFocus={(e) => e.target.select()} /><Btn onClick={() => copy(fresh.token, "Token copied")}><Copy size={15} />Copy</Btn></div>
        <details style={{ marginTop: 10 }}><summary>How a phone uses it</summary>
          <p className="hint">Android with Tasker or MacroDroid, iPhone with Shortcuts: add an automation <i>when an app opens</i> (and <i>when the screen turns off</i>) that sends an HTTP POST to <span className="kbd">{(url || "http://YOUR-COMPUTER:5000")}/api/ingest/events</span> with the header <span className="kbd">Authorization: Bearer {fresh.token.slice(0, 7)}…</span> and this body:</p>
          <pre className="conn-code">{phoneJson(fresh.name)}</pre>
          <p className="hint">Peersive turns “opened” and “closed” into minutes for you. Full recipes, a one-line test and the format for batches are in <span className="kbd">docs/PHONE.md</span>.</p></details></div>}
      {d?.tokens?.length ? <div className="conn-list">{d.tokens.map((t) => (
        <div className="list-row" key={t.id}><span className="avatar neutral"><Smartphone size={15} /></span>
          <div className="grow"><div style={{ fontWeight: 580 }}>{t.name}</div><div className="hint mono">{t.prefix}… · {t.uses ? `used ${t.uses}× · last ${t.last_used?.slice(0, 16).replace("T", " ")}` : "not used yet"}</div></div>
          <Btn variant="quiet" icon size="sm" aria-label={`Remove ${t.name}`} onClick={() => revoke(t)}><Trash2 size={16} /></Btn></div>))}</div>
        : <Empty icon={Plug} title="No tokens yet" body="Make one above to connect a phone or a script." />}
      {d?.devices?.length > 0 && <><div className="st-h" style={{ marginTop: 18 }}>Devices that have reported</div>
        <div className="conn-list">{d.devices.map((x) => <div className="list-row" key={x.device}><span className="avatar neutral"><Smartphone size={15} /></span><div className="grow"><b style={{ fontWeight: 580 }}>{x.device}</b><div className="hint">{dur(x.seconds)} in total · last {x.last?.slice(0, 16).replace("T", " ")}</div></div></div>)}</div></>}
    </Card>

    <Card style={{ marginTop: 18 }}><CardHead title="Scripts and plugins" sub="Bring in anything else"><Chip tone={d?.plugins?.enabled ? "good" : ""}>{d?.plugins?.enabled ? "Plugins on" : "Plugins off"}</Chip></CardHead>
      <Option title="Events folder" hint="Any program can feed Peersive: write one JSON event per line to a .jsonl file in this folder. Peersive reads it within a minute, stores the good lines and moves the file to a done folder. Always on, nothing is run.">
        <Btn onClick={() => copy(d?.inbox || "", "Folder path copied")}><Copy size={15} />Copy path</Btn></Option>
      <input className="input mono" readOnly value={d?.inbox || ""} aria-label="Events folder" style={{ marginTop: 8 }} onFocus={(e) => e.target.select()} />
      <Option title="Python plugins" hint="Small Python files that add data sources, category rules, blocking packs or react to blocks and focus sessions. A plugin runs with the same rights as Peersive, so only switch this on for files you wrote or trust.">
        <Switch checked={!!d?.plugins?.enabled} label="Python plugins" onChange={plug} /></Option>
      {d?.plugins?.enabled && <>
        <div className="row" style={{ margin: "8px 0" }}><input className="input grow mono" readOnly value={d.plugins.folder} aria-label="Plugins folder" onFocus={(e) => e.target.select()} /><Btn onClick={reload}><RefreshCw size={15} />Reload</Btn></div>
        {d.plugins.loaded.length ? <div className="conn-list">{d.plugins.loaded.map((p) => (
          <div className="list-row" key={p.name}><span className="avatar neutral"><Plug size={15} /></span>
            <div className="grow"><div style={{ fontWeight: 580 }}>{p.title} <span className="hint mono">{p.file}</span></div>
              <div className="hint">{p.error ? <span style={{ color: "var(--bad, #c2412d)" }}>Stopped: {p.error}</span> : [p.sources.length && `${p.sources.length} data source${p.sources.length > 1 ? "s" : ""}`, p.rules && `${p.rules} category rules`, p.packs && `${p.packs} pack${p.packs > 1 ? "s" : ""}`, p.hooks.length && `reacts to ${p.hooks.join(", ")}`].filter(Boolean).join(" · ") || "Loaded"}</div></div>
            <Chip tone={p.error ? "bad" : "good"}>{p.error ? "Error" : "Running"}</Chip></div>))}</div>
          : <Empty icon={Plug} title="No plugins found" body="Put a .py file with a register(api) function in the folder above, then press Reload. Examples are in the plugins/examples folder of the source, and docs/PLUGINS.md explains each call." />}
        {d.plugins.log.length > 0 && <details style={{ marginTop: 10 }}><summary>Plugin messages</summary><pre className="conn-code">{d.plugins.log.map((l) => `${l.ts.slice(11, 19)} ${l.plugin}: ${l.message}`).join("\n")}</pre></details>}</>}
    </Card>
  </>);
}
