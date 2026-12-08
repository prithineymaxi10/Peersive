# Model notebooks (Google Colab)

One notebook per on-device model. Each one is a plain, visible, step-by-step pipeline: **load the csv → preprocess → train and predict → model accuracy → benchmark against a baseline**. There is no hidden code: every line is in the notebook and uses only pandas, numpy, scikit-learn and matplotlib, so it runs on Google Colab as it is.

| # | Notebook (by algorithm) | Used in Peersive for | Must beat |
|---|---|---|---|
| 1 | `01_forecast_model_bakeoff` | screen-time forecast (Overview): 6 models vs 4 simple rules | the best simple rule, chosen on training days |
| 2 | `02_water_forecast_bakeoff_hazard` | water forecast and reminder timing | the best simple rule; the flat chance of drinking |
| 3 | `03_risk_model_bakeoff` | distraction risk by hour (Insights): tree ensemble vs forest vs logistic | how often that hour turned distracting recently |
| 4 | `04_logistic_regression` | will a focus session be finished (Focus) | the overall finish rate |
| 5 | `05_quantile_regression` | a limit you could keep (Limits) | a flat 80th-percentile limit |
| 6 | `06_local_outlier_factor_bakeoff` | unusual days (Activity): LOF vs Isolation Forest vs elliptic envelope | a total-screen-time-only check |
| 7 | `07_kmeans_clustering` | day types (Insights) | your commonest day type |
| 8 | `08_tfidf_linear_svm` | smart categories (Activity) | the most common category |
| 9 | `09_tfidf_nearest_neighbours_ridge` | related pages, tags, mood (Notebook) | your most-used tag / average mood |
| 10 | `10_markov_chain` | next app, gateways, what to block (Blocklist) | your most-used apps |
| 11 | `11_growth_pace_bakeoff_monte_carlo` | forest growth and arrival dates (Forest): 6 pace estimators | the last 7 days |
| 12 | `12_thompson_sampling_bandit_prior_selection` | daily quote themes (Daily) | the overall save rate |

All twelve load the same file, **`data/peersive_sample_data.csv`** (columns explained in `data/README.md`).

## Use on Google Colab
1. Go to <https://colab.research.google.com> → **File → Upload notebook** and pick a `.ipynb`.
2. **Runtime → Run all**. In Step 1 Colab asks for a file: choose **`peersive_sample_data.csv`** (or drag it into the Files panel on the left first and nothing is asked). A run takes under two minutes.
3. Read it top to bottom: every notebook has the same steps.

## The steps in every notebook
| Step | What happens |
|---|---|
| 1 Load the csv | `pd.read_csv`, a count of each record type, and which types this notebook uses |
| 2 How the algorithm works | plain words, no code |
| 3 Preprocess | turn the rows into what the model needs (hourly seconds, one row per day, text vectors, sequences...) |
| 4 Train | fit the model on the earlier data only; in notebooks 1, 2, 3, 6 and 11 several algorithms compete (a *bake-off*) and the winner is picked on training data, never on the test data |
| 5 Predict | predictions on data it has not seen, next to what really happened |
| 6 Model accuracy | the right measure for that model (error, accuracy, coverage...) |
| 7 Benchmark | the same test for a simple baseline, and where useful for other algorithms; the verdict is *better* at +8% or more, *worse* at -5% or less, otherwise *similar* |
| 8 Stability | the improvement recomputed over 1,000 resamples of the test cases |
| 9 Predict right now | what the model says about the last (in-progress) day or tomorrow |
| 10 Conclusion | one plain sentence, and the caveats |

## Good to know
- The sample data is **synthetic** with planted habits, so it shows what a model *can* find. Some models (screen-time forecast, water forecast, focus, bandit) only match or lose to their baseline on it, and the notebooks say so.
- The numbers are the same algorithms as the app uses but computed from the csv alone; they can differ from the app's *Models* page by a few points (the app sees a few more record types, e.g. goal wins, and its own clock).
- **Your own data:** the notebooks read the csv layout described in `data/README.md`. The app does not yet have an export button for this layout; the repo can write it with `notebooks/lab/peersive_lab.py` (`lab.load_backup(...)`, then `lab.export_csv(...)`).

Rebuild: `python scripts/build_notebooks.py --run -j 4` (needs `nbformat nbconvert ipykernel matplotlib pandas scikit-learn`). The text lives in `scripts/notebook_text.json`, the code in `scripts/nbsrc_*.py`.
