"""Smart breaks, the wellbeing log, the Time Machine and PDF reports."""
from datetime import date, datetime, timedelta

import pytest

from server import breaks, db, reports, timemachine, wellbeing


def _insert(ts: datetime, seconds: int, category="Technology & Development", app="VS Code", site="", source="t9"):
    db.run("INSERT INTO usage(ts,end_ts,app_exe,app_display,activity,website,category,is_website,duration_sec,source) VALUES(?,?,?,?,?,?,?,?,?,?)",
           (ts.strftime(db.ISO), (ts + timedelta(seconds=seconds)).strftime(db.ISO), app, app, "t", site, category, 1 if site else 0, seconds, source))


def _fill(start: datetime, minutes: int, **kw):
    """Continuous screen time, one row per minute (so there is never a 5 minute gap inside)."""
    for i in range(minutes):
        _insert(start + timedelta(minutes=i), 60, **kw)


@pytest.fixture()
def clean():
    def wipe():
        db.run("DELETE FROM usage WHERE source='t9'")
        db.run("DELETE FROM wellbeing_log WHERE source IN ('t9','live') AND ts < ?", ((datetime.now() - timedelta(hours=1)).strftime(db.ISO),))
        breaks._cache.update({"profile": None, "at": 0})
    wipe()
    yield
    wipe()


def _past(days=3, hour=9):
    d = date.today() - timedelta(days=days)
    return datetime(d.year, d.month, d.day, hour)


def test_wellbeing_log_validation(client):
    bad = [{"kind": "nope"}, {"kind": "mood", "value": 6}, {"kind": "mood"}, {"kind": "sleep", "value": 17}, {"kind": "sleep", "value": -1},
           {"kind": "eyes", "seconds": "x"}, {"kind": "walk", "time": "99:99x"}]
    for b in bad:
        r = client.post("/api/wellbeing/log", json=b)
        assert r.status_code in (400, 422), (b, r.status_code)
        assert r.get_json()["error"]
    future = (datetime.now() + timedelta(hours=2)).strftime("%H:%M")
    if (datetime.now() + timedelta(hours=2)).date() == date.today():
        assert client.post("/api/wellbeing/log", json={"kind": "walk", "time": future}).status_code in (400, 422)


def test_wellbeing_log_and_remove(client):
    before = client.get("/api/wellbeing").get_json()["today"]["eyes"]["n"]
    r = client.post("/api/wellbeing/log", json={"kind": "eyes", "seconds": 20})
    assert r.status_code == 200
    j = r.get_json()
    assert j["summary"]["today"]["eyes"]["n"] == before + 1
    assert "breaks" in j and j["breaks"]["state"] in ("working", "resting")
    assert client.delete(f"/api/wellbeing/{j['id']}").status_code == 200
    assert client.get("/api/wellbeing").get_json()["today"]["eyes"]["n"] == before


def test_one_mood_and_one_sleep_per_day(client):
    for v in (2, 5, 4):
        assert client.post("/api/wellbeing/log", json={"kind": "mood", "value": v}).status_code == 200
    for v in (6, 8.5):
        assert client.post("/api/wellbeing/log", json={"kind": "sleep", "value": v}).status_code == 200
    s = client.get("/api/wellbeing").get_json()
    assert s["mood_today"] == 4 and s["today"]["mood"]["n"] == 1
    assert s["sleep_today"] == 8.5 and s["today"]["sleep"]["n"] == 1
    assert len(s["week"]) == 14 and s["week"][-1]["mood"] == 4


def test_catalog_is_playable(client):
    cat = client.get("/api/wellbeing").get_json()["catalog"]
    assert {"box", "calm", "sleep", "sigh"} <= set(cat["breathing"])
    for p in cat["breathing"].values():
        assert p["phases"] and all(sec > 0 for _label, sec in p["phases"]) and p["how"]
    assert len(cat["stretches"]) >= 4
    for st in cat["stretches"]:
        assert st["steps"] and sum(sec for _t, sec in st["steps"]) <= st["seconds"] + 5
    assert cat["eyes"]["phases"][0][1] == 20


def test_score_math():
    zero = wellbeing.score_from({}, 0, 2500, False)
    assert zero["value"] == 0
    full = wellbeing.score_from({"eyes": 4, "stretch": 2, "breathe": 2, "walk": 1}, 2500, 2500, True)
    assert full["value"] == 100
    over = wellbeing.score_from({"eyes": 40, "stretch": 20, "breathe": 20, "walk": 10}, 9000, 2500, True)
    assert over["value"] == 100
    half_water = wellbeing.score_from({}, 1250, 2500, False)
    assert half_water["value"] == 15 and sum(wellbeing.WEIGHTS.values()) == 100


def test_breaks_status_shape(client):
    j = client.get("/api/breaks").get_json()
    for k in ("state", "level", "stretch_min", "due_min", "learned", "signals", "suggestions", "today", "week"):
        assert k in j
    assert j["level"] in ("fresh", "soon", "now", "overdue", "resting")
    assert 30 <= j["due_min"] <= 60 and len(j["week"]) == 7


