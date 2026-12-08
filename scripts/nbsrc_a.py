"""Notebook code, part A: gradient boosting regression, water (boosting + hazard), boosting classifier, logistic regression."""
from build_notebooks import BOOTSTRAP, USAGE_PREP, C, M, S, source

DAYEND = '''def prior(i, h, dl):
    """What the days before day i looked like at hour h (only earlier days: no peeking)."""
    prev = dl[max(0, i - PRIOR_DAYS):i]
    cum = np.array([tot[d][:h].sum() for d in prev]); rem = np.array([tot[d][h:].sum() for d in prev]); total = cum + rem
    same = [tot[d].sum() for d in dl[:i] if d.weekday() == dl[i].weekday()][-4:]
    return cum.mean(), rem.mean(), total.mean(), (np.mean(same) if same else total.mean())

def robust(i, h, dl):
    """Median-based "typical" values over the last 6 weeks of days of the same kind (weekday / weekend).
    Days are skewed (a few huge ones), so the median describes a normal day far better than the mean."""
    kind = dl[i].weekday() >= 5
    pool = [d for d in dl[max(0, i - 42):i] if (d.weekday() >= 5) == kind] or dl[max(0, i - 28):i]
    if not pool:
        return 0.0, 0.0
    return float(np.median([tot[d][h:].sum() for d in pool])), float(np.median([tot[d][:h].sum() for d in pool]))

def snapshot(i, h, dl, today=None):
    """Features at hour h of day i: what we know at that moment."""
    a = tot[dl[i]] if today is None else today
    pc, pr_mean, pt, pw = prior(i, h, dl)
    mr, mc = robust(i, h, dl)
    pr = mr if mr > 0 else pr_mean                                      # typical rest of the day = median of similar days
    cum, last3 = a[:h].sum(), a[max(0, h - 3):h].sum()
    ratio = cum / mc if mc > 0 else (cum / pc if pc > 0 else 1.0)       # am I ahead of or behind my usual pace?
    x = [h, dl[i].weekday() >= 5, cum, last3, pt, pw, pr_mean, min(3.0, ratio), mr] + [dl[i].weekday() == k for k in range(7)]
    return np.array(x, float), pr, ratio

def baselines(pr, ratio, pr_mean):
    """Four simple guesses for "the rest of the day" (the median ones are usually the better ones)."""
    r = float(np.clip(ratio, 0.4, 2.0) ** 0.5)
    return {"typical (median)": pr, "typical (mean)": pr_mean, "pace (median)": pr * r, "pace (mean)": pr_mean * r}

def build(idx, hours):
    """One row per (day, hour): features X, the truth y (what the REST of the day added), and a table B with the four simple baselines."""
    X, y, B = [], [], []
    for i in idx:
        for h in hours:
            x, pr, ratio = snapshot(i, h, days)
            X.append(x); y.append(tot[days[i]][h:].sum()); B.append(baselines(pr, ratio, x[6]))
    return np.array(X), np.array(y), pd.DataFrame(B)'''


