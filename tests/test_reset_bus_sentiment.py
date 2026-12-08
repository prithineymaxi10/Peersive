"""Sample data really goes away (including what the forest earned from it), changes reach every screen, and the Notebook mood reader works."""
import json


def _forest_state():
    from server import db
    return {"unlocks": sorted(r["key"] for r in db.rows("SELECT key FROM unlocks")), "quest": db.one("SELECT COUNT(*) n FROM quest_days")["n"],
            "wins": db.one("SELECT COUNT(*) n FROM goal_wins")["n"], "usage": db.one("SELECT COUNT(*) n FROM usage")["n"]}


def test_clearing_sample_data_restores_the_state_from_before(client):
    from server import demo, forest
    client.post("/api/demo", json={"action": "clear"})
    forest.sync(announce=False)
    before = _forest_state()
    assert client.post("/api/demo", json={"action": "load"}).status_code == 200
    forest.sync(announce=False)
    during = _forest_state()
    assert during["usage"] > before["usage"] and len(during["unlocks"]) >= len(before["unlocks"])
    client.post("/api/demo", json={"action": "clear"})
    after = _forest_state()
    assert after == before, (before, after)
    assert not demo.has_demo()
    st = client.get("/api/forest").get_json()
    assert st is not None


def test_changes_are_announced_on_the_data_bus(client):
    from server.state import bus
    q = bus.subscribe()
    client.post("/api/hydration", json={"ml": 250})
    seen = []
    while not q.empty():
        seen.append(q.get_nowait())
    assert any(e.get("type") == "data" and e.get("path") == "/api/hydration" for e in seen), seen
    bus.unsubscribe(q)


def test_sentiment_endpoint_reads_tone_and_picks_a_fitting_quote(client):
    low = client.post("/api/ml/sentiment", json={"title": "Bad day", "body": "I wasted the whole afternoon scrolling and feel awful and tired about it."}).get_json()
    high = client.post("/api/ml/sentiment", json={"title": "Good day", "body": "Went for a lovely walk in the sun and I feel calm, happy and proud of my work."}).get_json()
    assert low["data"]["tone"]["label"] == "negative" and high["data"]["tone"]["label"] == "positive"
    assert low["data"]["tone"]["score"] < 0 < high["data"]["tone"]["score"]
    for r in (low, high):
        sg = r["data"]["suggestion"]
        assert sg["quote"]["text"] and sg["story"]["title"] and sg["why"]
    assert low["data"]["suggestion"]["theme"] in ("focus", "rest", "calm", "resilience", "health")


def test_sentiment_model_matches_its_published_numbers():
    import csv
    from pathlib import Path
    from server.ml import sentiment
    rows = list(csv.DictReader(open(Path(__file__).resolve().parent.parent / "data" / "diary_check.csv", encoding="utf8")))
    P = sentiment.probabilities([r["text"] for r in rows])
    labels = ("negative", "neutral", "positive")
    acc = sum(labels[k] == r["label"] for k, r in zip(P.argmax(1), rows)) / len(rows)
    assert acc >= 0.85, acc
    assert sentiment.read("ok") is None
    meta = json.loads((Path(sentiment.MODEL_PATH).with_name("sentiment_meta.json")).read_text())
    assert abs(meta["diary_check"]["accuracy_3class"] - acc) < 0.03


def test_daily_follows_the_notebook_tone(client):
    from datetime import date
    from server import db, wisdom
    now = db.now_iso()
    with db.conn() as c:
        c.execute("DELETE FROM journal_entries")
        c.execute("INSERT INTO journal_entries(day,title,body,mood,tags,created_at,updated_at,source) VALUES(?,?,?,?,?,?,?,'live')",
                  (date.today().isoformat(), "Rough", "I lost the whole day to my phone, I feel awful, guilty and so tired of it.", None, "[]", now, now))
    th, why = wisdom._yesterday_need(date.today())
    assert "notebook" in why and th in ("focus", "rest", "calm", "resilience", "health")
    with db.conn() as c:
        c.execute("DELETE FROM journal_entries")
