# peersive_sample_data.csv

One csv file, shared by all twelve notebooks. One row per record; the `record_type` column says what the row is, and only the columns that belong to that type are filled.

| record_type | rows | what it is | columns used |
|---|---|---|---|
| `usage` | ~6,500 | a stretch of time in one app or website | `ts`, `end_ts`, `app_exe`, `app_display`, `website`, `is_website`, `category`, `window_title`, `duration_sec` |
| `focus_session` | 134 | a focus session | `ts` (start), `end_ts`, `planned_min`, `actual_sec`, `completed` (1 = finished), `blocks`, `title` |
| `water` | 305 | a glass of water | `ts`, `ml` |
| `note` | 34 | a notebook page | `day`, `ts`, `title`, `body`, `mood` (1–5), `tags` (JSON list) |
| `reaction` | 92 | a reaction to a quote or story (1 saved, 0 skipped, 0.25 ignored) | `ts`, `kind`, `item_id`, `theme`, `reward` |
| `limit` | 2 | a daily limit | `kind` (app/website/category), `name`, `period`, `limit_minutes` |
| `goal` | 3 | a daily goal | `title`, `period`, `metric`, `direction` (max/min), `target_minutes` |
| `name_label` | 9,703 | an app or site name and its category (what the categorizer learns from) | `name`, `category` |
| `event` | 204 | something the app did (e.g. a block) | `ts`, `kind`, `body` (JSON) |

Times are local ISO timestamps. **The data is made up**: it was produced by the app's own sample-data generator (`seed_demo(days=120, seed=7)`) with a few habits planted on purpose, and the file is
deterministic apart from its end date, which is the day it was generated. Recreate it with `lab.load_sample(120, 7); lab.export_csv("peersive_sample_data.csv")`.

**Your own data:** any csv in this layout works in the notebooks. The repo's `notebooks/lab/peersive_lab.py` can turn a Peersive backup into it (`lab.load_backup(path)` then `lab.export_csv("my.csv")`).