def test_levels():
    assert breaks._level(10, 50) == "fresh" and breaks._level(40, 50) == "soon"
    assert breaks._level(55, 50) == "now" and breaks._level(80, 50) == "overdue"


def test_long_stretch_gets_a_break_suggestion(clean):
    now = _past(2, 12)
    _fill(now - timedelta(minutes=85), 85)
    s = breaks.status(now)
    assert s["state"] == "working" and s["level"] == "overdue" and s["stretch_min"] >= 80
    kinds = [x["kind"] for x in s["suggestions"]]
    assert kinds[0] in ("stretch", "walk") or "breathe" in kinds
    assert "eyes" in kinds


def test_gap_of_five_minutes_starts_a_new_stretch(clean):
    now = _past(2, 12)
    _fill(now - timedelta(minutes=70), 30)
    _fill(now - timedelta(minutes=30), 30)
    s = breaks.status(now)
    assert s["state"] == "working" and 28 <= s["stretch_min"] <= 31


def test_logged_rest_cuts_the_stretch(clean):
    now = _past(2, 12)
    _fill(now - timedelta(minutes=63), 60)
    assert breaks.status(now)["stretch_min"] >= 60
    wellbeing.log("breathe", 60, ts=now - timedelta(seconds=150), source="t9")
    s = breaks.status(now)
    assert s["state"] == "resting" and s["level"] == "resting"
    assert s["today"]["logged_breaks"] == 1


def test_stretch_restarts_after_a_logged_rest(clean):
    now = _past(2, 12)
    _fill(now - timedelta(minutes=70), 60)
    wellbeing.log("stretch", 90, ts=now - timedelta(minutes=9), source="t9")
    _fill(now - timedelta(minutes=6), 6)
    s = breaks.status(now)
    assert s["state"] == "working" and s["stretch_min"] <= 8 and s["level"] == "fresh"


def test_overload_suggests_breathing(clean):
    now = _past(2, 12)
    t0 = now - timedelta(minutes=14)
    for i in range(28):
        _insert(t0 + timedelta(seconds=30 * i), 30, category="Social Media", app=f"App{i % 4}")
    s = breaks.status(now)
    assert s["signals"]["overload"] is True
    assert s["suggestions"][0]["kind"] == "breathe"


def test_no_data_is_calm(clean):
    s = breaks.status(_past(5, 3))
    assert s["state"] == "resting" and s["suggestions"] == []


def test_compare_shape_and_validation(client):
    j = client.get("/api/timemachine/compare").get_json()
    assert {"a", "b", "metrics", "verdict", "highlights"} <= set(j)
    assert j["a"]["date"] == date.today().isoformat() and j["b"]["date"] == (date.today() - timedelta(days=1)).isoformat()
    assert set(j["a"]["hours"]) == {"productive", "neutral", "distracting"} and all(len(v) == 24 for v in j["a"]["hours"].values())
    assert len(j["a"]["cumulative_min"]) >= 24
    assert j["verdict"]["title"]
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert client.get(f"/api/timemachine/compare?a={tomorrow}").status_code in (400, 422)
    assert client.get("/api/timemachine/compare?a=garbage").status_code in (200, 400, 422)


def test_compare_two_synthetic_days(clean):
    a, b = _past(1, 9), _past(2, 9)
    _fill(a, 120)
    _fill(b, 60)
    _fill(b + timedelta(hours=3), 60, category="Entertainment", app="YouTube")
    c = timemachine.compare(a.date(), b.date())
    sa, sb = c["a"]["stats"], c["b"]["stats"]
    assert sa["seconds"] == 120 * 60 and sb["seconds"] == 120 * 60
    assert sb["distracting"] == 3600 and sa["distracting"] == 0
    assert c["same_time"] is None
    assert "scattered" not in c["verdict"]["title"].lower() or c["verdict"]["tone"] != "good"


def test_verdict_waits_for_data(clean):
    d0 = datetime.combine(date.today(), datetime.min.time())
    _fill(d0, 10)
    _fill(d0 - timedelta(days=1), 240)
    j = timemachine.compare(date.today(), date.today() - timedelta(days=1))
    assert j["verdict"]["title"] == "Too early to say"
    assert timemachine.compare(date.today() - timedelta(days=5), date.today() - timedelta(days=6))["verdict"]["title"] == "Nothing recorded on either day"


def test_heatmap_levels_and_best_worst(clean):
    d0 = _past(10, 9)
    for i, mins in enumerate((10, 40, 80, 120, 200)):
        _fill(d0 + timedelta(days=i), mins)
    h = timemachine.heatmap("screen", d0.date() - timedelta(days=2), d0.date() + timedelta(days=6))
    by = {x["date"]: x for x in h["days"]}
    assert len(h["days"]) == 9
    assert by[(d0 + timedelta(days=4)).date().isoformat()]["level"] == 4
    assert by[(d0 + timedelta(days=0)).date().isoformat()]["level"] == 1
    assert by[(d0 - timedelta(days=1)).date().isoformat()]["level"] == 0
    assert h["tracked_days"] >= 5 and h["max"] == pytest.approx(200 / 60, abs=0.01)
    assert len(h["weekday_avg"]) == 7


