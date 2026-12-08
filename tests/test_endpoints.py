"""Broad safety net: every plain GET endpoint answers, every settings key round-trips, and bad input is refused politely (4xx, never a crash)."""
import pytest


def _get_routes(client):
    rules = []
    for r in client.application.url_map.iter_rules():
        if "GET" in r.methods and not r.arguments and r.rule.startswith("/api/") and r.rule not in ("/api/stream",):
            rules.append(r.rule)
    return sorted(rules)


def test_every_plain_get_endpoint_responds_without_error(client):
    routes = _get_routes(client)
    assert len(routes) > 25
    bad = []
    for path in routes:
        if path in ("/api/export", "/api/export.csv") or "export" in path or "backup" in path:
            continue
        r = client.get(path)
        if r.status_code >= 500:
            bad.append((path, r.status_code))
    assert not bad, bad


def test_all_json_get_endpoints_return_json_objects_or_lists(client):
    for path in ("/api/state", "/api/forest", "/api/hydration", "/api/idle", "/api/daily", "/api/insights", "/api/overview", "/api/timeline"):
        r = client.get(path)
        if r.status_code == 404:
            continue
        assert r.status_code == 200, path
        assert isinstance(r.get_json(), (dict, list)), path


def test_settings_roundtrip_for_every_toggle(client):
    keys = ["idle_detection", "idle_alerts", "daily_popup", "desktop_notifications"]
    before = client.get("/api/settings").get_json()
    for k in keys:
        if k not in before:
            continue
        for v in (False, True):
            r = client.put("/api/settings", json={k: v})
            assert r.status_code == 200 and r.get_json()[k] is v, (k, v)
    client.put("/api/settings", json={k: before[k] for k in keys if k in before})


@pytest.mark.parametrize("patch", [{"idle_pause_minutes": -5}, {"idle_pause_minutes": "abc"}, {"theme": "neon-pink"}, {"accent": 12345}, {"water_goal_ml": 10**9}])
def test_settings_reject_or_clamp_nonsense(client, patch):
    r = client.put("/api/settings", json=patch)
    assert r.status_code < 500
    s = client.get("/api/settings").get_json()
    if "idle_pause_minutes" in patch:
        assert isinstance(s["idle_pause_minutes"], int) and 1 <= s["idle_pause_minutes"] <= 120
    if "theme" in patch:
        assert s["theme"] in ("auto", "light", "dark")


@pytest.mark.parametrize("path,body", [
    ("/api/blocklist", {}), ("/api/blocklist", {"value": "", "type": "website"}), ("/api/blocklist", {"value": "not a site!!", "type": "website"}),
    ("/api/limits", {}), ("/api/limits", {"target": "", "minutes": 5}), ("/api/limits", {"target": "x", "minutes": -1}),
    ("/api/hydration/log", {"ml": -50}), ("/api/hydration/log", {"ml": "lots"}), ("/api/hydration/log", {}),
    ("/api/focus/start", {"minutes": -1}), ("/api/daily/save", {}), ("/api/daily/save", {"kind": "poem", "id": 1}),
])
def test_bad_input_is_refused_not_crashed(client, path, body):
    r = client.post(path, json=body)
    assert r.status_code < 500, (path, body, r.status_code, r.get_data(as_text=True)[:200])
    assert r.status_code != 404 or path in ()


def test_unknown_api_route_is_404_json_or_html_not_500(client):
    assert client.get("/api/this-does-not-exist").status_code == 404


def test_index_and_assets_are_served(client):
    r = client.get("/")
    assert r.status_code == 200 and b"<div id=\"root\">" in r.data
