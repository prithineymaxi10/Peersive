"""React to Peersive: send a message to your own server whenever something is blocked or a focus session ends."""
import json
import urllib.request

URL = "http://localhost:8080/peersive"


def post(kind, event):
    req = urllib.request.Request(URL, data=json.dumps({"kind": kind, **event}).encode(), headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=3).read()


def register(api):
    api.set_title("Webhook")
    api.on("block", lambda e: post("block", e))
    api.on("focus_end", lambda e: post("focus_end", e))
    api.on("limit", lambda e: post("limit", e))
