import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { GrowthCard } from "../components/MlCards.jsx";
import { Link } from "react-router-dom";
import * as Lucide from "lucide-react";
import { Award, Box, CalendarDays, Check, CloudRain, Droplets, Flower2, GlassWater, History, Leaf, Lock, Map as MapIcon, Moon, PawPrint, Sparkles, Sun, TreePine, Trophy } from "lucide-react";
import { api } from "../api.js";
import { useApp } from "../store.jsx";
import { useFetch, useLocal } from "../hooks.js";
import { Btn, Card, CardHead, Chip, PageHead, Progress, Seg } from "../components/ui.jsx";
import Scene from "../forest/Scene.jsx";
import Ecosystem from "../forest/Ecosystem.jsx";
import PixelWorld, { WorldMap } from "../forest/PixelWorld.jsx";
const Scene3D = lazy(() => import("../forest/Scene3D.jsx"));
import { Animal, FACTS } from "../forest/animals.jsx";
import { WEATHER_ICON } from "./Hydration.jsx";
import { cx, liters, shortDate, shortDT } from "../util.js";

const STATES = [["rain", "Rain"], ["mist", "Drizzle"], ["sun", "Clear"], ["dry", "Dry"], ["drought", "Drought"]];
const STAT_LABEL = { goal_wins: "goals met", focus_sessions: "focus sessions", hydration_days: "water-goal days", journal_entries: "notebook pages", hydration_streak_best: "day water streak", blocks: "distractions resisted", streak_best: "days under your goal", focus_hours: "hours of focus" };
const STATE_NAME = { rain: "Rain", mist: "Drizzle", sun: "Clear skies", dry: "Dry", drought: "Drought" };
const TL_ICON = { animal: PawPrint, goal: Award, bloom: Flower2 };
const isNight = () => { const h = new Date().getHours(); return h >= 20 || h < 6; };