@source("forecast")
def forecast():
    return [["usage"],
        S("Preprocess: hourly screen time per day"), C(USAGE_PREP),
        S("Preprocess: turn every day into snapshots", "A forecast is made *during* the day, so each past day is cut into snapshots (\"it is 15:00; so far I did X\") and the label is what the **rest of the day** really added. Only earlier days are used for the 'usual' features. The last day in the file is still in progress, so it is kept for the live prediction at the end."),
        C('''tot = {d: hourly[d].sum(axis=1) for d in days_all}        # seconds per hour of the day
days = days_all[:-1]                                      # complete days only
HOURS, TEST_HOURS, PRIOR_DAYS = list(range(7, 22)), (9, 12, 15, 18), 14
''' + DAYEND + '''

# time-ordered split: learn from the earlier 70% of days, test on the later 30% (days the model has never seen)
n_test = max(4, int(0.3 * len(days))); split = len(days) - n_test
Xtr, ytr, Btr = build(range(5, split), HOURS)
Xte, yte, Bte = build(range(split, len(days)), TEST_HOURS)
print(f"train: {split - 5} days -> {len(Xtr)} snapshots | test: {n_test} days -> {len(Xte)} snapshots at {TEST_HOURS}")'''),
        S("Train: a bake-off of six models and four simple rules", "Six candidate models (a shrunk tree ensemble, a tree ensemble, gradient boosting, histogram boosting, extra trees, ridge regression) and four simple rules compete. Everything is judged **only on the training days** (fit on the first 75% of them, score on the last 25%), so the test days stay untouched. The winning model must then beat the winning rule on the held-out days."),
        C('''from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

gbr = lambda: GradientBoostingRegressor(n_estimators=140, max_depth=3, learning_rate=0.05, subsample=0.8, min_samples_leaf=6, random_state=7)
hgb = lambda: HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=120, min_samples_leaf=40, l2_regularization=5.0, random_state=7)
extra = lambda: ExtraTreesRegressor(n_estimators=150, min_samples_leaf=25, max_features=0.6, random_state=7, n_jobs=1)
ridge = lambda: make_pipeline(StandardScaler(), Ridge(alpha=30.0))

class Ensemble:
    """The average of three different tree models. Each makes different mistakes, so the average is steadier than any single one."""
    def __init__(self): self.parts = [gbr(), hgb(), extra()]
    def fit(self, X, y):
        for m in self.parts: m.fit(X, y)
        return self
    def predict(self, X): return np.mean([m.predict(X) for m in self.parts], axis=0)

class Shrunk:
    """Half the tree ensemble, half the "typical rest of the day" rule (column 8 of the features). A strong rule plus a model that sees more usually beats either alone."""
    def __init__(self): self.m = Ensemble()
    def fit(self, X, y): self.m.fit(X, y); return self
    def predict(self, X): return 0.5 * self.m.predict(X) + 0.5 * X[:, 8]

candidates = {"tree ensemble shrunk to typical day": Shrunk, "tree ensemble": Ensemble, "gradient boosting": gbr, "histogram boosting": hgb, "extra trees": extra, "ridge regression": ridge}
# bake-off: fit each on the earlier training days, score on the later training days. Same for the four simple baselines. Test days stay untouched.
idx = list(range(5, split)); cut = int(0.75 * len(idx))
Xa, ya, _ = build(idx[:cut], HOURS); Xb, yb, Bb = build(idx[cut:], HOURS)
inner = {k: np.abs(np.maximum(0, mk().fit(Xa, ya).predict(Xb)) - yb).mean() / 60 for k, mk in candidates.items()}
inner_base = {k: np.abs(Bb[k].values - yb).mean() / 60 for k in Bb.columns}
print("bake-off on the later training days (mean abs error, minutes):")
display(pd.DataFrame({"error": {**inner, **inner_base}}).assign(kind=["model"] * len(inner) + ["simple rule"] * len(inner_base)).sort_values("error").round(1))
kind = min(inner, key=inner.get); best_k = min(inner_base, key=inner_base.get)
print("chosen model:", kind, "| baseline to beat:", best_k)
others = {k: mk().fit(Xtr, ytr) for k, mk in candidates.items()}; model = others[kind]       # all fitted on the full training set, for the benchmark below
b_best = Bte[best_k].values'''),
        S("Predict", "Predictions for the held-out days, next to what really happened (minutes still to come after the given hour)."),
        C('''pred = np.maximum(0, model.predict(Xte))
res = pd.DataFrame({"day": [days[i] for i in range(split, len(days)) for _ in TEST_HOURS], "hour": Xte[:, 0].astype(int), "so far (min)": Xte[:, 2] / 60,
                    "actual rest (min)": yte / 60, "model": pred / 60, "typical rest": Bte["typical (median)"].values / 60, "best simple rule": b_best / 60})
res["error"] = res["model"] - res["actual rest (min)"]
res.head(12).round(1)'''),
        S("Model accuracy"),
        C('''err = np.abs(pred - yte) / 60
resid = (yb - np.maximum(0, candidates[kind]().fit(Xa, ya).predict(Xb))) / 60       # honest spread of mistakes, from training days only
p10, p90 = np.percentile(resid, [10, 90])
inside = ((res["actual rest (min)"] - res["model"] >= p10) & (res["actual rest (min)"] - res["model"] <= p90)).mean()
ss_res = ((yte / 60 - pred / 60) ** 2).sum(); ss_tot = ((yte / 60 - (yte / 60).mean()) ** 2).sum()
print(f"mean absolute error : {err.mean():.1f} minutes   (the rest of a day is on average {yte.mean() / 60:.0f} min)")
print(f"R-squared           : {1 - ss_res / ss_tot:.2f}")
print(f"80% range check     : model +/- the training spread contained {inside:.0%} of test snapshots (target 80%)")
fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].scatter(yte / 60, pred / 60, s=14, alpha=.6, color="#6c5ce7"); m = max(yte.max(), pred.max()) / 60; ax[0].plot([0, m], [0, m], "k--", lw=1); ax[0].set_xlabel("actual rest of day, min"); ax[0].set_ylabel("predicted, min"); ax[0].set_title("Predicted vs actual")
pd.Series(err).groupby(Xte[:, 0].astype(int)).mean().plot.bar(ax=ax[1], color="#6c5ce7"); ax[1].set_xlabel("hour of the snapshot"); ax[1].set_ylabel("mean abs error, min"); ax[1].set_title("Error by time of day"); plt.tight_layout(); plt.show()'''),
        S("Benchmark against the baselines", "Same test snapshots for everyone. The baseline to beat is the *better* of the two simple rules."),
        C('''mae = {**{f"rule: {k}": np.abs(Bte[k].values - yte).mean() / 60 for k in Bte.columns},
       **{k: np.abs(np.maximum(0, m_.predict(Xte)) - yte).mean() / 60 for k, m_ in others.items()}}
best_base = mae[f"rule: {best_k}"]                    # the rule that won on the TRAINING days (not the one that happens to look best on test days)
improvement = 1 - mae[kind] / best_base
tab = pd.Series(mae, name="MAE, minutes").round(1).to_frame(); display(tab)
ax = tab["MAE, minutes"].plot.barh(figsize=(8, 3.4), color=["#b9b4d9" if i.startswith("rule") else "#6c5ce7" if i == kind else "#a29bfe" for i in tab.index]); ax.set_title("Average error (lower is better)"); plt.show()
print(f"chosen model ({kind}): {mae[kind]:.1f} min vs best baseline {best_base:.1f} min -> improvement {improvement:+.1%} -> {verdict(improvement)}")'''),
        S("Stability"),
        C("err_model = np.array([np.abs(pred - yte)[res['day'].values == d].mean() for d in res['day'].unique()])\nerr_base = np.array([np.abs(b_best - yte)[res['day'].values == d].mean() for d in res['day'].unique()])\n" + BOOTSTRAP.replace("{unit}", "test days")),
        S("Predict right now", "The file's last day is still in progress: forecast its total from what had happened by its last active hour."),
        C('''full = days_all; i = len(full) - 1; a = tot[full[i]]
h = int(np.nonzero(a > 0)[0].max()) + 1 if (a > 0).any() else 12
x, pr, ratio = snapshot(i, h, full, today=a)
rest = max(0.0, float(model.predict(x.reshape(1, -1))[0]))
print(f"{full[i]} at {h}:00 -> so far {a[:h].sum() / 60:.0f} min, expected rest {rest / 60:.0f} min, projected total {(a[:h].sum() + rest) / 60:.0f} min "
      f"(range {(a[:h].sum() + rest + p10 * 60) / 60:.0f} to {(a[:h].sum() + rest + p90 * 60) / 60:.0f}); your recent usual day: {np.mean([tot[d].sum() for d in full[-15:-1]]) / 60:.0f} min")'''),
        S("Conclusion"),
        C('''print(f"{kind}: error {mae[kind]:.1f} min against {best_base:.1f} min for the best simple rule -> {improvement:+.1%} ({verdict(improvement)}).")
print(f"Resampling the test days: beat the baseline in {(imps > 0).mean():.0%} of resamples.")
print("Reading:", "a real, reliable gain." if (imps > 0).mean() > 0.9 and improvement >= 0.08 else "some gain, but not certain with this much data." if improvement > 0 else "no gain over a simple rule on this data; the app would then use the simple rule.")'''),
        M("**Caveats.** Sample data is synthetic; with your own data results differ. The test uses only days after the training days (no peeking). Small histories give noisy verdicts, so the app re-tests continually and falls back to the simple rule when the model does not earn its place."),
    ]


