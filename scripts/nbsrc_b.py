"""Notebook code, part B: quantile regression, Isolation Forest, k-means, TF-IDF + linear SVM."""
from build_notebooks import BOOTSTRAP, USAGE_PREP, C, M, S, source

VEC = '''FLOOR = np.array([10, 0.03, 0.03, 5, 5, 5, 5, 0.5, 0.5, 0.5])
def vec(a):
    """Ten numbers that describe one day from its (24 hours x 3 classes) array."""
    tot = a.sum(axis=1); T = float(tot.sum()) or 1.0
    act = np.nonzero(tot > 60)[0]; first, last = (act.min(), act.max()) if len(act) else (12, 12)
    return np.array([T / 60, a[:, 2].sum() / T, a[:, 0].sum() / T, tot[0:6].sum() / 60, tot[6:12].sum() / 60, tot[12:18].sum() / 60, tot[18:24].sum() / 60, first, last, len(act)], float)
FEATS = ["total screen time", "distracting share", "productive share", "late-night use", "morning use", "afternoon use", "evening use", "start of the day", "end of the day", "hours in use"]'''


@source("limitfit")
def limitfit():
    return [["usage", "limit", "goal", "focus_session"],
        S("Preprocess: one daily-minutes series per limit and goal", "The file has 2 limits and 3 goals. For each one we need *minutes per day*: a website limit counts that site's time, an app limit that app's time, and a goal counts screen time, productive time, distracting time or focus time."),
        C(USAGE_PREP),
        C('''limits = raw[raw["record_type"] == "limit"][["kind", "name", "limit_minutes"]]; goals = raw[raw["record_type"] == "goal"][["title", "metric", "direction", "target_minutes"]]
display(limits); display(goals)
fs = raw[raw["record_type"] == "focus_session"].copy(); fs["day"] = pd.to_datetime(fs["ts"]).dt.date; fs["sec"] = fs["actual_sec"].astype(float)
focus_by_day = fs.groupby("day")["sec"].sum() / 60
days = days_all[:-1]                                               # complete days only
def series_for_limit(kind, name):
    n = name.lower()
    if kind == "website": m = u["website"].str.lower().eq(n) | u["website"].str.lower().str.endswith("." + n)
    elif kind == "category": m = u["category"].str.lower().eq(n)
    else: m = u["app_display"].str.lower().eq(n) | u["app_exe"].str.lower().str.replace(".exe", "", regex=False).eq(n)
    return u[m].groupby("day")["sec"].sum() / 60
targets = {}
for _, r in limits.iterrows(): targets[f"limit: {r['name']} ({r['kind']}) <= {r['limit_minutes']} min"] = series_for_limit(r["kind"], r["name"])
for _, r in goals.iterrows():
    s = {"screen_time": pd.Series({d: a.sum() / 60 for d, a in hourly.items()}), "productive": pd.Series({d: a[:, 0].sum() / 60 for d, a in hourly.items()}),
         "distracting": pd.Series({d: a[:, 2].sum() / 60 for d, a in hourly.items()}), "focus": focus_by_day}[r["metric"]]
    targets[f"goal: {r['title']} ({r['direction']} {r['target_minutes']} min)"] = s
daily = {k: v.reindex(days).fillna(0.0) for k, v in targets.items()}
pd.DataFrame({k: v.describe()[["mean", "50%", "max"]] for k, v in daily.items()}).T.round(1)'''),
        S("Train: quantile regression for each target", "For each target: the last 60 days, features = weekend flag and a slow trend, 70/30 time split. Quantile regression with q = 0.8 is fitted on the first 70% and compared with the **flat 80th percentile** of those days."),
        C('''import warnings; from sklearn.linear_model import QuantileRegressor
Q = 0.8
pin = lambda p, t: float(np.mean(np.maximum(Q * (t - p), (Q - 1) * (t - p))))          # pinball (quantile) loss
rows, fits = [], {}
for k, s in daily.items():
    dd = [d for d in s.index if s[d] > 0][-60:]
    if len(dd) < 12: continue
    y = s[dd].values; X = np.array([[d.weekday() >= 5, i / len(dd)] for i, d in enumerate(dd)], float); cut = int(0.7 * len(dd))
    qr = QuantileRegressor(quantile=Q, alpha=0.0, solver="highs").fit(X[:cut], y[:cut]); flat = float(np.quantile(y[:cut], Q))
    p_q, p_f = qr.predict(X[cut:]), np.full(len(y) - cut, flat)
    fits[k] = dict(days=dd, y=y, X=X, cut=cut, qr=qr, flat=flat, p_q=p_q, p_f=p_f, final=QuantileRegressor(quantile=Q, alpha=0.0, solver="highs").fit(X, y))
    rows.append({"target": k, "days": len(dd), "pinball model": pin(p_q, y[cut:]), "pinball flat": pin(p_f, y[cut:]), "kept (model)": np.mean(y[cut:] <= p_q), "kept (flat)": np.mean(y[cut:] <= flat)})
res = pd.DataFrame(rows).set_index("target"); res.round(3)'''),
        S("Predict", "The limit it would suggest for each later day, next to what you really spent."),
        C('''k0 = next(iter(fits)); f = fits[k0]
pred_tab = pd.DataFrame({"day": f["days"][f["cut"]:], "weekend": f["X"][f["cut"]:, 0].astype(bool), "actual minutes": f["y"][f["cut"]:], "suggested limit (model)": f["p_q"], "flat 80th percentile": f["p_f"]})
pred_tab["kept"] = pred_tab["actual minutes"] <= pred_tab["suggested limit (model)"]; display(pred_tab.head(12).round(0))
plt.figure(figsize=(10, 3)); plt.plot(f["days"], f["y"], color="#b9b4d9", label="actual minutes"); plt.plot(f["days"][f["cut"]:], f["p_q"], color="#6c5ce7", label="model: limit you could keep"); plt.axhline(f["flat"], color="#e17055", ls="--", label="flat 80th percentile")
plt.axvline(f["days"][f["cut"]], color="k", lw=1); plt.title(k0); plt.legend(fontsize=8); plt.show()'''),
        S("Model accuracy", "Two questions: is the quantile line *good* (pinball loss: lower is better) and is it *honest* (a q = 0.8 limit should be kept on about 80% of unseen days)."),
        C('''print(res[["kept (model)", "kept (flat)"]].mean().round(2).to_dict(), "<- target 0.80")
ax = res[["kept (model)", "kept (flat)"]].plot.bar(figsize=(9, 3), color=["#6c5ce7", "#b9b4d9"]); ax.axhline(0.8, color="#e74c3c", ls="--"); ax.set_ylabel("share of later days under the limit"); ax.set_title("Coverage of the suggested limit (target 80%)"); plt.xticks(rotation=20, ha="right"); plt.show()'''),
        S("Benchmark against the baseline", "Baseline: a **flat 80th-percentile limit** (the same number every day)."),
        C('''res["improvement"] = 1 - res["pinball model"] / res["pinball flat"]
display(res[["pinball model", "pinball flat", "improvement"]].round(3))
improvement = float(res["improvement"].mean()); print(f"average improvement over the flat percentile: {improvement:+.1%} -> {verdict(improvement)}")
ax = res[["pinball model", "pinball flat"]].plot.bar(figsize=(9, 3), color=["#6c5ce7", "#b9b4d9"]); ax.set_title("Pinball loss (lower is better)"); plt.xticks(rotation=20, ha="right"); plt.show()'''),
        S("Stability"),
        C('''parts_m, parts_b = [], []
for k, f in fits.items():
    t = f["y"][f["cut"]:]; parts_m += list(np.maximum(Q * (t - f["p_q"]), (Q - 1) * (t - f["p_q"]))); parts_b += list(np.maximum(Q * (t - f["p_f"]), (Q - 1) * (t - f["p_f"])))
err_model, err_base = np.array(parts_m), np.array(parts_b)
''' + BOOTSTRAP.replace("{unit}", "later days")),
        S("Predict right now", "The limit you could realistically keep tomorrow (weekday vs weekend), from a model fitted on all days."),
        C('''import datetime as dt
tomorrow = days_all[-1] + dt.timedelta(days=1)
out = pd.DataFrame({k: {"suggested limit tomorrow (min)": float(f["final"].predict(np.array([[tomorrow.weekday() >= 5, 1.0]], float))[0]), "flat 80th percentile (min)": float(np.quantile(f["y"], Q))} for k, f in fits.items()}).T
print("tomorrow is", tomorrow.strftime("%A")); out.round(0)'''),
        S("Conclusion"),
        C('''print(f"Quantile regression: {improvement:+.1%} on pinball loss against a flat 80th percentile ({verdict(improvement)}); beat it in {(imps > 0).mean():.0%} of resamples.")
print("Coverage of the suggested limit:", f"{res['kept (model)'].mean():.0%} of later days (target 80%).")'''),
        M("**Caveats.** Sample data is synthetic. The same notebook-1 forecaster also gives the chance of going over a limit *today*; this notebook covers the limit-suggestion algorithm."),
    ]


