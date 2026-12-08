"""Notebook code, part C: TF-IDF nearest neighbours + ridge, Markov chain, Huber trend + Monte Carlo, Thompson-sampling bandit."""
from build_notebooks import BOOTSTRAP, USAGE_PREP, C, M, S, source


@source("notes")
def notes():
    return [["note", "usage", "focus_session"],
        S("Preprocess: the written pages", "Each page keeps its title (counted twice, so it weighs more), its body, its tags and its mood. Pages with fewer than 8 words are dropped. The tags are stored as a JSON list in the file."),
        C('''import json
nt = raw[raw["record_type"] == "note"].copy()
nt["tags"] = nt["tags"].map(lambda s: [str(t).lower() for t in json.loads(s)] if s else []); nt["mood"] = pd.to_numeric(nt["mood"], errors="coerce")
nt = nt[(nt["title"] + " " + nt["body"]).str.split().str.len() >= 8].reset_index(drop=True)
nt["text"] = nt["title"] + " " + nt["title"] + " " + nt["body"]
print(f"{len(nt)} pages, {nt['tags'].map(bool).sum()} with tags, {nt['mood'].notna().sum()} with a mood"); nt[["day", "title", "tags", "mood"]].head(8)'''),
        S("Preprocess: words as numbers", "TF-IDF turns each page into a vector of word and word-pair weights (ordinary words like *the* are ignored; a word that appears on every page gets little weight). The similarity of two pages is the cosine of their vectors."),
        C('''from sklearn.feature_extraction.text import TfidfVectorizer
vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1, max_df=0.9)
Mx = vec.fit_transform(nt["text"]); S_ = (Mx @ Mx.T).toarray(); np.fill_diagonal(S_, 0)
print("pages x features:", Mx.shape); pd.DataFrame(S_[:8, :8], columns=nt["title"][:8].str[:12], index=nt["title"][:8].str[:12]).round(2)'''),
        S("Train and predict: tags from the 5 most similar pages", "No fitting is needed for nearest neighbours: for a page, find the 5 most similar *other* pages and let their tags vote, weighted by similarity. To score it we hide each page in turn (**leave-one-out**) and ask whether the top suggested tag is really on the page."),
        C('''from collections import Counter
allt = Counter(t for ts in nt["tags"] for t in ts); common = allt.most_common(1)[0][0]
hits, base_hits, rows = [], [], []
for i in np.where(nt["tags"].map(bool))[0]:
    votes = Counter()
    for j in np.argsort(-S_[i])[:5]:
        for t in nt["tags"][j]: votes[t] += S_[i, j]
    if not votes: continue
    top = votes.most_common(1)[0][0]; hits.append(top in nt["tags"][i]); base_hits.append(common in nt["tags"][i])
    rows.append({"title": nt["title"][i], "real tags": nt["tags"][i], "suggested": top, "right": top in nt["tags"][i]})
display(pd.DataFrame(rows).head(10))
def related(i, k=3): return [(nt["title"][j], nt["day"][j], round(float(S_[i, j]), 2)) for j in np.argsort(-S_[i])[:k]]
print("Related pages for:", nt["title"][0]); related(0)'''),
        S("Train and predict: mood from the words and the day's numbers", "A **ridge regression** guesses the 1–5 mood from the page's words plus four numbers about that day (hours on screen, distracting share, productive share, focus hours). Checked leave-one-out again."),
        C(USAGE_PREP.replace("u = raw", "u = raw", 1) + '''
fs = raw[raw["record_type"] == "focus_session"].copy(); fs["day"] = pd.to_datetime(fs["ts"]).dt.date; focus_h = fs.groupby("day")["actual_sec"].apply(lambda s: s.astype(float).sum() / 3600)
def day_feats(day):
    d = pd.to_datetime(day).date(); a = hourly.get(d)
    if a is None or a.sum() == 0: return [0.0, 0.0, 0.0, 0.0]
    T = float(a.sum()); return [T / 3600, a[:, 2].sum() / T, a[:, 0].sum() / T, float(focus_h.get(d, 0.0))]
from scipy.sparse import csr_matrix, hstack
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
mi = np.where(nt["mood"].notna())[0]; y = nt["mood"].values[mi].astype(float)
Fd = np.array([day_feats(nt["day"][i]) for i in mi]); sc = StandardScaler().fit(Fd)
Xm = hstack([Mx[mi], csr_matrix(sc.transform(Fd))]).tocsr()
errs, base_errs, preds = [], [], []
for k in range(len(y)):
    tr = [j for j in range(len(y)) if j != k]; r = Ridge(alpha=1.5).fit(Xm[tr], y[tr]); p = float(np.clip(r.predict(Xm[k])[0], 1, 5))
    preds.append(p); errs.append(abs(p - y[k])); base_errs.append(abs(y[tr].mean() - y[k]))
print(f"{len(y)} pages with a mood")
pd.DataFrame({"page": nt["title"].values[mi], "real mood": y, "predicted": np.round(preds, 1)}).head(10)'''),
        S("Model accuracy", "Tag suggestion: how often the top suggestion is a real tag. Mood: the average miss, in mood points (1–5)."),
        C('''tag_prec = float(np.mean(hits)); mae = float(np.mean(errs)); base_mae = float(np.mean(base_errs))
print(f"tag suggestion: right {tag_prec:.0%} of the time over {len(hits)} tagged pages")
print(f"mood guess    : off by {mae:.2f} points on average (a plain average would be off by {base_mae:.2f})")
plt.figure(figsize=(5, 3.4)); plt.scatter(y + np.random.default_rng(0).normal(0, .05, len(y)), preds, color="#6c5ce7"); plt.plot([1, 5], [1, 5], "k--", lw=1); plt.xlabel("real mood"); plt.ylabel("predicted"); plt.title("Mood, leave-one-out"); plt.show()'''),
        S("Benchmark against the baselines", "Tags: baseline is **always suggesting your most-used tag**. Mood: baseline is **always guessing your average mood** (from the other pages)."),
        C('''base_prec = float(np.mean(base_hits)); tag_imp = 1 - (1 - tag_prec) / (1 - base_prec) if base_prec < 1 else 0.0; mood_imp = 1 - mae / base_mae if base_mae > 1e-9 else 0.0
print(f"tags: {tag_prec:.0%} vs {base_prec:.0%} for the baseline -> mistakes removed {tag_imp:+.1%} -> {verdict(tag_imp)}")
print(f"mood: {mae:.2f} vs {base_mae:.2f} for the baseline -> {mood_imp:+.1%} -> {verdict(mood_imp)}")
improvement = tag_imp
fig, ax = plt.subplots(1, 2, figsize=(8, 2.6)); ax[0].bar(["baseline", "model"], [base_prec, tag_prec], color=["#b9b4d9", "#6c5ce7"]); ax[0].set_title("Tag right (higher is better)"); ax[1].bar(["baseline", "model"], [base_mae, mae], color=["#b9b4d9", "#6c5ce7"]); ax[1].set_title("Mood miss (lower is better)"); plt.show()'''),
        S("Stability", "Only a few dozen pages, so a wide range here is expected. Resampling the pages shows how much."),
        C('''err_model = 1 - np.array(hits, float); err_base = 1 - np.array(base_hits, float)
''' + BOOTSTRAP.replace("{unit}", "tagged pages")),
        S("Predict right now", "Write a new page and get suggestions."),
        C('''new_title, new_body = "Quiet focus morning", "Turned off my phone, wrote code for two hours without a break and felt calm and proud of the progress."
q = f"{new_title} {new_title} {new_body}"; sims = (Mx @ vec.transform([q]).T).toarray().ravel(); order = [i for i in np.argsort(-sims) if sims[i] > 0.05][:4]
votes = Counter()
for i in order:
    for t in nt["tags"][i]: votes[t] += sims[i]
tot = sum(sims[i] for i in order) or 1
print("related pages:", [(nt["title"][i], round(float(sims[i]), 2)) for i in order[:3]]); print("suggested tags:", [(t, round(float(s / tot), 2)) for t, s in votes.most_common(4)])
Xn = hstack([vec.transform([q]), csr_matrix(sc.transform([day_feats(days_all[-2])]))]).tocsr()
print(f"guessed mood: {float(np.clip(Ridge(alpha=1.5).fit(Xm, y).predict(Xn)[0], 1, 5)):.1f} / 5" + ("" if mae < base_mae else "   (the app hides this: it does not beat guessing your average)"))'''),
        S("Conclusion"),
        C('''print(f"Tags: {tag_prec:.0%} right vs {base_prec:.0%} for the baseline ({tag_imp:+.1%}, {verdict(tag_imp)}). Mood: {mae:.2f} vs {base_mae:.2f} ({mood_imp:+.1%}, {verdict(mood_imp)}).")'''),
        M("**Caveats.** The sample pages are written from a handful of templates, so similar pages are easy to find: real writing will score lower. The app only shows the mood guess when it beats the plain average."),
    ]


