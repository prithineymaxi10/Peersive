"""On-device machine learning: every model has to degrade gracefully, learn a pattern that is really there, and never claim more than it earned."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytest.importorskip("sklearn")


def py(tmp_path_factory_dir, code: str):
    env = {**os.environ, "PEERSIVE_DATA": str(tmp_path_factory_dir), "PEERSIVE_SIMULATE": "1", "PYTHONWARNINGS": "ignore"}
    prelude = f"import sys, json; sys.path.insert(0, {str(ROOT)!r})\nfrom server import auth, db, ml; (auth.login if auth.configured() else auth.create_account)('tester', 'correct horse battery'); db.init_db()\n"
    r = subprocess.run([sys.executable, "-c", prelude + textwrap.dedent(code)], env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


@pytest.fixture(scope="module")
def empty(tmp_path_factory):
    return tmp_path_factory.mktemp("ml-empty")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    d = tmp_path_factory.mktemp("ml-demo")
    py(d, "from server import demo; demo.seed_demo(); print(1)")
    return d


def test_every_model_is_registered_and_has_a_spec():
    from server import ml
    names = [s["name"] for s in ml.specs()]
    assert names == ml.MODULES and len(names) == 13
    tabs = {s["tab"] for s in ml.specs()}
    assert {"overview", "activity", "insights", "focus", "blocklist", "limits", "hydration", "notebook", "forest", "daily"} <= tabs
    for s in ml.specs():
        assert s["needed"] >= 0 and s["algorithm"] and s["question"] and s["source"] in ("pretrained", "personal", "hybrid") and s["trained_on"]


def test_empty_database_means_learning_never_an_error(empty):
    out = py(empty, "print(json.dumps({m['name']: [m['status'], m.get('note','')] for m in ml.status()}))")
    bad = {k: v for k, v in out.items() if v[0] == "error"}
    assert not bad, bad
    assert out["forecast"][0] == "learning" and "Still learning" in out["forecast"][1]
    assert out["focusfit"][0] == "learning" and out["notes"][0] == "learning" and out["bandit"][0] == "learning"


def test_demo_data_gives_only_honest_statuses(demo):
    out = py(demo, "print(json.dumps({m['name']: {'s': m['status'], 'v': m['verdict'], 'm': m['metrics']} for m in ml.status()}))")
    assert all(v["s"] in ("ready", "weak", "learning") for v in out.values()), {k: v["s"] for k, v in out.items()}
    for k, v in out.items():
        if v["s"] == "weak":
            assert v["v"] == "worse"
        if v["s"] == "ready":
            assert v["v"] != "worse"
    cat = out["categorizer"]["m"]
    assert cat["accuracy"] > 0.6 and cat["accuracy"] > 5 * cat["baseline_accuracy"]
    assert out["anomaly"]["m"]["caught_injected"] >= 0.45


def test_demo_predictions_are_well_formed(demo):
    out = py(demo, """
        res = {m: ml.run(m) for m in ml.MODULES}
        f = res['forecast']['data']; h = res['hydrofit']['data']; g = res['growth']['data']
        print(json.dumps({'f': f['p10'] <= f['projected'] <= f['p90'], 'fc': 0 <= f['chance_over_goal'] <= 1, 'h': h['p10'] <= h['projected'] <= h['p90'] + 1,
                          'hc': 0 <= h['chance_goal'] <= 1, 'g_sorted': [n['eta']['days'] for n in g['next'] if n.get('eta')] == sorted(n['eta']['days'] for n in g['next'] if n.get('eta')),
                          'tomorrow': abs(sum(res['daytypes']['data']['tomorrow']['probs'].values()) - 1) < 0.02}, default=str))
    """)
    assert all(out.values()), out


def test_categorizer_guesses_a_known_site(demo):
    out = py(demo, "print(json.dumps(ml.run('categorizer', text='reddit.com')['data']))")
    assert out["guesses"][0]["category"] == "Social Media"
    assert abs(sum(g["confidence"] for g in out["guesses"])) <= 1.0001


def test_focus_model_learns_that_mornings_work_and_nights_do_not(tmp_path):
    out = py(tmp_path, """
        import random, datetime as dt
        rng = random.Random(3)
        with db.conn() as c:
            for i in range(120):
                day = dt.date.today() - dt.timedelta(days=1 + i % 40)
                hour = rng.choice([9, 10, 11, 21, 22, 23])
                planned = rng.choice([25, 50])
                done = rng.random() < (0.93 if hour < 12 else 0.12)
                s = dt.datetime.combine(day, dt.time(hour, rng.randrange(60)))
                c.execute("INSERT INTO focus_sessions(start_ts,end_ts,planned_min,actual_sec,completed,blocks,label,source) VALUES(?,?,?,?,?,0,'','test')",
                          (s.strftime(db.ISO), (s + dt.timedelta(minutes=planned)).strftime(db.ISO), planned, planned * 60 if done else 300, int(done)))
        r = ml.run('focusfit', hour=10, minutes=25); n = ml.run('focusfit', hour=22, minutes=25)
        print(json.dumps({'status': r['status'], 'morning': r['data']['asked']['p'], 'night': n['data']['asked']['p'], 'best': r['data']['best'][0]['hour'], 'verdict': r['verdict']}))
    """)
    assert out["morning"] > 0.7 > 0.4 > out["night"] - 0.01 or out["morning"] - out["night"] > 0.4
    assert 8 <= out["best"] <= 12
    assert out["verdict"] == "better"


def test_bandit_learns_a_favourite_theme_and_is_stable_within_a_day(tmp_path):
    out = py(tmp_path, """
        import random, datetime as dt
        from server import wisdom
        rng = random.Random(1)
        for i in range(120):
            kind = 'quote'; idx = rng.randrange(len(wisdom.QUOTES)); th = wisdom.QUOTES[idx][2]
            reward = 1.0 if (th == 'nature' and rng.random() < 0.9) or rng.random() < 0.08 else 0.0
            ts = (dt.datetime.now() - dt.timedelta(days=60 - i // 2, minutes=i)).strftime(db.ISO)
            db.run("INSERT INTO wisdom_feedback(ts,kind,item_id,theme,reward) VALUES(?,?,?,?,?)", (ts, kind, idx, th, reward))
        r = ml.run('bandit')
        from server.ml import bandit
        before = bandit.theme_for(dt.date.today())
        wisdom.record_feedback('quote', 0, 1.0)            # reacting today must not change today's pick
        after = bandit.theme_for(dt.date.today())
        print(json.dumps({'fav': r['data']['favourite']['theme'], 'status': r['status'], 'same': before == after, 'has': before is not None}))
    """)
    assert out["fav"] == "nature" and out["status"] in ("ready", "weak") and out["same"] and out["has"]


def test_notes_model_suggests_tags_and_related_pages(tmp_path):
    out = py(tmp_path, """
        import datetime as dt
        topics = {'code': ('Refactor the parser module and fix the failing unit tests, then review the pull request and deploy the build', ['work']),
                  'run': ('Morning run along the river, five kilometres, legs felt strong, stretched and drank water after the jog', ['health'])}
        n = 0
        with db.conn() as c:
            for i in range(24):
                k = 'code' if i % 2 == 0 else 'run'; body, tags = topics[k]
                day = (dt.date.today() - dt.timedelta(days=i + 1)).isoformat(); now = db.now_iso()
                c.execute("INSERT INTO journal_entries(day,title,body,mood,tags,pinned,created_at,updated_at) VALUES(?,?,?,?,?,0,?,?)",
                          (day, k + ' ' + str(i), body + ' day ' + str(i), 4, json.dumps(tags), now, now))
        r = ml.run('notes', title='Code review', body='fixing tests in the parser and deploying the build', day=dt.date.today().isoformat())
        print(json.dumps({'status': r['status'], 'tags': [t['tag'] for t in r['data']['tags']][:1], 'related': [x['title'].split()[0] for x in r['data']['related']]}))
    """)
    assert out["status"] in ("ready", "weak") and out["tags"] == ["work"] and set(out["related"]) == {"code"}


def test_feedback_is_recorded_when_items_are_saved_skipped_and_seen(tmp_path):
    out = py(tmp_path, """
        from server import wisdom
        t = wisdom.today()
        qid, sid = (t['quote']['id'] + 1) % len(wisdom.QUOTES), (t['story']['id'] + 1) % len(wisdom.STORIES)
        wisdom.set_saved('quote', qid, True); wisdom.record_feedback('story', sid, 0.0); wisdom.mark_seen()
        rows = db.rows("SELECT kind, reward FROM wisdom_feedback ORDER BY id")
        print(json.dumps(rows))
    """)
    rewards = [(r["kind"], r["reward"]) for r in out]
    assert ("quote", 1.0) in rewards and ("story", 0.0) in rewards and ("quote", 0.25) in rewards and ("story", 0.25) in rewards


def test_hydration_model_survives_a_log_dated_in_the_future(tmp_path):
    """Regression: a negative 'minutes since last drink' once produced NaN inside the logistic model."""
    out = py(tmp_path, """
        import datetime as dt, random
        rng = random.Random(2)
        with db.conn() as c:
            for d in range(1, 30):
                for h in (8, 10, 12, 14, 16, 18, 20):
                    t = dt.datetime.combine(dt.date.today() - dt.timedelta(days=d), dt.time(h, rng.randrange(40)))
                    c.execute("INSERT INTO water(ts,ml,source) VALUES(?,?,'test')", (t.strftime(db.ISO), 250 + rng.choice([0, 50, 100])))
            c.execute("INSERT INTO water(ts,ml,source) VALUES(?,?,'test')", ((dt.datetime.now() + dt.timedelta(minutes=45)).strftime(db.ISO), 250))
        r = ml.run('hydrofit')
        print(json.dumps({'status': r['status'], 'ok': r['data'] is not None}))
    """)
    assert out["status"] in ("ready", "weak") and out["ok"]


def test_ml_endpoints(client):
    st = client.get("/api/ml/status").get_json()
    assert st["available"] is True and st["enabled"] is True and len(st["models"]) == 13
    assert client.get("/api/ml/nope").status_code == 404
    assert client.get("/api/ml/focusfit?hour=abc").status_code == 400
    r = client.get("/api/ml/forecast")
    assert r.status_code == 200 and r.get_json()["name"] == "forecast"
    n = client.post("/api/ml/notes", json={"title": "x", "body": "a few words about nothing in particular here"})
    assert n.status_code == 200 and n.get_json()["name"] == "notes"
    assert client.post("/api/ml/notes", json={"exclude_id": "zzz"}).status_code == 200
    assert client.post("/api/ml/retrain").status_code == 200


def test_switching_predictions_off_turns_every_model_off_and_back_on(client):
    try:
        assert client.put("/api/settings", json={"ml_enabled": False}).get_json()["ml_enabled"] is False
        st = client.get("/api/ml/status").get_json()
        assert all(m["status"] == "off" for m in st["models"])
        r = client.get("/api/ml/forecast").get_json()
        assert r["status"] == "off" and r["data"] is None
        assert client.post("/api/ml/retrain").status_code == 400
    finally:
        client.put("/api/settings", json={"ml_enabled": True})
    assert client.get("/api/ml/status").get_json()["enabled"] is True


def test_missing_scikit_learn_is_reported_not_fatal(client, monkeypatch):
    from server import ml
    monkeypatch.setattr(ml, "AVAILABLE", False)
    monkeypatch.setattr(ml, "WHY", "Install scikit-learn and numpy to turn this on")
    st = client.get("/api/ml/status").get_json()
    assert st["available"] is False and all(m["status"] == "unavailable" for m in st["models"])
    r = client.get("/api/ml/risk").get_json()
    assert r["status"] == "unavailable" and r["data"] is None and "scikit-learn" in r["note"]


def test_awkward_data_never_crashes_a_model(tmp_path):
    """Constant values, one lonely day, zero-length sessions and a limit with no history: every model answers 'learning' or a result, never 'error'."""
    out = py(tmp_path, """
        import datetime as dt
        now = dt.datetime.now()
        with db.conn() as c:
            for d in range(1, 31):                       # identical days: zero variance everywhere
                for h in (9, 10, 11):
                    t = (now - dt.timedelta(days=d)).replace(hour=h, minute=0, second=0)
                    c.execute("INSERT INTO usage(ts,app_exe,app_display,website,is_website,category,duration_sec,source) VALUES(?,?,?,?,?,?,?,'test')",
                              (t.strftime(db.ISO), 'code', 'Code', '', 0, 'Technology & Development', 1800))
            for i in range(30):
                s = (now - dt.timedelta(days=i + 1)).replace(hour=10)
                c.execute("INSERT INTO focus_sessions(start_ts,end_ts,planned_min,actual_sec,completed,blocks,label,source) VALUES(?,?,25,0,1,0,'','test')", (s.strftime(db.ISO), s.strftime(db.ISO)))
        db.run("INSERT INTO limits(kind,name,limit_minutes,period,block_mode,enabled,created_at) VALUES('website','never-used.com',30,'day','hard',1,?)", (db.now_iso(),))
        res = {m['name']: m['status'] for m in ml.status()}
        runs = {m: ml.run(m)['status'] for m in ml.MODULES}
        print(json.dumps({'status': res, 'runs': runs}))
    """)
    assert "error" not in out["status"].values(), out["status"]
    assert "error" not in out["runs"].values(), out["runs"]