@source("anomaly")
def anomaly():
    return [["usage"],
        S("Preprocess: hourly screen time by class"), C(USAGE_PREP),
        S("Preprocess: ten numbers per day", "Each complete day becomes a row of ten features (total time, distracting and productive share, late-night, morning, afternoon, evening, first and last active hour, hours in use). Then a **robust z-score** (median and MAD, so a few wild days do not shift the scale) puts them on one footing."),
        C(VEC + '''
days = days_all[:-1]
X = np.array([vec(hourly[d]) for d in days])
med = np.median(X, axis=0); mad = np.maximum(np.median(np.abs(X - med), axis=0) * 1.4826, np.maximum(0.35 * X.std(axis=0), FLOOR)) + 1e-6
Z = lambda M: (M - med) / mad
pd.DataFrame(X, index=days, columns=FEATS).describe().loc[["mean", "min", "max"]].round(1)'''),
        S("Train: Local Outlier Factor", "A day is odd when it sits much further from its nearest neighbours than they sit from each other. Real life has no labelled odd days, so the **self-test** plants 400 deliberately odd days (four kinds) and counts how many get caught. A day extremely far from usual on any one measure (robust z of 8 or more) is flagged too."),
        C('''from sklearn.neighbors import LocalOutlierFactor
K = int(min(10, max(5, len(days) // 5)))                                          # neighbours: a fifth of the history, between 5 and 10
model = LocalOutlierFactor(n_neighbors=K, novelty=True, contamination=0.06).fit(Z(X))
flags = lambda M: (model.predict(M) == -1) | (np.abs(M).max(axis=1) >= 8.0)       # odd for its neighbours, or extreme on a single measure
def inject(rng, kind):
    x = X[rng.integers(len(X))].copy()
    if kind == 0: x[0] *= 2.6; x[4:7] *= 2.6                                  # a marathon day
    elif kind == 1: x[3] += 200; x[0] += 200                                  # up all night
    elif kind == 2: x[1] = min(0.95, x[1] + 0.45); x[2] = max(0.02, x[2] - 0.35)   # all distraction
    else: x[0] *= 0.12; x[4:7] *= 0.12                                        # a near-empty day
    return x
KINDS = ["marathon day", "up all night", "all distraction", "near-empty day"]
rng = np.random.default_rng(5); kind_of = np.arange(400) % 4; inj = np.array([inject(rng, k) for k in kind_of])
real_flags = flags(Z(X)); print(f"neighbours K = {K}; flags {real_flags.sum()} of {len(days)} real days ({real_flags.mean():.0%} false-alarm rate)")'''),
        S("Predict", "Which real days were flagged, and what was unusual about each (the biggest z-scores)."),
        C('''score = -model.score_samples(Z(X)); rows = []
for d, s, x, z, f in zip(days, score, X, Z(X), real_flags):
    if f:
        top = [f"{'high' if z[i] > 0 else 'low'} {FEATS[i]}" for i in np.argsort(-np.abs(z))[:2] if abs(z[i]) >= 1.8]
        rows.append({"day": d, "weekday": d.strftime("%a"), "total min": round(x[0]), "score": round(float(s), 3), "why": ", ".join(top)})
pd.DataFrame(rows).sort_values("score", ascending=False).head(10).reset_index(drop=True)'''),
        S("Model accuracy", "How many of the planted odd days were caught, by kind?"),
        C('''caught = flags(Z(inj)); acc = pd.Series({KINDS[k]: caught[kind_of == k].mean() for k in range(4)})
print(f"caught {caught.mean():.0%} of {len(inj)} planted odd days while flagging {real_flags.mean():.0%} of real days"); display((acc * 100).round(0).to_frame("caught %"))'''),
        S("Benchmark against the baseline", "Baseline: **flag a day only when its total screen time is far from usual**, with the threshold set to give the *same* false-alarm rate. The interesting kind is *all distraction*: the day is not longer, only wrong. Two other detectors are shown for comparison."),
        C('''from sklearn.covariance import EllipticEnvelope
from sklearn.ensemble import IsolationForest
iso = IsolationForest(n_estimators=250, contamination=0.08, random_state=3).fit(Z(X)); ee = EllipticEnvelope(contamination=0.08, random_state=0).fit(Z(X))
thr = float(np.quantile(np.abs(Z(X)[:, 0]), 1 - real_flags.mean())) if 0 < real_flags.mean() < 1 else np.inf
base_flag = lambda M: np.abs(M[:, 0]) > thr
dets = {"total-time check (baseline)": base_flag, "Local Outlier Factor (the app)": flags,
        "Isolation Forest + z rule (the previous version)": lambda M: (iso.predict(M) == -1) | (np.abs(M).max(axis=1) >= 4.5), "Elliptic envelope": lambda M: ee.predict(M) == -1}
cmp_ = pd.DataFrame({k: {"odd days caught %": 100 * f(Z(inj)).mean(), "false alarms %": 100 * f(Z(X)).mean(), **{KINDS[j]: 100 * f(Z(inj))[kind_of == j].mean() for j in range(4)}} for k, f in dets.items()}).T.round(1)
display(cmp_.sort_values("odd days caught %", ascending=False))
caught_m, caught_b = flags(Z(inj)).mean(), base_flag(Z(inj)).mean(); improvement = 1 - (1 - caught_m) / max(1 - caught_b, 0.05)
print(f"Local Outlier Factor catches {caught_m:.0%} vs {caught_b:.0%} for the total-time check -> misses cut by {improvement:+.1%} -> {verdict(improvement)}")
cmp_[["odd days caught %", "false alarms %"]].plot.barh(figsize=(9, 3.4), color=["#6c5ce7", "#e17055"]); plt.title("Detection and false alarms on the same data"); plt.show()'''),
        S("Stability"),
        C("err_model = 1 - flags(Z(inj)).astype(float); err_base = 1 - base_flag(Z(inj)).astype(float)    # a miss is an error\n" + BOOTSTRAP.replace("{unit}", "planted odd days")),
        S("Predict right now", "Is the file's last (in-progress) day unusual so far, compared with the same hours on the 28 days before?"),
        C('''a = hourly[days_all[-1]]; hr = int(np.nonzero(a.sum(axis=1) > 0)[0].max()) + 1
mine = a[:hr].sum() / 60; prev = np.array([hourly[d][:hr].sum() / 60 for d in days[-28:]]); mu = prev.mean(); sd = max(prev.std(), 0.25 * mu, 8.0); z = (mine - mu) / sd
print(f"{days_all[-1]} up to {hr}:00: {mine:.0f} min vs usual {mu:.0f} min -> z = {z:+.1f} -> " + ("high" if z > 1.8 else "low" if z < -1.8 else "normal"))'''),
        S("Conclusion"),
        C('''print(f"Local Outlier Factor: caught {caught_m:.0%} of planted odd days ({caught_b:.0%} for a total-time check) with {real_flags.mean():.0%} false alarms -> {improvement:+.1%} ({verdict(improvement)}).")
print("Best detector on this test = most odd days caught at a low false-alarm rate: see the table above.")'''),
        M("**Caveats.** The odd days are planted by us, so this measures sensitivity to those four patterns, not to every kind of strange day. Real days will be messier."),
    ]