@source("gateways")
def gateways():
    return [["usage"],
        S("Preprocess: the order you moved between apps", "Every usage row of 5 seconds or more becomes a step: the website (or the app if it is not a website), lower-case. Repeats of the same item on the same day are merged. The result is one chronological list of what you were on."),
        C(USAGE_PREP),
        C('''uu = u[u["sec"] >= 5].sort_values("ts"); uu = uu.assign(item=np.where((uu["is_website"].astype(str).isin(["1", "1.0"])) & (uu["website"] != ""), uu["website"], uu["app_display"]))
seq, last = [], None
for r in uu.itertuples():
    item = str(r.item).strip().lower()
    if not item: continue
    if last and last["item"] == item and last["day"] == str(r.day): last["sec"] += r.sec; continue
    last = {"t": r.ts.isoformat(), "day": str(r.day), "item": item, "cls": r.cls, "sec": r.sec}; seq.append(last)
print(f"{len(seq):,} steps; most common:", Counter(s["item"] for s in seq).most_common(5)) if (Counter := __import__("collections").Counter) else None
pd.DataFrame(seq[:8])'''),
        S("Train: counting what follows what", "Three tables are counted from the training part (the first 70% of steps): `T[a][b]` = how often *b* came right after *a*; `H[bucket]` = what you open at each time of day (night, morning, afternoon, evening); `glob` = overall use."),
        C('''from collections import defaultdict
bucket = lambda t: 0 if int(t[11:13]) < 6 else 1 if int(t[11:13]) < 12 else 2 if int(t[11:13]) < 18 else 3
def tables(sq):
    T = defaultdict(Counter)
    for a, b in zip(sq, sq[1:]):
        if a["day"] == b["day"]: T[a["item"]][b["item"]] += 1
    H = defaultdict(Counter)
    for s in sq: H[bucket(s["t"])][s["item"]] += 1
    return T, H, Counter(s["item"] for s in sq)
def top(T, H, glob, a, b, k, n=3):
    """Rank what comes next: after an item seen often, trust what usually followed it; after a rare one lean on the time of day. k = how many sightings it takes to trust the first."""
    na = sum(T[a].values()) if a in T else 0
    hist = H[b] if sum(H[b].values()) >= 20 else glob; tot = max(1, sum(hist.values()))
    cands = (set(T[a]) | {i for i, _ in hist.most_common(8)}) if a in T else {i for i, _ in hist.most_common(8)}
    sc = {i: (T[a][i] / (na + k) if na else 0.0) + (k / (na + k)) * (hist[i] / tot) for i in cands}
    return [i for i, _ in sorted(sc.items(), key=lambda kv: -kv[1])[:n]]
def evaluate(sq, T, H, glob, k, start=0):
    h1 = h3 = n = 0; rows = []
    for a, b in zip(sq[start:], sq[start + 1:]):
        if a["day"] != b["day"]: continue
        p = top(T, H, glob, a["item"], bucket(b["t"]), k); n += 1; h1 += b["item"] == p[0]; h3 += b["item"] in p; rows.append((a["item"], b["item"], p))
    return h1, h3, n, rows
cut = int(0.7 * len(seq)); inner_cut = int(0.7 * cut)                       # choose k on the training part only
Ti, Hi, gi = tables(seq[:inner_cut]); scores = {k: evaluate(seq[:cut], Ti, Hi, gi, k, start=inner_cut)[1] / max(1, evaluate(seq[:cut], Ti, Hi, gi, k, start=inner_cut)[2]) for k in (1.0, 4.0, 12.0, 40.0)}
K = max(scores, key=lambda k: (scores[k], -k)); print("smoothing choice (top-3 on a slice of the training part):", {k: round(v, 3) for k, v in scores.items()}, "-> k =", K)
T, H, glob = tables(seq[:cut]); top_glob = [i for i, _ in glob.most_common(3)]; print("train steps", cut, "| test steps", len(seq) - cut)'''),
        S("Predict", "For the later 30% of steps: given the app you are on and the time of day, which 3 apps are likely next?"),
        C('''h1, h3, n, rows = evaluate(seq, T, H, glob, K, start=cut)
pd.DataFrame([{"was on": a, "really went to": b, "top-3 guess": ", ".join(p), "hit": b in p} for a, b, p in rows[:12]])'''),
        S("Model accuracy"),
        C('''print(f"top-1 {h1 / n:.1%}   top-3 {h3 / n:.1%}   over {n} later switches")'''),
        S("Benchmark against the baseline", "Baseline: **always guess your three most-used apps**."),
        C('''b1 = sum(b == top_glob[0] for _, b, _ in rows); b3 = sum(b in top_glob for _, b, _ in rows)
improvement = 1 - (1 - h3 / n) / max(1e-6, 1 - b3 / n)
print(f"top-1 {h1 / n:.1%} vs {b1 / n:.1%} | top-3 {h3 / n:.1%} vs {b3 / n:.1%} -> misses removed {improvement:+.1%} -> {verdict(improvement)}")
plt.figure(figsize=(6, 2.8)); x = np.arange(2); plt.bar(x - .18, [b1 / n, b3 / n], .36, color="#b9b4d9", label="most-used apps"); plt.bar(x + .18, [h1 / n, h3 / n], .36, color="#6c5ce7", label="Markov chain"); plt.xticks(x, ["top-1", "top-3"]); plt.legend(); plt.title("Next-app accuracy"); plt.show()'''),
        S("Stability"),
        C('''err_model = np.array([b not in p for _, b, p in rows], float); err_base = np.array([b not in top_glob for _, b, _ in rows], float)
''' + BOOTSTRAP.replace("{unit}", "later switches")),
        S("Predict right now", "Which items lead you into distracting ones? From all steps: for each item you leave, the share of times the next item was distracting."),
        C('''Tall = tables(seq)[0]; cls_of = {s["item"]: s["cls"] for s in seq}; g = []
for a, nxt in Tall.items():
    tot = sum(nxt.values())
    if tot < 8 or cls_of.get(a) == "distracting": continue
    dist = {b: c for b, c in nxt.items() if cls_of.get(b) == "distracting"}; p = sum(dist.values()) / tot
    if p >= 0.25: g.append({"item": a, "leaves": tot, "share going to a distraction": round(p, 2), "usually to": ", ".join(b for b, _ in sorted(dist.items(), key=lambda kv: -kv[1])[:3])})
pd.DataFrame(g).sort_values("share going to a distraction", ascending=False).head(8) if g else "no item is a clear gateway in this data"'''),
        S("Conclusion"),
        C('''print(f"Markov chain: top-3 {h3 / n:.0%} vs {b3 / n:.0%} for the most-used apps ({improvement:+.1%}, {verdict(improvement)}); top-1 {h1 / n:.0%} vs {b1 / n:.0%}.")'''),
        M("**Caveats.** The sample's app switching follows planted habits, which a Markov chain is made to find. Real behaviour is noisier."),
    ]


