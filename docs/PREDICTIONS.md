# Predictions and the Model Lab

Each tab has its own small model that learns from *your* history, on this computer (scikit-learn; nothing is uploaded).

**The rules every model follows**

1. It is tested on days or sessions it has **not** seen and compared with a plain baseline.
2. It says how it did on its own card ("Beats your usual rate by 12%", "About as good as your pace so far", "Not better than … yet").
3. It only takes over from the baseline when it earns it.
4. Until there is enough history the card says how far along it is.

| Tab | Question | Algorithm | Must beat |
|---|---|---|---|
| Overview | How much screen time will today add up to, and will I pass my goal? | Six models (shrunk tree ensemble, tree ensemble, boosting, extra trees, ridge) vs four median/mean rules on the day so far | "your pace so far" / "a typical rest of day" |
| Activity | Which days were unusual, and what is this uncategorised app? | Local Outlier Factor (self-tested with planted odd days); TF-IDF character n-grams + linear SVM | n/a (self-test); the most common category |
| Insights | When do I drift, and what kind of day is tomorrow? | Tree ensemble / random forest / logistic regression; k-means day types + weekday frequencies | your usual rate for that hour; your commonest day type |
| Focus | Which start time and length lets me finish a session? | Logistic regression (only trusted near hours you have really used) | the overall finish rate |
| Blocklist | Which app leads me to distractions, and what is worth blocking? | First-order Markov chain over your app switches | always guessing your most-used app |
| Limits & goals | Will I keep each limit, and what limit could I keep? | Per-limit boosting + quantile regression, normal approximation for weekly goals | a flat 80th-percentile limit |
| Water | Will I reach my water goal, and when do I need a nudge? | The same forecast bake-off + logistic "hazard" model of when you drink on your own | a typical rest of day |
| Notebook (mood) | Does this page sound negative, neutral or positive, and which quote and story fit it? | **Pretrained** TF-IDF logistic regression + VADER word list, stacked (3 classes); ridge onto your own mood scale after 10 rated pages | the VADER word list alone (on 110 held-out diary lines) |
| Notebook | What does this page relate to, how should I tag it, how was I feeling? | TF-IDF nearest neighbours; ridge regression (mood only shown if it beats your average) | your most-used tag; your average mood |
| Forest | When does the next animal arrive, and the next level? | Six pace estimators (blend, Huber trend, last 7 days, mean, recency-weighted, typical week) + Monte-Carlo, backtested week by week | "same as the last 7 days" |
| Daily | Which themes of quote and story do I keep? | Thompson-sampling bandit (Beta-Bernoulli) from saves, skips and ignores | the overall save rate |

Code: one file per model in `server/ml/`; the framework (caching, retraining, the `Learning` "not enough data" signal) is in `server/ml/__init__.py`.
Endpoints: `/api/ml/status`, `/api/ml/<model>`, `POST /api/ml/retrain`, `POST /api/ml/notes`.

## Which models are pretrained and which learn from you

| Model | Learns from | Why |
|---|---|---|
| Mood reader (sentiment) | **Public labelled text first** (25,662 texts), then your mood ratings | What a happy or unhappy sentence sounds like does not depend on you, so it works from the first page |
| App categorizer | **Bundled dataset** of 11,734 labelled app and site names, plus your corrections | The category of "Spotify" is the same for everyone |
| Forecast, unusual days, distraction risk, day types, focus fit, gateways, limits, water, forest growth, Daily taste, note tags | **Only your data** | Your rhythm, limits and taste are personal and no public dataset describes them. They stay on "still learning" until there is enough history, and only replace a plain rule when they beat it on days they have not seen |

No public dataset of personal screen-time habits could be used, so the personal models are not pretrained on invented data. Pre-training them on synthetic histories would make the scores look better without making them more accurate for you.

## Model Lab

The **Model Lab** page lists all thirteen models with status, sample size, score against the baseline and a *Retrain all* button.
**Settings → Predictions** (or the switch in the Lab) turns every model off. Models retrain by themselves when your data changes (at most every 30 minutes);
the first visit to the Lab after the app starts can take a few seconds while they train.

## Validation: do they really predict?

`python scripts/validate_models.py --seeds 1 2 3 4 5 6 7 8 --days 60` trains every model on several different sample histories and compares it with its baseline.
Improvement is relative: for errors, `1 − model/baseline`; for accuracy, the share of the baseline's mistakes that was removed. **Better** is ≥ +8%, **worse** ≤ −5%.

| Model | 60 days (8 histories) | 120 days (4 histories) | Reading |
|---|---|---|---|
| Today's forecast | +8.8% ± 12.0 (3 better, 5 similar) | +26.5% ± 7.6 (4 better) | gets clearly better with history |
| Unusual days | +45.9% ± 12.4 (8 better) | +45.0% ± 5.7 | beats a total-time check, mostly on days that are odd without being long |
| Smart categories | +77.2% (8 better) | +77.2% | independent of your usage; 78% accuracy over 24 categories |
| Distraction risk | +5.8% ± 6.9 (3 better, 4 similar, 1 worse) | +8.1% ± 2.3 | marginal over "your usual rate for that hour" |
| Day types | +49.8% ± 19.4 (8 better) | +51.6% ± 7.6 | |
| Best time to focus | +8.1% ± 16.4 (4 better, 3 similar, 1 worse) | +8.1% ± 8.6 | few unfinished sessions to learn from; noisy |
| Gateways | +37.5% ± 1.8 (8 better) | +38.0% ± 1.0 | stable |
| Limit forecasts | +8.8% ± 7.2 (4 better, 4 similar) | +7.9% ± 2.8 | |
| Water | +5.2% ± 8.1 (2 better, 6 similar) | +8.3% ± 8.9 | the "hazard" part does better than the forecast part |
| Writing assistant | +95.7% (8 better) | +97.8% | flattered by templated sample text; see its notebook for new wording |
| Forest growth | +2.7% ± 7.3 (1 better, 5 similar, 2 worse) | +5.1% ± 5.1 | at par with "same as last 7 days" |
| Daily taste | +4.8% ± 8.4 (3 better, 4 similar, 1 worse) | +0.7% ± 8.8 | too few reactions to learn from |

These results are on **sample data with planted habits**, so they show what the models *can* find, not how they will do on you. The same checks run, step by step in plain code, in the twelve
[Colab notebooks](../notebooks/README.md). Where a model cannot beat its baseline the app says so and uses the baseline.

### Version 2.6.0 re-test (8 sample histories of 120 days)

In short: the unusual-day detector, forest growth and the forecast error improved clearly, distraction risk and daily taste improved a little, and the rest were already at their ceiling on this data.

## Limitations

- These are statistics on your own history, not promises. Several models need a few weeks of data.
- **Weak is allowed.** On short histories the focus, growth and daily-taste models often only match their baselines (few unfinished sessions, few reactions), so they say so. Use real history for real answers.
- **Without scikit-learn** the rest of Peersive works and the cards say what to install: `pip install scikit-learn numpy`.
- **Daily picks** start using the bandit after about 15 reactions. The pick for a day is fixed from what was known before that day began, so saving a quote never swaps it for another.
- **Smart breaks are not a trained model.** The personal break point is a simple statistic: from the last four weeks it takes stretches over 30 minutes and finds the minute where the
  share of distracting time rises above where you start (clamped to 30 to 60 minutes; default 50 until it has seen about five long stretches on five different days).

## Tests

`tests/test_ml.py` plants real patterns in throw-away databases and checks that each model finds them, plus empty, constant and broken data.
`tests/e2e/ml_cards.js` drives every card and the Lab.