export default function Forest() {
  const { settings, toast } = useApp();
  const { data: f, reload } = useFetch("/forest", { interval: 30000, silent: true });
  const [preview, setPreview] = useState(null);
  const [night, setNight] = useState(isNight);
  const [season, setSeason] = useLocal("peersive-forest-season", "classic");
  const [busy, setBusy] = useState(false);
  const [picked, setPicked] = useState(null);
  const [view, setView] = useLocal("peersive-forest-view", "pixel"), [no3d, setNo3d] = useState(false);
  const [worldKey, setWorldKey] = useLocal("peersive-world", "meadow");
  const use3d = view === "3d" && !no3d;
  useEffect(() => { if (!f) return; try { const prev = +localStorage.getItem("peersive-forest-level") || 0; if (f.level.index > prev && prev > 0) toast({ tone: "good", title: `Your land grew into a ${f.level.name}`, message: "More trees, flowers and room for animals.", ms: 7000 }); localStorage.setItem("peersive-forest-level", String(f.level.index)); } catch {  } }, [f?.level.index]);

  const drink = async () => {
    setBusy(true);
    try {
      const r = await api.post("/hydration", { ml: settings.hydration_glass_ml || 250 });
      toast({ tone: "good", title: `+${liters(settings.hydration_glass_ml || 250)}`, message: r.summary.weather.label, ms: 2400 });
      await reload();
    } catch {  } finally { setBusy(false); }
  };

  const have = useMemo(() => (f ? f.animals.filter((a) => a.unlocked).map((a) => a.key) : []), [f]);
  if (!f) return <div className="page" />;

  const state = preview || f.weather.state;
  const unlocked = state === "drought" ? [] : have;
  const thirsty = state === "dry" ? have : [];
  const WIcon = WEATHER_ICON[state] || Sun;
  const hiding = f.animals.filter((a) => a.hiding).length;
  const lvl = f.level;
  const label = preview ? STATES.find(([k]) => k === preview)?.[1] : f.weather.label;

  return (
    <div className="page">
      <PageHead title="Forest" sub="A living world that grows with your habits. Hit goals, drink water, and the animals come.">
        <Btn variant="primary" onClick={drink} disabled={busy}><GlassWater size={16} />Drink a glass</Btn>
      </PageHead>

      <Card flush className="scene-card">
        <div className="scene-wrap">
          {view === "pixel" && f.worlds
            ? <PixelWorld f={f} worldKey={f.worlds.find((w) => w.key === worldKey && w.open) ? worldKey : "meadow"} onWorld={setWorldKey} weather={state} night={night} season={season} />
            : use3d
              ? <Suspense fallback={<Scene state={state} land={f.land} unlocked={unlocked} thirsty={thirsty} night={night} />}>
                  <Scene3D state={state} land={f.land} unlocked={unlocked} thirsty={thirsty} night={night} season={season} picked={picked} onPick={(k) => setPicked((p) => (p === k ? null : k))} onFail={() => setNo3d(true)} />
                </Suspense>
              : <Scene state={state} land={f.land} unlocked={unlocked} thirsty={thirsty} night={night} season={season} onPick={(k) => setPicked((p) => (p === k ? null : k))} picked={picked} />}
          <div className="scene-badge"><span className={`dot ${state}`}><WIcon size={16} /></span><div><b>{label}</b><small>{preview ? "Preview" : `${f.weather.score}/100 moisture`}</small></div></div>
          <div className="scene-level"><Trophy size={14} /><b>{lvl.name}</b><small>Level {lvl.index + 1}</small></div>
          {picked && (() => { const a = f.animals.find((x) => x.key === picked); return a ? (
            <div className="scene-pick" role="dialog" aria-label={a.name}><Animal id={a.key} size={56} />
              <div className="grow"><b>{a.name}</b><small>{a.thirsty ? "Thirsty. It needs rain." : "Happy in your forest."} Arrived when you hit: {a.how.replace(/\.$/, "").toLowerCase()}.</small><p>{FACTS[a.key]}</p></div>
              <button className="btn quiet icon sm" onClick={() => setPicked(null)} aria-label="Close">×</button></div>) : null; })()}
          {hiding > 0 && !preview && <div className="scene-note">{hiding} animal{hiding > 1 ? "s are" : " is"} hiding until the rain returns.</div>}
        </div>
        <div className="scene-bar">
          <span className="muted" style={{ fontSize: 12.5, fontWeight: 600 }}>View</span>
          <Seg size="sm" label="Forest view" value={view} options={[["pixel", "Pixel world"], ["3d", "3D"], ["classic", "Classic"]]} onChange={setView} />
          <span className="muted" style={{ fontSize: 12.5, fontWeight: 600 }}>Preview the weather</span>
          <Seg size="sm" label="Weather preview" value={preview || "live"} options={[["live", "Live"], ...STATES]} onChange={(k) => setPreview(k === "live" ? null : k)} />
          <span className="muted" style={{ fontSize: 12.5, fontWeight: 600 }}>Season</span>
          <Seg size="sm" label="Season" value={season} options={[["classic", "Classic"], ["spring", "Spring"], ["summer", "Summer"], ["autumn", "Autumn"], ["winter", "Winter"]]} onChange={setSeason} />
          <button className="btn sm quiet right" onClick={() => setNight((n) => !n)} aria-pressed={night}>{night ? <Sun size={15} /> : <Moon size={15} />}{night ? "Day" : "Night"}</button>
        </div>
      </Card>

      {f.worlds && <WorldMap f={f} worldKey={f.worlds.find((w) => w.key === worldKey && w.open) ? worldKey : "meadow"} onWorld={setWorldKey} weather={state} />}

      <div className="grid" style={{ marginTop: 20 }}>
        <Card className="col-3 keep stat"><div className="stat-ico"><Trophy size={18} /></div><div className="stat-l">Land level</div><div className="stat-v">{lvl.name}</div>
          <Progress value={lvl.progress} /><div className="hint" style={{ marginTop: 6 }}>{lvl.next_name ? `${lvl.points} / ${lvl.next_at} points to ${lvl.next_name}` : `${lvl.points} points. Fully grown.`}</div></Card>
        <Card className="col-3 keep stat"><div className="stat-ico"><Sparkles size={18} /></div><div className="stat-l">Animals</div><div className="stat-v">{f.unlocked_count}<small> / {f.total_animals}</small></div>
          <Progress value={(f.unlocked_count / f.total_animals) * 100} tone="good" /><div className="hint" style={{ marginTop: 6 }}>{f.total_animals - f.unlocked_count} still to meet</div></Card>
        <Card className="col-3 keep stat"><div className="stat-ico" style={{ color: "var(--water)" }}><Droplets size={18} /></div><div className="stat-l">Water today</div><div className="stat-v">{f.hydration.pct}<small>%</small></div>
          <Progress value={f.hydration.pct} tone="water" /><div className="hint" style={{ marginTop: 6 }}>{liters(f.hydration.today_ml)} of {liters(f.hydration.goal_ml)}</div></Card>
        <Card className="col-3 keep stat"><div className="stat-ico"><Award size={18} /></div><div className="stat-l">Goals met</div><div className="stat-v">{f.stats.goal_wins}</div>
          <div className="hint" style={{ marginTop: 10 }}>{f.land.trees} trees · {f.land.flowers} flowers{f.land.pond ? " · a pond" : ""}</div></Card>

        {f.tips.length > 0 && <Card className="col-12 tipbar"><div className="row wrap" style={{ gap: 18 }}>{f.tips.map((t, i) => <div className="tipline" key={i}><Leaf size={16} /><span>{t}</span></div>)}</div></Card>}

        {f.ecosystem && <Ecosystem eco={f.ecosystem} animals={f.animals} picked={picked} onPick={(k) => setPicked(k)} />}

        <Card className="col-12 keep inv">
          <CardHead title="In your land" sub="Things appear as you grow. Each one has a goal." />
          <div className="inv-grid">{(f.land.items || []).map((it) => (
            <div key={it.key} className={cx("inv-item", it.have && "have")}><span className="inv-ico">{it.have ? <Check size={14} strokeWidth={3} /> : <Lock size={13} />}</span><div><b>{it.name}</b><small>{it.have ? "In your forest" : it.hint}</small></div></div>))}</div>
        </Card>

        <Card className="col-7 keep quests">
          <CardHead title="Today's quests" sub={f.quests.all_done ? "All done. Your forest is in bloom." : "Finish all four for a bloom day (+10 forest points)"}>
            <span className="quest-count"><b>{f.quests.done}</b>/{f.quests.total}</span>
          </CardHead>
          <div className="quest-list">
            {f.quests.items.map((q) => (
              <div key={q.key} className={cx("quest", q.done && "done")}>
                <span className="quest-check" aria-hidden="true">{q.done ? <Check size={14} strokeWidth={3} /> : null}</span>
                <div className="grow"><b>{q.title}</b><small>{q.detail}</small><div style={{ marginTop: 6 }}><Progress value={q.progress * 100} tone={q.done ? "good" : ""} /></div></div>
                {!q.done && <Link className="btn sm" to={q.to}>{q.cta}</Link>}
              </div>
            ))}
          </div>
          {(f.quests.bloom_days > 0) && <div className="hint" style={{ marginTop: 10 }}><Flower2 size={13} style={{ verticalAlign: "-2px" }} /> {f.quests.bloom_days} bloom day{f.quests.bloom_days === 1 ? "" : "s"} so far{f.quests.bloom_streak > 1 ? ` · ${f.quests.bloom_streak} in a row` : ""}</div>}
        </Card>

        <div className="col-5 keep stack"><GrowthCard />
        <Card>
          <CardHead title="Forecast" sub="Tomorrow morning" />
          {f.weather.started === false ? <div className="hint">Log a drink to start the weather.</div> : (
            <div className="forecast flat">
              {[["if_goal", f.forecast.needed_ml > 0 ? `Reach your water goal (${liters(f.forecast.needed_ml)} to go)` : "You've reached your water goal"], ...(f.forecast.needed_ml > 0 ? [["if_stop", "Stop drinking for today"]] : [])].map(([k, label]) => { const I = WEATHER_ICON[f.forecast[k].state] || Sun; return (
                <div className={cx("fc", k === "if_goal" ? "good" : "bad")} key={k}><I size={18} /><span className="grow">{label}</span><b>{STATE_NAME[f.forecast[k].state]}</b></div>); })}
            </div>
          )}
          <div className="divider" />
          <CardHead title="Your land" sub={f.growth.next_level_in ? `${f.growth.next_level_in} points to ${lvl.next_name}` : "Fully grown"} />
          <div className="landstats">
            <div><TreePine size={18} /><b>{f.growth.trees}</b><small>trees</small></div>
            <div><Flower2 size={18} /><b>{f.growth.flowers}</b><small>flowers</small></div>
            <div><Leaf size={18} /><b>{f.growth.bushes}</b><small>bushes</small></div>
            <div><Droplets size={18} /><b>{f.growth.ponds}</b><small>pond{f.growth.ponds === 1 ? "" : "s"}</small></div>
          </div>
        </Card>
        </div>

        <Card className="col-6 keep">
          <CardHead title="Timeline" sub="What your forest has seen lately" />
          {f.timeline.length ? (
            <ol className="tl">
              {f.timeline.map((e, i) => { const I = TL_ICON[e.kind] || Sparkles; return (
                <li key={i} className={e.kind}><span className="tl-dot">{e.kind === "animal" ? <Animal id={e.key} size={30} /> : <I size={15} />}</span>
                  <div><b>{e.title}</b><small>{e.detail}</small></div><time>{shortDT(e.ts)}</time></li>); })}
            </ol>
          ) : <div className="hint">Nothing yet. Meet a goal or drink some water, and it shows up here.</div>}
        </Card>

        <Card className="col-6 keep">
          <CardHead title="Achievements" sub={`${f.achievements.filter((b) => b.done).length} of ${f.achievements.length} earned`} />
          <div className="achs">
            {f.achievements.map((b) => { const I = Lucide[b.icon] || Award; return (
              <div key={b.key} className={cx("ach", b.done && "got")} data-tip={`<b>${b.name}</b><div>${b.desc}</div>${b.done ? "" : `<div>${b.progress} / ${b.goal}</div>`}`}>
                <span className="ach-ico"><I size={20} strokeWidth={1.8} /></span><b>{b.name}</b>
                {b.done ? <small>Earned</small> : <small>{b.progress}/{b.goal}</small>}
              </div>); })}
          </div>
        </Card>

        <Card className="col-12">
          <CardHead title="Animal guide" sub={`${f.unlocked_count} of ${f.total_animals} discovered`} />
          <div className="codex">
            {f.animals.map((a) => (
              <div key={a.key} className={`dex ${a.unlocked ? "got" : "lock"} ${a.hiding ? "hide" : ""}`}>
                <div className="dex-art"><Animal id={a.key} size={74} locked={!a.unlocked} />{!a.unlocked && <span className="dex-lock"><Lock size={13} /></span>}</div>
                <div className="dex-body">
                  <b>{a.unlocked ? a.name : "Undiscovered"}</b>
                  {a.unlocked
                    ? <small>{a.hiding ? "Hiding from the drought" : a.thirsty ? "Thirsty. Needs rain." : `Arrived ${shortDate(a.unlocked_at.slice(0, 10))}`}</small>
                    : <><small>{a.how}</small><div style={{ marginTop: 8 }}><Progress value={(a.progress / a.goal) * 100} /></div><small className="prog">{a.progress} / {a.goal} {STAT_LABEL[a.stat]}</small></>}
                </div>
                {a.unlocked && (a.hiding ? <Chip tone="bad">Hiding</Chip> : a.thirsty ? <Chip tone="warn">Thirsty</Chip> : <Chip tone="good">Happy</Chip>)}
              </div>
            ))}
          </div>
        </Card>

        <Card className="col-12">
          <CardHead title="How your forest grows" />
          <div className="how">
            <div><TreePine size={20} /><b>Land</b><p>Every focus session, goal met, day at your water goal and notebook page earns points. Points grow trees, flowers, bushes and a pond.</p></div>
            <div><Droplets size={20} /><b>Weather</b><p>Your last few days of water set the weather. Keep pace and it rains. Slip behind and the soil dries. Several dry days in a row bring a drought.</p></div>
            <div><MapIcon size={20} /><b>Worlds</b><p>Points open seven worlds, from the Sunny Meadow to Starlight Isle. Walk between them through the glowing gates, open treasure chests for bonus points and meet the residents of each.</p></div>
            <div><Sun size={20} /><b>Sky</b><p>The sky follows today's screen time: bright and full of butterflies when little of it is distracting, clouded over when you pass your goal.</p></div>
            <div><Sparkles size={20} /><b>Animals</b><p>Animals arrive when you hit milestones, and stay. In a drought they hide, and they only come back once you've watered the land again.</p></div>
          </div>
        </Card>
      </div>
    </div>
  );
}