@source("growth")
def growth():
    return [["usage", "focus_session", "note", "event", "water"],
        S("Preprocess: one number per day for each thing that grows the forest", "From the file: completed focus sessions and focus hours, notebook pages written, blocked distractions (`event` rows of kind *block*), and days the water reached the 2,500 ml goal. Missing days count as 0. (Goal wins are not in the csv, so they are left out here.)"),
        C('''import datetime as dt, json
def to_day(s): return pd.to_datetime(s).dt.date
fs = raw[raw["record_type"] == "focus_session"].copy(); fs["day"] = to_day(fs["ts"]); fs = fs[fs["completed"].astype(str).isin(["1", "1.0"])]; fs["h"] = fs["actual_sec"].astype(float) / 3600
nt = raw[(raw["record_type"] == "note") & (raw["body"] != "")].copy(); nt["day"] = to_day(nt["day"])
ev = raw[(raw["record_type"] == "event") & (raw["kind"] == "block")].copy(); ev["day"] = to_day(ev["ts"])
wt = raw[raw["record_type"] == "water"].copy(); wt["day"] = to_day(wt["ts"]); wt["ml"] = wt["ml"].astype(float); wml = wt.groupby("day")["ml"].sum()
us = raw[raw["record_type"] == "usage"]; last_day = to_day(us["ts"]).max()           # "today" = the last day in the file
first = min(fs["day"].min(), nt["day"].min(), ev["day"].min(), wt["day"].min(), to_day(us["ts"]).min()); span = min((last_day - first).days + 1, 120); first = last_day - dt.timedelta(days=span - 1)
cal = [first + dt.timedelta(days=i) for i in range(span)]
col = lambda s: np.array([float(s.get(d, 0.0)) for d in cal])
series = {"focus_sessions": col(fs.groupby("day").size()), "focus_hours": col(fs.groupby("day")["h"].sum()), "hydration_days": col((wml >= 2500).astype(float)),
          "journal_entries": col(nt.groupby("day").size()), "blocks": col(ev.groupby("day").size())}
S_ = pd.DataFrame(series, index=cal); print(f"{span} days, {first} to {last_day}"); display(S_.describe().loc[["mean", "max"]].round(2).T.join(S_.sum().rename("total")))
S_.rolling(7).sum().plot(subplots=True, figsize=(10, 7), color="#6c5ce7", legend=False, title=list(series)); plt.suptitle("7-day totals"); plt.tight_layout(); plt.show()'''),
        S("Train: six ways to estimate the pace", "`last7`: the mean of the last 7 days. `mean`: the mean of the last 28. `ewma`: recent days count more. `median`: the middle one of the last four weekly totals. `huber`: a robust straight line through the last weekly totals, extended one week and trusted only 60%. `blend`: the average of those five, because each errs differently. The method is **chosen on the first half of the backtest cut-offs** and judged on the second half."),
        C('''from sklearn.linear_model import HuberRegressor
HORIZON, WINDOW, DAMP = 7, 28, 0.6
METHODS = ("blend", "huber", "last7", "mean", "ewma", "median")
def rate(y, how):
    """Expected increment per day over the next week, from the days before."""
    y = y[-WINDOW:]
    if not len(y): return 0.0
    if how == "last7": return float(y[-7:].mean())
    if how == "mean": return float(y.mean())
    if how == "ewma":                                         # recent days count more: a weight halves every 10 days
        w = 0.5 ** (np.arange(len(y))[::-1] / 10.0); return float((w * y).sum() / w.sum())
    if how == "median":                                       # the middle week of the last four, so one freak week cannot move it
        k4 = len(y) // 7; return float(np.median(y[len(y) - 7 * k4:].reshape(k4, 7).sum(axis=1)) / 7.0) if k4 >= 2 else float(y.mean())
    if how == "blend":                                        # the average of the other five estimates: each errs differently
        return float(np.mean([rate(y, h) for h in ("huber", "last7", "mean", "ewma", "median")]))
    k = len(y) // 7
    if k < 3 or float(y.std()) == 0: return float(y.mean())
    w = y[len(y) - 7 * k:].reshape(k, 7).sum(axis=1); t = np.arange(k, dtype=float)
    try: nxt = float(HuberRegressor(alpha=1e-3, epsilon=1.35, max_iter=200).fit(t[:, None], w).predict([[float(k)]])[0])
    except Exception: return float(y.mean())
    level = float(w.mean()); return float(max(0.0, (level + DAMP * (nxt - level)) / 7.0))
scale = {k: max(float(v.sum()) / len(v), 1e-6) for k, v in series.items()}
n = span; cuts = list(range(max(14, n - 35), n - HORIZON + 1, 3)); print(f"{len(cuts)} backtest cut-offs:", cal[cuts[0]], "...", cal[cuts[-1]])
err = {h: np.array([[abs(rate(v[:c], h) * HORIZON - v[c:c + HORIZON].sum()) / (scale[k] * HORIZON) for k, v in series.items()] for c in cuts]) for h in METHODS}   # cuts x stats
half = len(cuts) // 2 if len(cuts) >= 4 else 0
first_half = {h: round(float((e[:half] if half else e).mean()), 3) for h, e in err.items()}
best_how = min(err, key=lambda h: err[h][:half].mean() if half else err[h].mean())
print("error on the FIRST half of the cut-offs (where the choice is made):", first_half); print("method chosen:", best_how)'''),
        S("Predict", "At each cut-off the method forecasts the next 7 days of every stat. Here is one (the last) next to what happened."),
        C('''c = cuts[-1]; tab = pd.DataFrame({k: {"forecast, next 7 days": rate(v[:c], best_how) * 7, "really happened": v[c:c + 7].sum(), "last-7-days rule": rate(v[:c], "last7") * 7} for k, v in series.items()}).T
print("forecast made at", cal[c]); tab.round(2)'''),
        S("Model accuracy", "The error is scaled by each stat's usual weekly pace so stats are comparable (0.2 = 20% of a normal week). Judged only on the **later** half of the cut-offs."),
        C('''held = slice(half, None); acc = {h: float(e[held].mean()) for h, e in err.items()}; print({h: round(v, 3) for h, v in acc.items()}, f"| {len(cuts[held])} held-out cut-offs")
pd.DataFrame(err[best_how][held], index=[cal[c] for c in cuts[held]], columns=list(series)).round(2)'''),
        S("Benchmark against the baseline", "Baseline: **the next week looks like the last 7 days**."),
        C('''improvement = 1 - acc[best_how] / acc["last7"]
print(f"{best_how}: {acc[best_how]:.3f} vs last-7-days {acc['last7']:.3f} -> {improvement:+.1%} -> {verdict(improvement)}")
pd.Series(acc).sort_values().plot.bar(figsize=(6, 3), color=["#6c5ce7" if h == best_how else "#b9b4d9" for h in pd.Series(acc).sort_values().index]); plt.ylabel("scaled error (lower is better)"); plt.title("Weekly forecast error, held-out cut-offs"); plt.show()'''),
        S("Stability", "Few cut-offs, so the resampling unit is each (cut-off, stat) pair; treat the range as a rough guide."),
        C('''err_model = err[best_how][held].ravel(); err_base = err["last7"][held].ravel()
''' + BOOTSTRAP.replace("{unit}", "(cut-off, stat) pairs")),
        S("Predict right now", "When will the next milestones arrive? The app's first animals (3 focus sessions, 5 water days...) have all arrived within 4 months of this data, so we use the *next round number* for each stat. A Monte-Carlo redraws recent days (scaled to the forecast pace) 300 times to see how long it takes."),
        C('''steps = {"focus_sessions": 10, "focus_hours": 10, "hydration_days": 10, "journal_entries": 10, "blocks": 25}
hist = {k: v[:-1] for k, v in series.items()}; rates = {k: rate(hist[k], best_how) for k in series}; rng = np.random.default_rng(11); out = []
for stat, step in steps.items():
    have = float(series[stat].sum()); target = (int(have // step) + 1) * step; y = hist[stat][-WINDOW:]
    if rates[stat] <= 1e-9 or y.sum() <= 0: out.append({"next milestone": f"{target} {stat}", "have": round(have, 1), "status": "no pace to go on"}); continue
    pool = y * (rates[stat] / max(y.mean(), 1e-9)); cum = rng.choice(pool, size=(300, 120)).cumsum(axis=1); ok = (cum >= target - have)
    hit = np.where(ok.any(axis=1), ok.argmax(axis=1) + 1, 121); lo, mid, hi = np.percentile(hit, [15, 50, 85])
    out.append({"next milestone": f"{target} {stat}", "have": round(have, 1), "per week": round(rates[stat] * 7, 2), "days (likely)": int(np.ceil(mid)), "range": f"{int(np.ceil(lo))}-{int(np.ceil(hi))}", "around": last_day + dt.timedelta(days=int(np.ceil(mid)))})
pd.DataFrame(out)'''),
        S("Conclusion"),
        C('''print(f"Pace forecast ({best_how}): {acc[best_how]:.3f} vs {acc['last7']:.3f} for 'same as the last 7 days' ({improvement:+.1%}, {verdict(improvement)}); {len(cuts[held])} held-out cut-offs.")'''),
        M("**Caveats.** All forecasts assume the coming weeks look like recent ones. With 120 days there are only a handful of independent backtests, so this result is noisy: the app is careful to call it only 'about the same' unless the gain is clear."),
    ]