@source("daytypes")
def daytypes():
    return [["usage", "focus_session"],
        S("Preprocess: hourly screen time and focus minutes per day"), C(USAGE_PREP),
        S("Preprocess: six numbers per day", "Total minutes, distracting share, productive share, hours in use, start hour (from the same ten-number summary as notebook 6) and focus minutes; standardised so no feature dominates."),
        C(VEC + '''
fs = raw[raw["record_type"] == "focus_session"].copy(); fs["day"] = pd.to_datetime(fs["ts"]).dt.date; fs["min"] = fs["actual_sec"].astype(float) / 60
focus_by_day = fs.groupby("day")["min"].sum()
days = days_all[:-1]
F = np.array([np.append(vec(hourly[d])[[0, 1, 2, 9, 7]], focus_by_day.get(d, 0.0)) for d in days])
from sklearn.preprocessing import StandardScaler
Z = StandardScaler().fit_transform(F)
pd.DataFrame(F, index=days, columns=["total min", "distracting share", "productive share", "hours in use", "start hour", "focus min"]).describe().loc[["mean", "min", "max"]].round(2)'''),
        S("Train: k-means for k = 2, 3, 4", "Each k is scored by the **silhouette** (how much closer a day is to its own group than to the next: 1 = perfectly separated); the best k wins."),
        C('''from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
sil, fits = {}, {}
for k in (2, 3, 4):
    km = KMeans(n_clusters=k, n_init=10, random_state=2).fit(Z); sil[k] = silhouette_score(Z, km.labels_); fits[k] = km
best_k = max(sil, key=sil.get); labels = fits[best_k].labels_
print("silhouette by k:", {k: round(v, 3) for k, v in sil.items()}, "-> k =", best_k)
# name the groups from their averages: most productive share - distracting share = "Focused", the lowest = "Scattered", a low-total middle one = "Light"
score = {c: F[labels == c][:, 2].mean() - F[labels == c][:, 1].mean() for c in range(best_k)}; order = sorted(score, key=score.get, reverse=True)
NAMES = {2: ["Focused day", "Scattered day"], 3: ["Focused day", "Steady day", "Scattered day"], 4: ["Focused day", "Steady day", "Light day", "Scattered day"]}[best_k]
if best_k == 4:
    mid = order[1:3]; light = min(mid, key=lambda c: F[labels == c][:, 0].mean()); name_of = {order[0]: NAMES[0], light: "Light day", [c for c in mid if c != light][0]: "Steady day", order[3]: NAMES[3]}
else:
    name_of = {c: NAMES[i] for i, c in enumerate(order)}
    if best_k == 3 and F[labels == order[1]][:, 0].mean() < 0.6 * F[:, 0].mean(): name_of[order[1]] = "Light day"
kinds = [name_of[l] for l in labels]
summary = pd.DataFrame(F, columns=["total min", "distracting", "productive", "hours in use", "start hour", "focus min"]).assign(type=kinds).groupby("type").agg(["mean"]).round(2); summary.columns = [c[0] for c in summary.columns]
summary["days"] = pd.Series(kinds).value_counts(); summary'''),
        S("Predict", "Each day's type, and which type a day is likely to be from its weekday."),
        C('''out = pd.DataFrame({"day": days, "weekday": [d.strftime("%a") for d in days], "type": kinds, "total min": F[:, 0].round(0)}); display(out.tail(10).reset_index(drop=True))
display(pd.crosstab([d.strftime("%a") for d in days], kinds).reindex(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]))
colors = dict(zip(sorted(set(kinds)), ["#2ecc71", "#6c5ce7", "#f1c40f", "#e74c3c"]))
for t in sorted(set(kinds)):
    i = [j for j, k in enumerate(kinds) if k == t]; plt.scatter(F[i, 0], F[i, 1], label=t, color=colors[t], s=22)
plt.xlabel("screen time, minutes"); plt.ylabel("distracting share"); plt.legend(fontsize=8); plt.title("Days by type"); plt.show()'''),
        S("Model accuracy", "Clustering has no right answer, so there are two checks: how well separated the groups are (silhouette) and whether the *weekday* predicts the type of a later day. The type of each later day is predicted from the first 70% of days only."),
        C('''from collections import Counter
cut = int(0.7 * len(days)); tr, te = kinds[:cut], kinds[cut:]; common = Counter(tr).most_common(1)[0][0]
wd = {w: Counter(k for d, k in zip(days[:cut], tr) if d.weekday() == w) for w in range(7)}
pred = [(wd[d.weekday()].most_common(1)[0][0] if wd[d.weekday()] else common) for d in days[cut:]]
acc = float(np.mean([p == t for p, t in zip(pred, te)])); base = float(np.mean([common == t for t in te]))
print(f"silhouette {sil[best_k]:.2f}   |   weekday predictor accuracy on {len(te)} later days: {acc:.0%}")
pd.DataFrame({"day": days[cut:], "actual type": te, "predicted from weekday": pred}).head(10)'''),
        S("Benchmark against the baseline", "Baseline: **always guess your commonest type**."),
        C('''improvement = 1 - (1 - acc) / (1 - base) if base < 1 else 0.0
print(f"weekday predictor {acc:.0%} vs commonest-type guess {base:.0%} -> share of mistakes removed {improvement:+.1%} -> {verdict(improvement)}")
plt.figure(figsize=(5, 2.6)); plt.bar(["always the commonest", "weekday predictor"], [base, acc], color=["#b9b4d9", "#6c5ce7"]); plt.ylim(0, 1); plt.title("Accuracy on later days"); plt.show()'''),
        S("Stability"),
        C("err_model = np.array([p != t for p, t in zip(pred, te)], float); err_base = np.array([common != t for t in te], float)\n" + BOOTSTRAP.replace("{unit}", "later days")),
        S("Predict right now", "What kind of day is tomorrow likely to be? (weekday counts, smoothed towards your overall mix)"),
        C('''import datetime as dt
tomorrow = days_all[-1] + dt.timedelta(days=1); same = Counter(k for d, k in zip(days, kinds) if d.weekday() == tomorrow.weekday()); allc = Counter(kinds)
probs = {n: (same.get(n, 0) + allc.get(n, 0) / len(days)) / (sum(same.values()) + 1.0) for n in allc}; tot = sum(probs.values())
print(tomorrow.strftime("%A"), "->", {n: f"{p / tot:.0%}" for n, p in sorted(probs.items(), key=lambda kv: -kv[1])})'''),
        S("Conclusion"),
        C('''print(f"K-means found {best_k} day types (silhouette {sil[best_k]:.2f}). The weekday predicts a day's type {acc:.0%} of the time vs {base:.0%} for guessing -> {improvement:+.1%} ({verdict(improvement)}).")'''),
        M("**Caveats.** Clusters are descriptions, not truths; names come from simple rules on the averages. Sample data has planted weekday habits, so the weekday predictor looks good."),
    ]


