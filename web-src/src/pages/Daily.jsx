import { useEffect, useMemo, useState } from "react";
import { TasteCard } from "../components/MlCards.jsx";
import { BookOpenText, Flame, Heart, Quote, Search, Sparkles } from "lucide-react";
import { Card, CardHead, Chip, Empty, PageHead, Seg, Skeleton } from "../components/ui.jsx";
import { QuoteArt, StoryReader, WeekDots, THEME_HUE, hueStyle, useSaved } from "../components/Daily.jsx";
import { Modal } from "../components/ui.jsx";
import { useFetch, useDebounced } from "../hooks.js";
import { api } from "../api.js";
import { cx } from "../util.js";

function MiniQuote({ q }) {
  const [saved, toggle] = useSaved("quote", q);
  return (
    <figure className="mini-quote" style={hueStyle(q.theme)}>
      <span className="mq-tag">{q.theme_name}</span>
      <blockquote>{q.text}</blockquote>
      <figcaption>{q.author}<button className={cx("heart", saved && "on")} onClick={toggle} aria-pressed={saved} aria-label={saved ? "Remove from saved" : "Save"}><Heart size={16} fill={saved ? "currentColor" : "none"} /></button></figcaption>
    </figure>
  );
}
function StoryTile({ s, open }) {
  const [saved] = useSaved("story", s);
  return (
    <button className="story-tile" style={hueStyle(s.theme)} onClick={() => open(s)}>
      <span className="mq-tag">{s.theme_name} · {s.minutes} min</span>
      <b>{s.title}</b><span className="st-moral">{s.moral}</span>
      {saved && <Heart className="st-heart" size={15} fill="currentColor" />}
    </button>
  );
}

export default function Daily() {
  const { data, reload } = useFetch("/daily");
  const [q, setQ] = useState(null), [s, setS] = useState(null), [busy, setBusy] = useState("");
  const [kind, setKind] = useState("quote"), [theme, setTheme] = useState(""), [onlySaved, setOnlySaved] = useState(false), [text, setText] = useState("");
  const dq = useDebounced(text, 200);
  const [reading, setReading] = useState(null);
  useEffect(() => { if (data) { setQ(data.quote); setS(data.story); api.post("/daily/seen", {}).then(reload).catch(() => {}); } }, [data?.date]);
  const lib = useFetch(`/daily/library?kind=${kind}&theme=${theme}&saved=${onlySaved ? 1 : 0}&q=${encodeURIComponent(dq)}`, { silent: true });
  const another = async (k) => { setBusy(k); try { const it = await api.get(`/daily/random?kind=${k}&exclude=${(k === "quote" ? q : s).id}`, { silent: true }); k === "quote" ? setQ(it) : setS(it); } finally { setBusy(""); } };
  const themes = useMemo(() => Object.entries(lib.data?.themes || {}), [lib.data]);
  if (!data || !q || !s) return <div className="page"><Skeleton h={54} w="40%" /><Skeleton h={300} /></div>;
  return (
    <div className="page">
      <PageHead title="Daily" sub="A quote and a short story, chosen for how your week is going.">
        {data.streak > 0 && <Chip tone="warn"><Flame size={13} />{data.streak}-day streak</Chip>}
        <Chip tone="info"><Heart size={13} />{data.saved_count} saved</Chip>
      </PageHead>
      <div className="grid">
        <div className="col-8 keep stack">
          <QuoteArt q={q} big busy={busy === "quote"} onAnother={() => another("quote")} onSaved={() => reload()} />
          <StoryReader s={s} busy={busy === "story"} onAnother={() => another("story")} onSaved={() => reload()} />
        </div>
        <div className="col-4 keep stack">
          <Card className="ritual"><CardHead title="Your daily ritual" />
            <div className="ritual-big"><Flame size={30} /><div><b>{data.streak}</b><span>day{data.streak === 1 ? "" : "s"} in a row</span></div></div>
            <WeekDots week={data.week} />
            <p className="hint" style={{ marginTop: 12 }}>Open Peersive each day and it greets you with something to read. {data.total_days} day{data.total_days === 1 ? "" : "s"} so far.</p>
          </Card>
          <TasteCard />
          <Card className="why"><CardHead title={`Today's theme: ${data.theme_name}`} />
            <div className="why-art" style={hueStyle(data.theme)}><Sparkles size={22} /></div>
            <p className="hint" style={{ marginTop: 10 }}>{data.reason}</p>
          </Card>
        </div>
      </div>
      <Card style={{ marginTop: 18 }}>
        <CardHead title="Library" sub="Browse everything, and keep what you like.">
          <Seg value={kind} label="Library type" options={[["quote", "Quotes"], ["story", "Stories"]]} onChange={setKind} />
        </CardHead>
        <div className="row wrap" style={{ marginBottom: 14, gap: 8 }}>
          <div className="search-in"><Search size={15} /><input className="input" placeholder={`Search ${kind === "quote" ? "quotes or authors" : "stories"}`} value={text} onChange={(e) => setText(e.target.value)} aria-label="Search the library" /></div>
          <button className={cx("chip chip-btn", !theme && "on")} aria-pressed={!theme} onClick={() => setTheme("")}>All</button>
          {themes.map(([k, name]) => <button key={k} className="chip chip-btn theme-chip" style={hueStyle(k)} aria-pressed={theme === k} onClick={() => setTheme(theme === k ? "" : k)}><i />{name}</button>)}
          <button className="chip chip-btn" aria-pressed={onlySaved} onClick={() => setOnlySaved((v) => !v)}><Heart size={13} />Saved</button>
        </div>
        {lib.data && (lib.data.items.length ? (
          kind === "quote" ? <div className="mq-grid">{lib.data.items.map((it) => <MiniQuote key={it.id} q={it} />)}</div>
            : <div className="st-grid">{lib.data.items.map((it) => <StoryTile key={it.id} s={it} open={setReading} />)}</div>
        ) : <Empty icon={onlySaved ? Heart : Search} title={onlySaved ? "Nothing saved yet" : "No matches"} body={onlySaved ? "Tap the heart on a quote or story to keep it here." : "Try a different word or theme."} />)}
      </Card>
      {reading && <Modal onClose={() => { setReading(null); lib.reload(); }} wide label={reading.title}><div className="daily-modal"><StoryReader s={reading} compact /></div></Modal>}
    </div>
  );
}