@source("bandit")
def bandit():
    return [["reaction"],
        S("Preprocess: one reaction per item", "Each time a quote or story was shown, the reaction was recorded: **1** saved, **0** skipped (\"another one\"), **0.25** shown and ignored. If an item was reacted to twice, only the latest counts. Reactions are ordered in time."),
        C('''rx = raw[raw["record_type"] == "reaction"].copy(); rx["t"] = pd.to_datetime(rx["ts"]); rx["item_id"] = rx["item_id"].astype(float).astype(int); rx["r"] = rx["reward"].astype(float)
rx = rx.sort_values("t").drop_duplicates(["kind", "item_id"], keep="last").sort_values("t").reset_index(drop=True)
THEMES = ["focus", "calm", "rest", "health", "growth", "time", "nature", "resilience"]; rx = rx[rx["theme"].isin(THEMES)].reset_index(drop=True)
print(f"{len(rx)} reactions over {rx['t'].dt.date.nunique()} days"); display(rx[["t", "kind", "theme", "r"]].head(6))
rx.groupby("theme")["r"].agg(["count", "mean"]).sort_values("mean", ascending=False).round(2)'''),
        S("Train: a Beta distribution per theme", "Each theme has a belief about its save rate, a Beta(a, b) distribution. A reaction adds `r` to *a* and `1 − r` to *b*, with recent reactions weighing more (half-life 30 days). Every theme starts with a prior at the overall average, so a theme with little evidence stays near average. **How strong** that prior is (3, 10, 30 or 100 pseudo-reactions) is chosen by walk-forward error on the earlier half of the reactions; the later half is kept unseen."),
        C('''HALF_LIFE = 30.0
PRIORS = (3.0, 10.0, 30.0, 100.0)       # prior strength: how many pseudo-reactions pull every theme towards the overall average
def posterior(events, now, prior):
    w = np.array([0.5 ** (max((now - t).total_seconds(), 0) / 86400 / HALF_LIFE) for t in events["t"]]); r = events["r"].values
    g = float(np.clip((w * r).sum() / w.sum() if w.sum() else 0.4, 0.05, 0.95)); out = {}
    for th in THEMES:
        m = (events["theme"] == th).values; a = prior * g + (w[m] * r[m]).sum(); b = prior * (1 - g) + (w[m] * (1 - r[m])).sum(); out[th] = (a, b, int(m.sum()))
    return out
def walk(ev, prior, start):
    """Before each reaction from `start` on, predict its reward from the earlier ones only. Squared errors of the model and of the overall rate."""
    se_m, se_b = [], []
    for i in range(start, len(ev)):
        past = ev.iloc[:i]; a, b, _ = posterior(past, ev["t"].iloc[i], prior)[ev["theme"].iloc[i]]
        se_m.append((a / (a + b) - ev["r"].iloc[i]) ** 2); se_b.append((past["r"].mean() - ev["r"].iloc[i]) ** 2)
    return np.array(se_m), np.array(se_b)

# choose the prior strength on the EARLIER half of the walk-forward reactions; the later half stays unseen
n = len(rx); start = max(10, n // 3); mid = start + (n - start) // 2
choice = {pr: float(walk(rx.iloc[:mid], pr, start)[0].mean()) for pr in PRIORS}
PRIOR = min(choice, key=choice.get)
print("error of each prior strength on the earlier half:", {k: round(v, 4) for k, v in choice.items()}); print("chosen prior strength:", PRIOR)
post = posterior(rx, rx["t"].max(), PRIOR); pd.DataFrame(post, index=["a", "b", "reactions"]).T.round(2)'''),
        S("Predict", "Thompson sampling: draw one value from every theme's Beta and suggest the theme with the highest draw. Run it 2,000 times to see how often each theme would win."),
        C('''rng = np.random.default_rng(5); draws = {th: rng.beta(a, b, 2000) for th, (a, b, n_) in post.items()}
mat = np.array([draws[t] for t in THEMES]); wins = np.bincount(mat.argmax(axis=0), minlength=len(THEMES)) / mat.shape[1]
tab = pd.DataFrame([{"theme": th, "expected save rate": a / (a + b), "5%": np.percentile(draws[th], 5), "95%": np.percentile(draws[th], 95), "reactions": n_, "chance it is the best": wins[i]} for i, (th, (a, b, n_)) in enumerate(post.items())]).sort_values("expected save rate", ascending=False).round(2)
display(tab); plt.figure(figsize=(7, 3)); plt.barh(tab["theme"][::-1], tab["expected save rate"][::-1], xerr=[(tab["expected save rate"] - tab["5%"])[::-1], (tab["95%"] - tab["expected save rate"])[::-1]], color="#6c5ce7"); plt.title("Expected save rate per theme (5%-95% range)"); plt.show()'''),
        S("Model accuracy", "A walk-forward test: before each reaction, use only the earlier ones to predict its reward, then compare. The measure is squared error, lower is better. Judged on the later half of the reactions only."),
        C('''se_m, se_b = walk(rx, PRIOR, mid)          # only the LATER half of the reactions (the prior strength never saw them)
print(f"mean squared error {se_m.mean():.4f} over {len(se_m)} later reactions (prior strength {PRIOR:g})")'''),
        S("Benchmark against the baseline", "Baseline: **predict the overall save rate for every theme** (as if themes made no difference)."),
        C('''improvement = 1 - se_m.mean() / se_b.mean() if se_b.mean() > 1e-9 else 0.0
print(f"{se_m.mean():.4f} vs {se_b.mean():.4f} -> {improvement:+.1%} -> {verdict(improvement)}")
plt.figure(figsize=(5, 2.6)); plt.bar(["overall rate", "per-theme bandit"], [se_b.mean(), se_m.mean()], color=["#b9b4d9", "#6c5ce7"]); plt.ylabel("squared error"); plt.title("Reaction prediction error"); plt.show()'''),
        S("Stability"),
        C('''err_model, err_base = se_m, se_b
''' + BOOTSTRAP.replace("{unit}", "reactions")),
        S("Predict right now", "Today's suggestion: one Thompson draw from what was known so far."),
        C('''d = {th: float(np.random.default_rng(int(pd.Timestamp(rx["t"].max().date()).toordinal())).beta(a, b)) for th, (a, b, _) in post.items()}
print("suggested theme for the next day:", max(d, key=d.get)); print("favourite so far:", tab.iloc[0]["theme"], f"(expected save rate {tab.iloc[0]['expected save rate']:.2f})")'''),
        S("Conclusion"),
        C('''print(f"Thompson-sampling bandit: squared error {se_m.mean():.3f} vs {se_b.mean():.3f} for the overall rate ({improvement:+.1%}, {verdict(improvement)}) over {len(se_m)} walk-forward reactions.")'''),
        M("**Caveats.** A bandit's job is to *choose* well while learning, not just predict; the prediction test is a proxy. With ~90 reactions in 8 themes the evidence per theme is thin."),
    ]