@source("hydrofit")
def hydrofit():
    return [["water"],
        S("Preprocess: water per hour per day"),
        C('''w = raw[raw["record_type"] == "water"].copy()
w["ts"] = pd.to_datetime(w["ts"]); w["ml"] = w["ml"].astype(float); w["day"] = w["ts"].dt.date; w["hour"] = w["ts"].dt.hour
GOAL, W0, W1 = 2500.0, 7, 22                                    # daily goal in ml and the waking window the reminders live in
tot = {}
for (d, h), s in w.groupby(["day", "hour"])["ml"].sum().items():
    tot.setdefault(d, np.zeros(24))[h] += s
days_all = sorted(tot); days = days_all[:-1]                      # the last day is still in progress
print(f"{len(w)} drinks over {len(days_all)} days; average {np.mean([tot[d].sum() for d in days]):.0f} ml/day; goal reached on {np.mean([tot[d].sum() >= GOAL for d in days]):.0%} of days")
pd.Series({d: tot[d].sum() for d in days}).plot(figsize=(10, 2.6), color="#6c5ce7").axhline(GOAL, color="#e74c3c", ls="--"); plt.title("Millilitres per day (dashed: goal)"); plt.show()'''),
        S("Preprocess: snapshots for the forecast", "Exactly as in notebook 1, but the quantity is millilitres: at each hour, what is already drunk, and what is still to come."),
        C('''HOURS, TEST_HOURS, PRIOR_DAYS = list(range(7, 22)), (9, 12, 15, 18), 14
''' + DAYEND + '''
n_test = max(4, int(0.3 * len(days))); split = len(days) - n_test
Xtr, ytr, Btr = build(range(5, split), HOURS); Xte, yte, Bte = build(range(split, len(days)), TEST_HOURS)
print(f"train {split - 5} days / test {n_test} days -> {len(Xtr)} / {len(Xte)} snapshots")'''),
        S("Preprocess: half-hour rows for the hazard model", "The second model asks, for every half hour of the waking day, *will I drink in the next 30 minutes?* Inputs: minutes since the last drink, time of day (sine/cosine so 23:30 is next to 00:00), progress against the goal, weekend."),
        C('''from datetime import datetime, timedelta
logs = {d: sorted(zip(g["ts"], g["ml"])) for d, g in w.groupby("day")}
def bins(ds):
    X, y = [], []
    for d in ds:
        ev = logs[d]
        for h in range(W0, W1):
            for m in (0, 30):
                t = pd.Timestamp(d.year, d.month, d.day, h, m)
                before = [e for e in ev if e[0] < t]
                since = (t - before[-1][0]).total_seconds() / 60 if before else (t - pd.Timestamp(d.year, d.month, d.day, W0)).total_seconds() / 60
                cum = sum(e[1] for e in before); frac = (h + m / 60 - W0) / (W1 - W0); r = 2 * np.pi * (h + m / 60) / 24
                X.append([np.log1p(min(max(since, 0), 360)), np.sin(r), np.cos(r), cum / GOAL - frac, cum / GOAL, float(d.weekday() >= 5)])
                y.append(int(any(t <= e[0] < t + pd.Timedelta(minutes=30) for e in ev)))
    return np.array(X), np.array(y)
hd = [d for d in days if len(logs[d]) >= 2]; hcut = int(0.7 * len(hd))
Xh_tr, yh_tr = bins(hd[:hcut]); Xh_te, yh_te = bins(hd[hcut:])
print(f"hazard rows: train {len(yh_tr)} (drink in {yh_tr.mean():.0%} of half hours), test {len(yh_te)}")'''),
        S("Train both models"),
        C('''from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

gbr = lambda: GradientBoostingRegressor(n_estimators=140, max_depth=3, learning_rate=0.05, subsample=0.8, min_samples_leaf=6, random_state=7)
hgb = lambda: HistGradientBoostingRegressor(max_depth=3, learning_rate=0.05, max_iter=120, min_samples_leaf=40, l2_regularization=5.0, random_state=7)
extra = lambda: ExtraTreesRegressor(n_estimators=150, min_samples_leaf=25, max_features=0.6, random_state=7, n_jobs=1)
ridge = lambda: make_pipeline(StandardScaler(), Ridge(alpha=30.0))

class Ensemble:
    """The average of three different tree models. Each makes different mistakes, so the average is steadier than any single one."""
    def __init__(self): self.parts = [gbr(), hgb(), extra()]
    def fit(self, X, y):
        for m in self.parts: m.fit(X, y)
        return self
    def predict(self, X): return np.mean([m.predict(X) for m in self.parts], axis=0)

class Shrunk:
    """Half the tree ensemble, half the "typical rest of the day" rule (column 8 of the features). A strong rule plus a model that sees more usually beats either alone."""
    def __init__(self): self.m = Ensemble()
    def fit(self, X, y): self.m.fit(X, y); return self
    def predict(self, X): return 0.5 * self.m.predict(X) + 0.5 * X[:, 8]

candidates = {"tree ensemble shrunk to typical day": Shrunk, "tree ensemble": Ensemble, "gradient boosting": gbr, "histogram boosting": hgb, "extra trees": extra, "ridge regression": ridge}
# bake-off: fit each on the earlier training days, score on the later training days. Same for the four simple baselines. Test days stay untouched.
idx = list(range(5, split)); cut = int(0.75 * len(idx))
Xa, ya, _ = build(idx[:cut], HOURS); Xb, yb, Bb = build(idx[cut:], HOURS)
inner = {k: np.abs(np.maximum(0, mk().fit(Xa, ya).predict(Xb)) - yb).mean() / 1 for k, mk in candidates.items()}
inner_base = {k: np.abs(Bb[k].values - yb).mean() / 1 for k in Bb.columns}
print("bake-off on the later training days (mean abs error, ml):")
display(pd.DataFrame({"error": {**inner, **inner_base}}).assign(kind=["model"] * len(inner) + ["simple rule"] * len(inner_base)).sort_values("error").round(1))
kind = min(inner, key=inner.get); best_k = min(inner_base, key=inner_base.get)
print("chosen model:", kind, "| baseline to beat:", best_k)
others = {k: mk().fit(Xtr, ytr) for k, mk in candidates.items()}; model = others[kind]       # all fitted on the full training set, for the benchmark below
b_best = Bte[best_k].values
hazard = make_pipeline(StandardScaler(), LogisticRegression(C=0.7, max_iter=400)).fit(Xh_tr, yh_tr)'''),
        S("Predict"),
        C('''pred = np.maximum(0, model.predict(Xte))
res = pd.DataFrame({"day": [days[i] for i in range(split, len(days)) for _ in TEST_HOURS], "hour": Xte[:, 0].astype(int), "drunk so far (ml)": Xte[:, 2], "actual still to drink (ml)": yte,
                    "model": pred, "best simple rule": b_best}).round(0)
display(res.head(10))
ph = hazard.predict_proba(Xh_te)[:, 1]
hh = pd.DataFrame({"hour": np.tile(np.repeat(np.arange(W0, W1), 2) + np.tile([0, .5], W1 - W0), len(hd) - hcut), "predicted": ph, "actual": yh_te}).groupby("hour").mean()
ax = hh.plot(figsize=(9, 3), color=["#6c5ce7", "#e17055"]); ax.set_title("Hazard model: chance of drinking in the next half hour, by time of day"); plt.show()'''),
        S("Model accuracy"),
        C('''from sklearn.metrics import brier_score_loss, roc_auc_score
print(f"FORECAST   mean absolute error: {np.abs(pred - yte).mean():.0f} ml   (the rest of a day is on average {yte.mean():.0f} ml)")
print(f"HAZARD     AUC {roc_auc_score(yh_te, ph):.3f}   Brier {brier_score_loss(yh_te, ph):.3f}   (0.5 AUC = coin flip)")'''),
        S("Benchmark against the baselines"),
        C('''mae = {**{f"rule: {k}": np.abs(Bte[k].values - yte).mean() for k in Bte.columns}, **{k: np.abs(np.maximum(0, m_.predict(Xte)) - yte).mean() for k, m_ in others.items()}}
best_base = mae[f"rule: {best_k}"]; imp_fc = 1 - mae[kind] / best_base
br_m, br_b = brier_score_loss(yh_te, ph), brier_score_loss(yh_te, np.full(len(yh_te), yh_tr.mean())); imp_hz = 1 - br_m / br_b
print(f"FORECAST  {kind}: {mae[kind]:.0f} ml vs best baseline {best_base:.0f} ml -> {imp_fc:+.1%} -> {verdict(imp_fc)}")
print(f"HAZARD    Brier {br_m:.3f} vs flat rate {br_b:.3f} -> {imp_hz:+.1%} -> {verdict(imp_hz)}")
fig, ax = plt.subplots(1, 2, figsize=(11, 3)); pd.Series(mae).round(0).plot.barh(ax=ax[0], color=["#b9b4d9" if i.startswith("rule") else "#6c5ce7" if i == kind else "#a29bfe" for i in mae]); ax[0].set_title("Forecast error, ml (lower is better)")
ax[1].bar(["flat chance of drinking", "hazard model"], [br_b, br_m], color=["#b9b4d9", "#6c5ce7"]); ax[1].set_title("Hazard Brier score (lower is better)"); plt.tight_layout(); plt.show()'''),
        S("Stability"),
        C("best_rule = b_best\nerr_model = np.array([np.abs(pred - yte)[res['day'].values == d].mean() for d in res['day'].unique()])\nerr_base = np.array([np.abs(best_rule - yte)[res['day'].values == d].mean() for d in res['day'].unique()])\n" + BOOTSTRAP.replace("{unit}", "test days")),
        S("Predict right now"),
        C('''full = days_all; i = len(full) - 1; a = tot[full[i]]; h = int(np.nonzero(a > 0)[0].max()) + 1 if (a > 0).any() else 12
x, pr, ratio = snapshot(i, h, full, today=a); rest = max(0.0, float(model.predict(x.reshape(1, -1))[0]))
print(f"{full[i]} at {h}:00 -> drunk {a[:h].sum():.0f} ml, expected still to come {rest:.0f} ml, projected {a[:h].sum() + rest:.0f} ml (goal {GOAL:.0f})")
now = pd.Timestamp(full[i].year, full[i].month, full[i].day, min(h, W1 - 1)); ev = logs.get(full[i], [])
since = (now - ev[-1][0]).total_seconds() / 60 if ev else 120; cum = a[:h].sum(); r = 2 * np.pi * h / 24
p_next = hazard.predict_proba([[np.log1p(min(since, 360)), np.sin(r), np.cos(r), cum / GOAL - (h - W0) / (W1 - W0), cum / GOAL, float(full[i].weekday() >= 5)]])[0, 1]
print(f"chance you drink in the next half hour on your own: {p_next:.0%} -> " + ("a reminder would help" if p_next < 0.3 else "no reminder needed"))'''),
        S("Conclusion"),
        C('''print(f"Forecast: {imp_fc:+.1%} ({verdict(imp_fc)}).  Hazard model: {imp_hz:+.1%} ({verdict(imp_hz)}).")
print("The forecast resampled over days beat its baseline in", f"{(imps > 0).mean():.0%} of resamples.")'''),
        M("**Caveats.** Sample data is synthetic. Water histories are short (60 days here), so the forecast verdict is noisy; the app only trusts it when it beats a simple rule."),
    ]