@source("categorizer")
def categorizer():
    return [["name_label"],
        S("Preprocess: the labelled names", "The csv carries ~9,700 app and website names with their category (`name_label` rows). Names are cleaned: lower-case, a trailing `.com`/`.exe` etc. removed, punctuation turned into spaces. Duplicate names are dropped, and categories with fewer than 5 names are left out."),
        C('''import re
from collections import Counter
def clean(name):
    s = (name or "").lower().strip(); s = re.sub(r"\\.(exe|app|com|net|org|io|co|in|tv|me|us|uk)$", "", s); return re.sub(r"[\\W_]+", " ", s).strip()
lab = raw[raw["record_type"] == "name_label"][["name", "category"]].copy(); lab["clean"] = lab["name"].map(clean)
lab = lab[lab["clean"] != ""].drop_duplicates("clean"); cnt = lab["category"].value_counts(); lab = lab[lab["category"].map(cnt) >= 5].reset_index(drop=True)
X, y = lab["clean"].tolist(), lab["category"].values
print(f"{len(lab):,} labelled names in {lab['category'].nunique()} categories"); display(lab.head(6)); lab["category"].value_counts().head(10).plot.barh(figsize=(7, 3), color="#6c5ce7"); plt.title("Largest categories"); plt.show()'''),
        S("Preprocess and train", "TF-IDF over **character n-grams** (2 to 5 letters) turns each name into a vector; a **linear SVM** learns one boundary per category. 80% of the names train the model; 20% are held back and never seen."),
        C('''from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.svm import LinearSVC
Xa, Xb, ya, yb = train_test_split(X, y, test_size=0.2, random_state=1)
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2)
Va, Vb = vec.fit_transform(Xa), vec.transform(Xb)
clf = LinearSVC(C=0.6).fit(Va, ya)
print(f"train {len(Xa):,} names, test {len(Xb):,} names, {Va.shape[1]:,} character n-grams")'''),
        S("Predict", "Top-3 guesses for held-out names the model never saw, with its confidence margin."),
        C('''D = clf.decision_function(Vb); cls = clf.classes_; top = np.argsort(-D, axis=1)[:, :3]
tab = pd.DataFrame({"name": Xb, "really": yb, "guess 1": cls[top[:, 0]], "guess 2": cls[top[:, 1]], "guess 3": cls[top[:, 2]], "margin": D[np.arange(len(D)), top[:, 0]]})
tab["right"] = tab["really"] == tab["guess 1"]; display(tab.head(12).round(2))
new = ["figma", "tiktok.com", "zoom", "binance.com", "udemy.com", "notion", "coursera.org", "discord", "postman", "bbc.co.uk/news", "kayak.com", "leetcode.com"]
Dn = clf.decision_function(vec.transform([clean(n) for n in new])); display(pd.DataFrame({"name": new, "guess 1": cls[Dn.argmax(1)], "guess 2": [cls[np.argsort(-r)[1]] for r in Dn]}))'''),
        S("Model accuracy"),
        C('''from sklearn.metrics import classification_report
acc = float(np.mean(cls[D.argmax(1)] == np.array(yb))); top3 = float(np.mean([yb[i] in cls[np.argsort(-D[i])[:3]] for i in range(len(yb))]))
print(f"accuracy {acc:.1%}   top-3 accuracy {top3:.1%}   ({len(cls)} categories)")
rep = pd.DataFrame(classification_report(yb, cls[D.argmax(1)], output_dict=True, zero_division=0)).T.iloc[:-3]
rep.sort_values("recall")["recall"].head(10).plot.barh(figsize=(7, 3), color="#e17055"); plt.title("Ten hardest categories (recall)"); plt.show()
sizes = [0.05, 0.1, 0.25, 0.5, 1.0]; curve = []
for f in sizes:
    n = int(f * len(Xa)); v = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2); c = LinearSVC(C=0.6).fit(v.fit_transform(Xa[:n]), ya[:n]); curve.append((c.predict(v.transform(Xb)) == np.array(yb)).mean())
plt.figure(figsize=(6, 3)); plt.plot([int(f * len(Xa)) for f in sizes], curve, "o-", color="#6c5ce7"); plt.xlabel("training names"); plt.ylabel("accuracy"); plt.title("Learning curve"); plt.show()'''),
        S("Benchmark against the baseline and other algorithms", "Baseline: **always guess the most common category**. Same features, three real classifiers."),
        C('''from sklearn.linear_model import RidgeClassifier
from sklearn.naive_bayes import MultinomialNB
base = Counter(ya).most_common(1)[0][0]
rows = [{"algorithm": "most common category (baseline)", "accuracy": float((np.array(yb) == base).mean())},
        {"algorithm": "linear SVM (the app)", "accuracy": acc},
        {"algorithm": "ridge classifier", "accuracy": float((RidgeClassifier(alpha=1.0).fit(Va, ya).predict(Vb) == np.array(yb)).mean())},
        {"algorithm": "multinomial naive Bayes", "accuracy": float((MultinomialNB(alpha=0.05).fit(Va, ya).predict(Vb) == np.array(yb)).mean())}]
cmp_ = pd.DataFrame(rows).set_index("algorithm").round(3); display(cmp_); cmp_["accuracy"].plot.barh(figsize=(8, 2.6), color="#6c5ce7"); plt.title("Accuracy on held-out names (higher is better)"); plt.show()
base_acc = rows[0]["accuracy"]; improvement = 1 - (1 - acc) / (1 - base_acc); print(f"mistakes removed vs the baseline: {improvement:+.1%} -> {verdict(improvement)}")'''),
        S("Stability", "Two views: a 3-fold cross-validation (a different part held out each time) and a bootstrap over the test names."),
        C('''from sklearn.model_selection import StratifiedKFold
Xn, yn = np.array(X), np.array(y); folds = []
for tr, te in StratifiedKFold(3, shuffle=True, random_state=1).split(Xn, yn):
    v = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=2); c = LinearSVC(C=0.6).fit(v.fit_transform(Xn[tr]), yn[tr]); folds.append(float((c.predict(v.transform(Xn[te])) == yn[te]).mean()))
print("3-fold accuracy:", [round(f, 3) for f in folds], "mean", round(float(np.mean(folds)), 3))
err_model = (cls[D.argmax(1)] != np.array(yb)).astype(float); err_base = (np.array(yb) != base).astype(float)
''' + BOOTSTRAP.replace("{unit}", "test names")),
        S("Predict right now", "The names in your usage that the app would have to categorise: compare the model's guess with the category recorded in the file."),
        C('''uu = raw[raw["record_type"] == "usage"].copy(); uu["website"] = uu["website"].fillna(""); uu["app_display"] = uu["app_display"].fillna("")
names = uu.assign(item=np.where(uu["website"] != "", uu["website"], uu["app_display"]))[["item", "category"]].drop_duplicates("item")
P = clf.decision_function(vec.transform([clean(n) for n in names["item"]])); names["model guess"] = cls[P.argmax(1)]; names["match"] = names["model guess"] == names["category"]
print(f"{len(names)} distinct apps and sites in your usage; the model agrees with the recorded category on {names['match'].mean():.0%}"); names.head(10)'''),
        S("Conclusion"),
        C('''print(f"TF-IDF + linear SVM: {acc:.1%} accuracy (top-3 {top3:.1%}) over {len(cls)} categories; the most-common-category baseline gets {base_acc:.1%} -> {improvement:+.1%} ({verdict(improvement)}).")
print("It learns from names only, so it cannot tell two different things with similar names apart; your own corrections are added to the training list in the app.")'''),
        M("**Caveats.** The labelled names are the app's bundled list, so this notebook shows how well *names alone* predict a category. It does not depend on your usage."),
    ]