@source("sentiment")
def sentiment():
    return [["note"],
        S("Preprocess: the public training data", "Three public collections of English text. **Posts** and **sentences** are labelled positive or negative; the **neutral** class is the 5,000 objective (plain-fact) sentences from the Pang & Lee subjectivity data. They are downloaded here (about 16 MB). The posts were labelled by their emoticons, so the cleaning step removes emoticons, links and @names, squashes stretched letters (*sooo* becomes *soo*) and joins a negation to the next word (*not good* becomes *not_good*)."),
        C('''!pip -q install vaderSentiment
import re, io, json, shutil, urllib.request
BASE = "https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/"
def get(name):                                   # download one public collection and unpack it into ./public_text/
    open(name + ".zip", "wb").write(urllib.request.urlopen(BASE + name + ".zip").read()); shutil.unpack_archive(name + ".zip", "public_text")
    return "public_text/" + name + "/"
tz, sz, nz = get("twitter_samples"), get("sentence_polarity"), get("subjectivity")
read = lambda path, enc="utf-8": open(path, encoding=enc).read().splitlines()
tweets = [(json.loads(l)["text"], lab) for fn, lab in (("positive_tweets.json", 2), ("negative_tweets.json", 0)) for l in read(tz + fn) if l.strip()]
sents = [(l.strip(), lab) for fn, lab in (("rt-polarity.pos", 2), ("rt-polarity.neg", 0)) for l in read(sz + fn, "latin-1") if l.strip()]
neutral = [l.strip() for l in read(nz + "plot.tok.gt9.5000", "latin-1") if l.strip()]

URL, AT, HASH, REP = re.compile(r"https?://\\S+|www\\.\\S+"), re.compile(r"@\\w+"), re.compile(r"#(\\w+)"), re.compile(r"(.)\\1{2,}")
EMO = re.compile(r"(?::|;|=)(?:-)?[()dDpP/\\\\|]|:'\\(|<3|\\^_\\^|xD|:\\)+|:\\(+")
NEG = re.compile(r"\\b(not|no|never|none|nothing|cannot|can't|cant|don't|dont|doesn't|didn't|won't|wasn't|isn't|aren't|couldn't|wouldn't|shouldn't|hardly)\\b\\s+(\\w+)")
def clean(text):
    t = URL.sub(" ", text.lower()); t = AT.sub(" ", t); t = EMO.sub(" ", t); t = HASH.sub(r"\\1", t); t = REP.sub(r"\\1\\1", t).replace("’", "'")
    return NEG.sub(lambda m: f"{m.group(1)} not_{m.group(2)}", t)

X = [t for t, _ in tweets + sents]; y = np.array([l for _, l in tweets + sents])      # 2 positive, 0 negative
src = np.array([0] * len(tweets) + [1] * len(sents))
print(f"{len(tweets):,} posts, {len(sents):,} sentences, {len(neutral):,} neutral sentences")
print("example:", tweets[0][0], "->", clean(tweets[0][0]))
pd.DataFrame({"text": X[:3] + X[-3:], "label (0 neg, 2 pos)": list(y[:3]) + list(y[-3:])})'''),
        S("Preprocess: hand-written diary lines (the real test)", "110 short first-person diary lines written for this project: 40 positive, 40 negative, 30 neutral. **They are never used for training**. A diary is a different kind of writing from posts and film reviews, so this shows how the model does on what Peersive actually reads."),
        C('''DIARY = """text,label
"Good deep-work morning and I actually finished the thing I was dreading.",positive
"I feel calm and rested after a slow Sunday with a long walk.",positive
"Shipped the feature today and the whole team was happy with it.",positive
"Grateful for a quiet evening, good food and a kind message from a friend.",positive
"Went for a run before work and the day felt so much easier.",positive
"I am proud of how focused I stayed this afternoon.",positive
"Slept well for once and woke up energised and cheerful.",positive
"Great conversation with my sister tonight, I feel lighter.",positive
"Finally cleared my inbox and it feels wonderful.",positive
"The sun was out, I took a break outside and my head feels clear.",positive
"Everything clicked today. The bug is fixed and I learned something new.",positive
"Cooked dinner for everyone and we laughed all evening.",positive
"I'm really happy with the progress on the project this week.",positive
"Meditated for ten minutes and felt peaceful for the rest of the day.",positive
"What a lovely day. I read, I wrote, and I did not touch my phone.",positive
"Excited about the trip next month, I can't stop smiling.",positive
"I managed to say no to the distractions and it felt amazing.",positive
"Today was productive and relaxing at the same time.",positive
"Hit my water goal and my focus goal. Feeling strong and positive.",positive
"My presentation went better than I hoped and people clapped.",positive
"Spent the morning with my dog in the park, pure joy.",positive
"I am thankful for my friends, they really lifted my mood.",positive
"Got a promotion at work today, I could not be happier.",positive
"Finished the book I loved. Feeling inspired and motivated.",positive
"It was a calm and satisfying day with plenty of good work done.",positive
"The new routine is working and I feel healthier every week.",positive
"I enjoyed every minute of the workshop, so much fun.",positive
"Woke up early, stretched, and had a perfect quiet breakfast.",positive
"I feel confident and ready for tomorrow.",positive
"Such a relief to finally get that off my plate. Feeling light and free.",positive
"Beautiful evening. Dinner with family and no screens at all.",positive
"I'm delighted with how the garden is growing.",positive
"Solved a hard problem today and celebrated with a nice walk.",positive
"My friend surprised me with a visit and it made my whole week.",positive
"I am content, grateful, and in a really good place right now.",positive
"The team really supported me today and I felt appreciated.",positive
"Best sleep in weeks and the day went smoothly.",positive
"Brilliant session at the gym, I feel fantastic.",positive
"Wrote three pages and loved every sentence of it.",positive
"Not a single wasted hour today, and I am very pleased.",positive
"Lost an hour to videos after lunch and I hate how that feels.",negative
"I slept badly and felt exhausted and irritable all day.",negative
"Scrolled through feeds far too long. I am annoyed at myself.",negative
"Terrible afternoon, nothing got finished and I feel awful.",negative
"I'm anxious about the deadline and cannot focus on anything.",negative
"Kept opening social tabs between tasks and wasted the whole day.",negative
"Feeling low and lonely tonight, nobody called.",negative
"The meeting went badly and I feel embarrassed and upset.",negative
"I am so tired of this. Everything feels heavy and pointless.",negative
"Argued with my brother and now I feel guilty and sad.",negative
"Another day of procrastinating and I am disappointed in myself.",negative
"My head hurts, I could not concentrate, and the day was a disaster.",negative
"I'm stressed, overwhelmed, and behind on everything.",negative
"Missed my workout again and feel lazy and frustrated.",negative
"The weather was gloomy and so was my mood.",negative
"I don't feel motivated at all and I hate that I can't get started.",negative
"Bad news from home. I feel worried and scared.",negative
"Wasted the evening on my phone and now I feel drained and regretful.",negative
"Nothing went right today. The code broke and the build failed again.",negative
"I feel like I am failing and it is miserable.",negative
"Did not drink enough water, got a headache, and felt terrible.",negative
"I'm furious about how the project was handled. Such a mess.",negative
"Can't sleep, can't think, can't relax. This week has been awful.",negative
"Felt invisible at work today and it really hurt.",negative
"I feel sick, tired and fed up.",negative
"Horrible commute, rude people, and a headache. Worst day this month.",negative
"I am disappointed. The plan fell apart and I do not know what to do.",negative
"So much noise and distraction, I got nothing done and I'm angry.",negative
"My motivation is gone and I feel empty.",negative
"I regret staying up so late, the whole day was ruined.",negative
"I was sad all morning and could not shake it off.",negative
"Lonely evening, bored and restless, scrolling aimlessly.",negative
"It was a dull, draining day with no progress at all.",negative
"I'm upset that I let everyone down.",negative
"Cried a little tonight. I am so worn out.",negative
"I hate these long meetings, they are pointless and exhausting.",negative
"Feeling guilty about all the time I wasted and I'm still behind.",negative
"I was not able to focus and that makes me really frustrated.",negative
"Everything annoyed me today and I never got into a rhythm.",negative
"This was a miserable, stressful day and I'm glad it is over.",negative
"Had a meeting at ten and then spent the afternoon on the spec.",neutral
"Took the train to the office and answered some emails.",neutral
"Updated the project board and moved three tickets to review.",neutral
"Went to the shop to buy milk and bread.",neutral
"Worked on the report until six and then made dinner.",neutral
"Replied to messages, paid the electricity bill and did the laundry.",neutral
"Had lunch at noon and a call with the team at two.",neutral
"Today I wrote about two pages and tested the new build.",neutral
"Drove to my parents' house and stayed for a couple of hours.",neutral
"Reviewed the pull request and merged it after the tests ran.",neutral
"Set up the new laptop and installed the usual tools.",neutral
"Walked to the station, took the bus, and arrived a little before nine.",neutral
"Read a chapter of the book and then went to bed around eleven.",neutral
"Planned the week and put the dentist appointment in the calendar.",neutral
"The meeting was moved to Thursday and the deadline stays the same.",neutral
"Cleaned the kitchen, watered the plants and checked the mail.",neutral
"Spent the morning on the budget spreadsheet and the afternoon in calls.",neutral
"Made a list of things to do for the trip and booked the tickets.",neutral
"Studied for about two hours and took notes on the second chapter.",neutral
"Dropped the parcel at the post office and picked up a prescription.",neutral
"Watched an episode of the show and did some stretching.",neutral
"Backed up the files and updated the software on the phone.",neutral
"Met a friend for coffee at four and came home by six.",neutral
"Wrote the release notes and sent them to the team.",neutral
"Changed the password, renewed the subscription and closed some tabs.",neutral
"Had cereal for breakfast and left for work at eight.",neutral
"Looked at the numbers for the quarter and saved a copy of the file.",neutral
"The train was at seven and I got to the airport at nine.",neutral
"Did the weekly review and set three priorities for tomorrow.",neutral
"Called the bank, then spent an hour on the garden.",neutral"""
dd = pd.read_csv(io.StringIO(DIARY)); LAB = ["negative", "neutral", "positive"]; dy = dd["label"].map(LAB.index).values
print(dd["label"].value_counts().to_dict()); dd.sample(5, random_state=1)'''),
        S("Train: TF-IDF + logistic regression, VADER word list, then the stacker", "The TF-IDF model learns positive vs negative from the 20,662 labelled texts. VADER scores every text from its word list. The stacker is a 3-class logistic regression on five numbers: the TF-IDF score, the VADER score, whether VADER found no feeling words, their interaction and the TF-IDF model's confidence. It learns from **cross-domain** out-of-fold scores (posts scored by a model that never saw posts, and the same for sentences)."),
        C('''from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
an = SentimentIntensityAnalyzer(); vader = lambda L: np.array([an.polarity_scores(t)["compound"] for t in L])
vec = lambda: TfidfVectorizer(preprocessor=clean, ngram_range=(1, 2), min_df=2, max_df=0.6, sublinear_tf=True, max_features=60000, token_pattern=r"(?u)\\b[\\w']+\\b")
def stack_feats(d, v):
    d, v = np.asarray(d, float), np.asarray(v, float); sil = (np.abs(v) < 0.05).astype(float)
    return np.c_[d, v, sil, d * sil, np.abs(d)]

V, Vn, Vd = vader(X), vader(neutral), vader(dd["text"])
idx = np.arange(len(X)); tr, te = train_test_split(idx, test_size=0.15, stratify=y, random_state=3)     # 15% never touched until the end
oof = np.zeros(len(X))                                   # cross-domain out-of-fold scores
for g in (0, 1):
    a, b = tr[src[tr] != g], tr[src[tr] == g]
    v_ = vec(); m_ = LogisticRegression(C=4, max_iter=3000).fit(v_.fit_transform([X[i] for i in a]), (y[a] == 2).astype(int))
    oof[b] = m_.decision_function(v_.transform([X[i] for i in b]))
tfidf = vec(); A = tfidf.fit_transform([X[i] for i in tr]); lr = LogisticRegression(C=4, max_iter=3000).fit(A, (y[tr] == 2).astype(int))
d_neu = lr.decision_function(tfidf.transform(neutral))
F = stack_feats(np.r_[oof[tr], d_neu], np.r_[V[tr], Vn]); Y = np.r_[y[tr], np.ones(len(neutral), int)]
w = np.r_[np.ones(len(tr)), np.full(len(neutral), len(tr) / len(neutral) * 0.5)]
stack = LogisticRegression(C=1, max_iter=3000).fit(F, Y, sample_weight=w)
proba = lambda texts, vv: stack.predict_proba(stack_feats(lr.decision_function(tfidf.transform(texts)), vv))
print("trained on", len(tr), "labelled texts +", len(neutral), "neutral;", A.shape[1], "word features")
top = np.argsort(lr.coef_[0]); names = np.array(tfidf.get_feature_names_out())
print("most negative words:", list(names[top[:10]])); print("most positive words:", list(names[top[::-1][:10]]))'''),
        S("Predict, and model accuracy", "Predict the held-out public texts (positive vs negative only) and the diary lines (all three classes)."),
        C('''from sklearn.metrics import accuracy_score, f1_score, roc_auc_score, confusion_matrix
P_te = proba([X[i] for i in te], V[te]); P_di = proba(dd["text"], Vd); pred = P_di.argmax(1)
acc_hold = accuracy_score(y[te] == 2, P_te[:, 2] > P_te[:, 0]); auc_hold = roc_auc_score(y[te] == 2, P_te[:, 2] - P_te[:, 0])
acc_diary = accuracy_score(dy, pred); f1_diary = f1_score(dy, pred, average="macro")
print(f"public held-out ({len(te):,} texts, positive vs negative): accuracy {acc_hold:.1%}, AUC {auc_hold:.3f}")
print(f"diary lines ({len(dd)}, three classes): accuracy {acc_diary:.1%}, macro-F1 {f1_diary:.3f}")
cm = confusion_matrix(dy, pred); plt.figure(figsize=(3.8, 3.4)); plt.imshow(cm, cmap="Purples")
for i in range(3):
    for j in range(3): plt.text(j, i, cm[i, j], ha="center", va="center")
plt.xticks(range(3), LAB, rotation=20); plt.yticks(range(3), LAB); plt.xlabel("predicted"); plt.ylabel("written as"); plt.title("Diary lines"); plt.show()'''),
        S("Benchmark against the baseline", "The baseline is **the VADER word list on its own** (a hand-built rule with no learning; positive above +0.25, negative below −0.25, otherwise neutral). We also show what each ingredient does alone."),
        C('''vpred = np.where(Vd > 0.25, 2, np.where(Vd < -0.25, 0, 1)); tpred = np.where(lr.decision_function(tfidf.transform(dd["text"])) > 0, 2, 0)
acc_base = accuracy_score(dy, vpred); acc_tf = accuracy_score(dy, tpred); acc_major = max(np.bincount(dy)) / len(dy)
improvement = 1 - (1 - acc_diary) / (1 - acc_base)
print(f"most common class   : {acc_major:.1%}\\nTF-IDF model alone  : {acc_tf:.1%}   (never says neutral)\\nVADER word list     : {acc_base:.1%}   <- the baseline\\nthe stack (shipped) : {acc_diary:.1%}")
print(f"mistakes removed vs the baseline: {improvement:+.1%} -> {verdict(improvement)}")
plt.figure(figsize=(6, 2.6)); plt.barh(["most common", "TF-IDF alone", "VADER alone", "stack"], [acc_major, acc_tf, acc_base, acc_diary], color=["#d9d9e3", "#b9b4d9", "#b9b4d9", "#6c5ce7"]); plt.xlim(0, 1); plt.title("Diary lines, accuracy"); plt.show()'''),
        S("Stability", "Only 110 diary lines, so resample them 1,000 times to see how steady the improvement is."),
        C('''err_model = (pred != dy).astype(float); err_base = (vpred != dy).astype(float)
''' + BOOTSTRAP.replace("{unit}", "diary lines") + ''''''),
        S("Use it on the notebook pages (and learn your own mood scale)", "The sample csv has made-up notebook pages, each with a mood rating. The pretrained model reads each page; then a small ridge regression maps its score onto the 1–5 mood scale, tested leave-one-out against always guessing the average. This is the personal step the app does after 10 rated pages."),
        C('''nt = raw[raw["record_type"] == "note"].copy(); nt["mood"] = pd.to_numeric(nt["mood"], errors="coerce"); nt = nt[nt["mood"].notna() & (nt["body"].str.split().str.len() >= 6)].reset_index(drop=True)
txt = (nt["title"] + ". " + nt["body"]).tolist(); Pn = proba(txt, vader(txt)); score = Pn[:, 2] - Pn[:, 0]; ym = nt["mood"].values.astype(float)
from sklearn.linear_model import Ridge
errs, base = [], []
for k in range(len(ym)):
    t_ = [j for j in range(len(ym)) if j != k]; r = Ridge(alpha=1.0).fit(score[t_, None], ym[t_]); errs.append(abs(float(np.clip(r.predict(score[k:k + 1, None])[0], 1, 5)) - ym[k])); base.append(abs(ym[t_].mean() - ym[k]))
print(f"{len(ym)} pages. correlation of the score with the mood you rated: {np.corrcoef(score, ym)[0, 1]:.2f}")
print(f"mood guess off by {np.mean(errs):.2f} points on average; guessing the average would be off by {np.mean(base):.2f}")
plt.figure(figsize=(5, 3.2)); plt.scatter(score, ym + np.random.default_rng(0).normal(0, .06, len(ym)), color="#6c5ce7", s=18); plt.xlabel("sentiment score (-1 negative, +1 positive)"); plt.ylabel("rated mood"); plt.show()'''),
        S("Predict right now", "Read a few new lines the way the app does. The label is the most likely class; the score runs from −1 to +1."),
        C('''for t in ["Lost an hour to videos after lunch and I feel awful about it.", "Went for a long walk in the park, the sun was out and I feel great.", "Had a meeting at ten and then spent the afternoon on the report.", "I am not happy with how today went at all."]:
    p = proba([t], vader([t]))[0]; print(f"{LAB[p.argmax()]:9s} score {p[2] - p[0]:+.2f}  confidence {p.max():.0%}  |  {t}")'''),
        S("Conclusion"),
        C('''print(f"Diary lines: {acc_diary:.0%} correct over three classes (the word list alone: {acc_base:.0%}; {improvement:+.1%}, {verdict(improvement)}). Public held-out texts: {acc_hold:.0%} positive vs negative.")'''),
        M("**Caveats.** The training texts are posts and film-review sentences, not diaries, so accuracy on a real diary will be lower than on the public held-out split (the cross-domain test in `scripts/train_sentiment.py` shows a model trained on one source scores only 58–64% on the other). The 110 diary lines were written by the project author, in the same style as the sample pages, so treat that number as a sanity check, not a guarantee. Sarcasm, mixed feelings and non-English text are not handled. The label *neutral* means the model found no strong feeling either way."),
    ]