@source("risk")
def risk():
    return [["usage"],
        S("Preprocess: hourly screen time by class"), C(USAGE_PREP),
        S("Preprocess: one row per hour", "Every past hour with at least 5 minutes of use is an example. Label: **was 35% or more of that hour spent on distracting things?** Inputs: hour, weekday, how that hour usually goes for you (last 14 days, and the same weekday), the previous two hours, and the day so far. Only earlier days feed the 'usual' numbers."),
        C('''arr = hourly; days = days_all[:-1]; HOURS = range(7, 23); THRESH, MIN_SEC = 0.35, 300
def share(a, h):
    t = a[h].sum(); return (a[h, 2] / t) if t >= MIN_SEC else None
def prior(i, h):
    v = [s for d in days[max(0, i - 14):i] if (s := share(arr[d], h)) is not None]
    wd = [s for d in days[:i] if d.weekday() == days[i].weekday() and (s := share(arr[d], h)) is not None][-4:]
    base = float(np.mean(v)) if v else 0.2
    return base, (float(np.mean(wd)) if wd else base)
def freq(i, h, n, same_kind=False):
    """How often hour h turned distracting on the n days before day i (smoothed toward 25%, so a few days cannot give 0% or 100%)."""
    pool = days[max(0, i - n):i]
    if same_kind: pool = [d for d in pool if (d.weekday() >= 5) == (days[i].weekday() >= 5)]
    v = [s for d in pool if (s := share(arr[d], h)) is not None]
    return (sum(1 for x in v if x >= THRESH) + 0.25 * 2) / (len(v) + 2)
def features(i, h, a):
    p, pw = prior(i, h); s1 = share(a, h - 1) if h > 0 else None; s2 = share(a, h - 2) if h > 1 else None
    so_far = a[:h, 2].sum() / (a[:h].sum() or 1.0)
    f28, fk, f14 = freq(i, h, 28), freq(i, h, 56, True), freq(i, h, 14)           # recent event frequency: all days / same kind of day / last two weeks
    seen = [v for k in range(7, h) if (v := share(a, k)) is not None]; hi = sum(v >= THRESH for v in seen)     # hours already distracting today
    return np.array([h, days[i].weekday() >= 5, days[i].weekday(), p, pw, p if s1 is None else s1, p if s2 is None else s2, a[max(0, h - 1)].sum() / 60, so_far, a[:h].sum() / 3600,
                     f28, fk, f14, hi, hi / max(len(seen), 1)], float), f28
def build(idx):
    X, y, base, meta = [], [], [], []
    for i in idx:
        a = arr[days[i]]
        for h in HOURS:
            s = share(a, h)
            if s is None: continue
            x, p = features(i, h, a); X.append(x); y.append(int(s >= THRESH)); base.append(p); meta.append((days[i], h))
    return np.array(X), np.array(y), np.array(base), meta
n_test = max(4, int(0.3 * len(days))); split = len(days) - n_test
Xtr, ytr, _, _ = build(range(4, split)); Xte, yte, bte, meta = build(range(split, len(days)))
print(f"train {len(ytr)} hours (distracting in {ytr.mean():.0%}), test {len(yte)} hours from {n_test} later days")'''),
        S("Train: a bake-off of three models and the baseline", "A tree ensemble, a random forest and logistic regression compete against the simple rule \"how often that hour turned distracting recently\". The model is chosen on the training days only (Brier score on the last 25% of them), then must beat the rule on the held-out days."),
        C('''from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
logit = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.2, max_iter=800))
hgb = lambda: HistGradientBoostingClassifier(max_depth=2, learning_rate=0.05, max_iter=90, min_samples_leaf=40, l2_regularization=5.0, random_state=4)
extra = lambda: ExtraTreesClassifier(n_estimators=200, min_samples_leaf=25, max_features=0.6, random_state=4, n_jobs=1)
forest = lambda: RandomForestClassifier(n_estimators=200, min_samples_leaf=25, max_features=0.5, random_state=4, n_jobs=1)
class Ensemble:
    """Averages the probabilities of three different models: logistic regression, histogram boosting and extra trees."""
    def __init__(self): self.parts = [logit(), hgb(), extra()]
    def fit(self, X, y):
        for m in self.parts: m.fit(X, y)
        return self
    def predict_proba(self, X): return np.mean([m.predict_proba(X) for m in self.parts], axis=0)
candidates = {"tree ensemble": Ensemble, "random forest": forest, "logistic regression": logit}
idx = list(range(4, split)); cut = int(0.75 * len(idx)); Xa, ya, _, _ = build(idx[:cut]); Xb, yb, bb, _ = build(idx[cut:])
inner = {k: brier_score_loss(yb, mk().fit(Xa, ya).predict_proba(Xb)[:, 1]) for k, mk in candidates.items()}
inner["baseline: recent event frequency"] = brier_score_loss(yb, np.clip(bb, 0.01, 0.99))
print("bake-off on the later training days (Brier score, lower is better):"); display(pd.Series(inner, name="Brier").sort_values().round(4).to_frame())
kind = min((k for k in inner if k in candidates), key=inner.get); print("chosen:", kind)
models = {k: mk().fit(Xtr, ytr) for k, mk in candidates.items()}; model = models[kind]'''),
        S("Predict", "The chance, per hour, that it turns distracting, next to what happened."),
        C('''p = model.predict_proba(Xte)[:, 1]
res = pd.DataFrame({"day": [m[0] for m in meta], "hour": [m[1] for m in meta], "predicted chance": p, "baseline (recent frequency)": bte, "really distracting": yte}).round(2); display(res.head(12))
hr = res.groupby("hour")[["predicted chance", "really distracting"]].mean(); ax = hr.plot(figsize=(9, 3), marker="o", color=["#6c5ce7", "#e17055"]); ax.set_title("By hour of day: predicted chance vs how often it really happened"); plt.show()'''),
        S("Model accuracy", "AUC asks: does it rank risky hours above calm ones? Brier asks: are the probabilities honest (0 = perfect)? The reliability chart: of the hours given 30%, about 30% should really be distracting."),
        C('''print(f"AUC {roc_auc_score(yte, p):.3f} (0.5 = coin flip, 1 = perfect)   Brier {brier_score_loss(yte, p):.3f}")
q = np.quantile(p, np.linspace(0, 1, 7)); bins_ = np.clip(np.digitize(p, q[1:-1]), 0, 5)
pts = [(p[bins_ == k].mean(), yte[bins_ == k].mean()) for k in range(6) if (bins_ == k).sum() > 5]
plt.figure(figsize=(4.5, 4)); plt.plot(*zip(*pts), "o-", color="#6c5ce7"); plt.plot([0, 1], [0, 1], "k--", lw=1); plt.xlabel("predicted chance"); plt.ylabel("how often it really happened"); plt.title("Reliability"); plt.show()'''),
        S("Benchmark against the baseline", "Baseline: **how often that hour turned distracting over the last 28 days** (a strong rule)."),
        C('''bte_c = np.clip(bte, 0.01, 0.99)
auc_m, auc_b = roc_auc_score(yte, p), roc_auc_score(yte, bte); br_m, br_b = brier_score_loss(yte, p), brier_score_loss(yte, bte_c)
improvement = 1 - br_m / br_b
print(f"AUC   model {auc_m:.3f} vs baseline {auc_b:.3f}\\nBrier model {br_m:.3f} vs baseline {br_b:.3f} -> improvement {improvement:+.1%} -> {verdict(improvement)}")
other = [k for k in models if k != kind][0]; br_o = brier_score_loss(yte, models[other].predict_proba(Xte)[:, 1])
fig, ax = plt.subplots(1, 2, figsize=(9, 3)); ax[0].bar(["baseline", kind], [auc_b, auc_m], color=["#b9b4d9", "#6c5ce7"]); ax[0].set_title("AUC (higher is better)"); ax[0].set_ylim(0.4, 1)
ax[1].bar(["baseline", kind, other], [br_b, br_m, br_o], color=["#b9b4d9", "#6c5ce7", "#a29bfe"]); ax[1].set_title("Brier score (lower is better)"); plt.tight_layout(); plt.show()'''),
        S("Stability"),
        C("dd = np.array([str(m[0]) for m in meta]); udays = np.unique(dd)\nerr_model = np.array([((p - yte) ** 2)[dd == d].mean() for d in udays]); err_base = np.array([((bte_c - yte) ** 2)[dd == d].mean() for d in udays])\n" + BOOTSTRAP.replace("{unit}", "test days")),
        S("Predict right now", "Risk for the remaining hours of the file's last (in-progress) day."),
        C('''full = days_all; days_bak = days; days = full; i = len(full) - 1; a = arr[full[i]]; hnow = int(np.nonzero(a.sum(axis=1) > 0)[0].max()) + 1
rows = []
for h in range(hnow, 23):
    x, _ = features(i, h, a); rows.append({"hour": h, "chance of drifting": round(float(model.predict_proba(x.reshape(1, -1))[0, 1]), 2)})
days = days_bak; display(pd.DataFrame(rows).set_index("hour").T)'''),
        S("Conclusion"),
        C('''print(f"{kind}: Brier {br_m:.3f} vs {br_b:.3f} for 'your usual rate' -> {improvement:+.1%} ({verdict(improvement)}); AUC {auc_m:.2f} vs {auc_b:.2f}.")
print(f"Resampling test days: beat the baseline in {(imps > 0).mean():.0%} of resamples.")'''),
        M("**Caveats.** The usual-rate baseline is already strong, so a small gain is the realistic outcome; sample data is synthetic."),
    ]