def test_heatmap_excludes_today_from_lightest_day(clean):
    d0 = _past(3, 9)
    _fill(d0, 90)
    _fill(d0 + timedelta(days=1), 100)
    now = datetime.now().replace(second=0, microsecond=0)
    _insert(now - timedelta(minutes=2), 60)
    h = timemachine.heatmap("screen", d0.date(), date.today())
    assert h["best"] is None or h["best"]["date"] != date.today().isoformat()
    assert h["worst"] is None or h["worst"]["date"] != date.today().isoformat()


def test_all_heatmap_metrics(client):
    for m in timemachine.METRICS:
        r = client.get(f"/api/timemachine/heatmap?metric={m}&from={(date.today() - timedelta(days=30)).isoformat()}&to={date.today().isoformat()}")
        assert r.status_code == 200, m
        j = r.get_json()
        assert j["metric"] == m and j["days"] and all(0 <= x["level"] <= 4 for x in j["days"])


def test_heatmap_range_limit(client):
    assert client.get("/api/timemachine/heatmap?from=2020-01-01&to=2026-01-01").status_code in (400, 422)
    assert client.get(f"/api/timemachine/heatmap?from={date.today().isoformat()}&to={(date.today() - timedelta(days=3)).isoformat()}").status_code in (200, 400, 422)


def test_report_periods():
    d = date(2026, 11, 18)
    w = reports.bounds("weekly", d)
    assert w["start"] == date(2026, 11, 16) and w["full_end"] == date(2026, 11, 22)
    m = reports.bounds("monthly", d)
    assert m["start"] == date(2026, 11, 1) and m["full_end"] == date(2026, 11, 30)
    assert reports.bounds("daily", d)["start"] == d
    old = reports.bounds("monthly", date(2026, 2, 10))
    assert old["full_end"] == date(2026, 2, 28)


@pytest.mark.parametrize("kind", ["daily", "weekly", "monthly"])
def test_report_pdf_downloads(client, kind):
    r = client.get(f"/api/reports/{kind}.pdf")
    assert r.status_code == 200
    assert r.mimetype == "application/pdf" and r.data.startswith(b"%PDF") and len(r.data) > 3000
    cd = r.headers["Content-Disposition"]
    assert cd.startswith("attachment") and ".pdf" in cd and "peersive-" in cd
    assert r.headers["Cache-Control"] == "no-store"


def test_report_pdf_for_empty_and_old_days(client):
    old = (date.today() - timedelta(days=700)).isoformat()
    for kind in ("daily", "weekly", "monthly"):
        r = client.get(f"/api/reports/{kind}.pdf?date={old}")
        assert r.status_code == 200 and r.data.startswith(b"%PDF")


def test_report_future_date_is_capped(client):
    r = client.get(f"/api/reports/daily.pdf?date={(date.today() + timedelta(days=30)).isoformat()}")
    assert r.status_code == 200 and date.today().isoformat() in r.headers["Content-Disposition"]


def test_report_unknown_kind_and_preview(client):
    assert client.get("/api/reports/yearly.pdf").status_code == 404
    assert client.get("/api/reports/preview?kind=yearly").status_code in (400, 422)
    p = client.get("/api/reports/preview?kind=weekly").get_json()
    assert p["title"] if "title" in p else p


def test_report_names_the_user_and_warns_unencrypted(client):
    pdf = reports.build_pdf("daily", date.today(), "tester")
    text = pdf.decode("latin-1", "ignore")
    assert pdf.startswith(b"%PDF")
    try:
        from pypdf import PdfReader
    except ImportError:
        return
    import io
    t = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert "tester" in t and "not encrypted" in t.lower() and text


def test_report_non_latin_username_does_not_break(client):
    assert reports.build_pdf("daily", date.today(), "Ünï 日本語").startswith(b"%PDF")


def test_reports_require_sign_in(anon):
    assert anon.get("/api/reports/daily.pdf").status_code == 401
    assert anon.get("/api/breaks").status_code == 401
    assert anon.get("/api/wellbeing").status_code == 401
    assert anon.get("/api/timemachine/compare").status_code == 401


def test_most_productive_day_is_by_productive_time_not_share(clean):
    long_day, short_day = _past(2, 9), _past(1, 9)
    _fill(long_day, 240)
    _fill(long_day + timedelta(hours=5), 60, category="Entertainment", app="YouTube")
    _fill(short_day, 40)
    a = reports.aggregate("weekly", date.today())
    if long_day.date() >= a["bounds"]["start"] and short_day.date() >= a["bounds"]["start"]:
        assert a["best_day"] == long_day.date().isoformat()