@source("focusfit")
def focusfit():
    return [["focus_session"],
        S("Preprocess: one row per focus session", "Features: the start hour as sine and cosine (so 23:00 sits next to 01:00), the planned length on a log scale, and whether it is a weekend. Label: **did I finish it?**"),
        C('''f = raw[raw["record_type"] == "focus_session"].copy()
f["start"] = pd.to_datetime(f["ts"]); f = f.sort_values("start").reset_index(drop=True)
f["hour"] = f["start"].dt.hour + f["start"].dt.minute / 60; f["planned"] = f["planned_min"].astype(int); f["done"] = f["completed"].astype(int); f["weekend"] = f["start"].dt.dayofweek >= 5
def features(hour, planned, weekend):
    r = 2 * np.pi * hour / 24
    return [np.sin(r), np.cos(r), np.log(planned), float(weekend)]
X = np.array([features(h, p, w) for h, p, w in zip(f["hour"], f["planned"], f["weekend"])]); y = f["done"].values
print(f"{len(f)} sessions, {y.sum()} finished, {(y == 0).sum()} unfinished  <- the model can only learn from the unfinished ones")
f.groupby("planned")["done"].agg(["mean", "count"]).rename(columns={"mean": "finish rate", "count": "sessions"}).round(2).T'''),
        S("Train and predict with a rolling-origin backtest", "Learn from the sessions so far, predict the next batch, move forward, repeat (4 steps). Every prediction is made **before** its session is seen; pooling the batches gives far more test sessions than one split."),
        C('''from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
make_logit = lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=500))
make_gb = lambda: GradientBoostingClassifier(n_estimators=60, max_depth=2, learning_rate=0.05, random_state=0)
n = len(y); edges = np.linspace(max(12, int(0.4 * n)), n, 5).astype(int)
rows = []
for step, (lo, hi) in enumerate(zip(edges[:-1], edges[1:])):
    if len(set(y[:lo])) < 2: continue
    pl = make_logit().fit(X[:lo], y[:lo]).predict_proba(X[lo:hi])[:, 1]; pg = make_gb().fit(X[:lo], y[:lo]).predict_proba(X[lo:hi])[:, 1]
    for j, k in enumerate(range(lo, hi)):
        rows.append({"step": step, "start": f["start"][k], "hour": f["hour"][k], "planned": f["planned"][k], "finished": y[k], "logistic": pl[j], "boosting": pg[j], "baseline": y[:lo].mean()})
res = pd.DataFrame(rows)
print(f"{len(res)} sessions predicted before they were seen, in {res['step'].nunique()} forward steps"); res.head(12).round(2)'''),
        S("Model accuracy"),
        C('''Y = res["finished"].values
for nm in ("logistic", "boosting"):
    print(f"{nm:9s} AUC {roc_auc_score(Y, res[nm]):.3f}   Brier {brier_score_loss(Y, res[nm]):.3f}")
g = res.groupby("planned").agg(actual=("finished", "mean"), predicted=("logistic", "mean"), sessions=("finished", "size")).round(2); display(g)
res["hr"] = res["hour"].astype(int); g2 = res.groupby("hr").agg(actual=("finished", "mean"), predicted=("logistic", "mean"))
ax = g2.plot(figsize=(8, 3), marker="o", color=["#e17055", "#6c5ce7"]); ax.set_ylim(0, 1); ax.set_title("Finish rate by start hour: actual vs logistic model"); plt.show()'''),
        S("Benchmark against the baseline", "Baseline: your **overall finish rate** for every session. Boosting is shown as a second algorithm."),
        C('''br = {nm: brier_score_loss(Y, res[nm]) for nm in ("baseline", "logistic", "boosting")}
improvement = 1 - br["logistic"] / br["baseline"]
print({k: round(v, 4) for k, v in br.items()}); print(f"logistic regression vs baseline: {improvement:+.1%} -> {verdict(improvement)}")
pd.Series(br).plot.barh(figsize=(7, 2.4), color=["#6c5ce7", "#a29bfe", "#b9b4d9"]); plt.title("Brier score (lower is better)"); plt.show()'''),
        S("Stability"),
        C("err_model = ((res['logistic'] - Y) ** 2).values; err_base = ((res['baseline'] - Y) ** 2).values\n" + BOOTSTRAP.replace("{unit}", "sessions")),
        S("Predict right now", "Best start times, from a model fitted on all sessions (only near hours you have really started sessions)."),
        C('''final = make_logit().fit(X, y); used = sorted(f["planned"].unique()); starts = sorted({int(h) for h in f["hour"]})
rows = [{"hour": h, "minutes": m, "chance of finishing": round(float(final.predict_proba([features(h + 0.5, m, False)])[0, 1]), 2)} for h in starts for m in used]
pd.DataFrame(rows).sort_values("chance of finishing", ascending=False).head(8).reset_index(drop=True)'''),
        S("Conclusion"),
        C('''print(f"logistic regression: Brier {br['logistic']:.3f} vs {br['baseline']:.3f} -> {improvement:+.1%} ({verdict(improvement)}). Beat the baseline in {(imps > 0).mean():.0%} of resamples.")
print("Evidence:", f"{(y == 0).sum()} unfinished sessions in total. With so few failures the verdict is naturally noisy.")'''),
        M("**Caveats.** Few unfinished sessions means little to learn from. On sample data this model often only matches the baseline; on a long real history it can find your best hours."),
    ]
