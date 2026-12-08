"""Daily, weekly and monthly reports as PDF files, made on this computer with ReportLab."""
from __future__ import annotations

import calendar
import io
from datetime import date, datetime, timedelta

from . import analytics, breaks, db, forest, hydration, timemachine, wellbeing

KINDS = ("daily", "weekly", "monthly")
INK, MUTED, LINE, ACCENT = "#0F172A", "#64748B", "#E2E8F0", "#4F46E5"
CLS = {"productive": "#22A06B", "neutral": "#94A3B8", "distracting": "#F0603A"}


class Unavailable(RuntimeError):
    """ReportLab is not installed."""


def bounds(kind: str, d: date) -> dict:
    """The period a report covers."""
    today = date.today()
    if kind == "daily":
        start = end = full_end = d
        pstart = pend = d - timedelta(days=1)
        label, title = d.strftime("%A %d %B %Y"), "Daily report"
    elif kind == "weekly":
        start = d - timedelta(days=d.weekday())
        full_end = start + timedelta(days=6)
        end = min(full_end, today)
        pstart, pend = start - timedelta(days=7), start - timedelta(days=1)
        label, title = f"{start.strftime('%d %b')} to {full_end.strftime('%d %b %Y')}", "Weekly report"
    else:
        start = d.replace(day=1)
        full_end = d.replace(day=calendar.monthrange(d.year, d.month)[1])
        end = min(full_end, today)
        pend = start - timedelta(days=1)
        pstart = pend.replace(day=1)
        label, title = d.strftime("%B %Y"), "Monthly report"
    return {"kind": kind, "start": start, "end": max(start, end), "full_end": full_end, "pstart": pstart, "pend": pend, "label": label, "title": title,
            "partial": (end < full_end) or (kind == "daily" and d >= today)}


def _sum(days: dict, key: str) -> int:
    return sum(x.get(key) or 0 for x in days.values())


def aggregate(kind: str, d: date) -> dict:
    b = bounds(kind, d)
    start, end = b["start"], b["end"]
    days = timemachine.day_stats(start, end)
    prev = timemachine.day_stats(b["pstart"], b["pend"])
    tot = {k: _sum(days, k) for k in ("seconds", "productive", "neutral", "distracting", "focus_min", "focus_sessions", "blocks", "water_ml", "switches")}
    ptot = {k: _sum(prev, k) for k in ("seconds", "productive", "distracting", "focus_min", "blocks")}
    n_days = len([x for x in days.values() if x["seconds"]])
    s_iso, e_iso = timemachine._iso(start), timemachine._iso(end + timedelta(days=1))
    cls: dict = {}
    per_cat: dict[str, int] = {}
    apps: dict[str, list] = {}
    sites: dict[str, list] = {}
    for r in db.rows("SELECT category, app_display, website, SUM(duration_sec) s FROM usage WHERE ts>=? AND ts<? GROUP BY category, app_display, website", (s_iso, e_iso)):
        c = cls.get(r["category"])
        if c is None:
            c = cls[r["category"]] = db.category_class(r["category"] or "")
        sec = int(r["s"] or 0)
        per_cat[r["category"] or "Uncategorized"] = per_cat.get(r["category"] or "Uncategorized", 0) + sec
        if r["app_display"] and r["app_display"].lower() not in analytics.BROWSER_NAMES:
            apps.setdefault(r["app_display"], [0, c])[0] += sec
        if r["website"]:
            sites.setdefault(r["website"], [0, c])[0] += sec
    top = lambda t, n=8: [{"name": k, "seconds": v[0], "class": v[1]} for k, v in sorted(t.items(), key=lambda kv: -kv[1][0])[:n]]  # noqa: E731
    if kind == "daily":
        det = timemachine._detail(start)
        series = [{"label": f"{h:02d}", "productive": det["hours"]["productive"][h], "neutral": det["hours"]["neutral"][h], "distracting": det["hours"]["distracting"][h]} for h in range(6, 24)]
        series_title = "Your day, hour by hour"
    else:
        series = []
        dd = start
        while dd <= b["full_end"]:
            x = days.get(dd.isoformat(), {})
            series.append({"label": dd.strftime("%a") if kind == "weekly" else str(dd.day), "productive": x.get("productive", 0), "neutral": x.get("neutral", 0), "distracting": x.get("distracting", 0)})
            dd += timedelta(days=1)
        series_title = "Day by day"
    sc = analytics.focus_score(tot["seconds"], tot["productive"], tot["neutral"], tot["blocks"], tot["focus_min"], max(1, n_days))
    goal = hydration.goal_ml()
    wb = wellbeing.per_day(start, end)
    prof = breaks.profile()
    bd = [prof["by_day"].get((start + timedelta(days=i)).isoformat()) for i in range((end - start).days + 1)]
    bd = [x for x in bd if x]
    mood = [v["mood"] for v in wb.values() if v.get("mood") is not None]
    sleep = [v["sleep"] for v in wb.values() if v.get("sleep") is not None]
    water_days = [x["water_ml"] for x in days.values() if x["water_ml"]]
    wells = [x["wellbeing"] for x in days.values() if x.get("wellbeing") is not None]
    ranked = sorted([(k, x) for k, x in days.items() if x["seconds"] >= 1800], key=lambda kv: (kv[1]["productive"] / kv[1]["seconds"]))
    wins = db.one("SELECT COUNT(*) n FROM goal_wins WHERE ts>=? AND ts<?", (s_iso, e_iso))
    limits = db.one("SELECT COUNT(*) n FROM events WHERE kind='limit' AND ts>=? AND ts<?", (s_iso, e_iso))
    stats = forest.stats()
    lv = forest._level(forest._points(stats))
    agg = {
        "bounds": b, "kind": kind, "days": days, "tot": tot, "ptot": ptot, "active_days": n_days, "score": sc, "series": series, "series_title": series_title,
        "categories": [{"name": k, "seconds": v, "class": db.category_class(k)} for k, v in sorted(per_cat.items(), key=lambda kv: -kv[1])[:8]],
        "apps": top(apps), "sites": top(sites),
        "best_day": max(ranked, key=lambda kv: kv[1]["productive"])[0] if ranked else None, "toughest_day": ranked[0][0] if len(ranked) > 1 else None,
        "water": {"avg": round(sum(water_days) / len(water_days)) if water_days else None, "goal": goal, "goal_days": sum(1 for v in water_days if v >= goal), "logged_days": len(water_days)},
        "wellbeing": {"score_avg": round(sum(wells) / len(wells)) if wells else None, "eyes": sum(v.get("eyes", 0) for v in wb.values()), "stretch": sum(v.get("stretch", 0) for v in wb.values()),
                      "breathe": sum(v.get("breathe", 0) for v in wb.values()), "walk": sum(v.get("walk", 0) for v in wb.values()), "mindful_min": round(sum(v.get("breathe_sec", 0) for v in wb.values()) / 60),
                      "mood_avg": round(sum(mood) / len(mood), 1) if mood else None, "sleep_avg": round(sum(sleep) / len(sleep), 1) if sleep else None,
                      "longest_stretch": max((x["longest"] for x in bd), default=None), "over_min": sum(x["over"] for x in bd) if bd else None, "due": prof["due"]},
        "goal_wins": wins["n"] if wins else 0, "limit_hits": limits["n"] if limits else 0, "forest": {"level": lv.get("name"), "level_no": lv.get("level")},
    }
    agg["highlights"] = _highlights(agg)
    return agg


def dur(sec: float) -> str:
    sec = int(round(sec))
    h, m = sec // 3600, (sec % 3600) // 60
    return f"{h}h {m:02d}m" if h else f"{m}m" if m else ("0m" if sec <= 0 else "<1m")


def _highlights(a: dict) -> list[str]:
    t, p, out = a["tot"], a["ptot"], []
    if not t["seconds"]:
        return ["Nothing was tracked in this period."]
    share = round(100 * t["productive"] / t["seconds"])
    out.append(f"{share}% of your screen time was productive ({dur(t['productive'])}); {dur(t['distracting'])} went to distracting things.")
    if p["seconds"]:
        pct = round(100 * (t["seconds"] - p["seconds"]) / p["seconds"])
        if abs(pct) >= 5 and not a["bounds"]["partial"]:
            out.append(f"Screen time was {abs(pct)}% {'higher' if pct > 0 else 'lower'} than the period before ({dur(p['seconds'])}).")
        pd_ = t["distracting"] - p["distracting"]
        if abs(pd_) >= 900 and not a["bounds"]["partial"]:
            out.append(f"Distracting time {'rose' if pd_ > 0 else 'fell'} by {dur(abs(pd_))}.")
    if a["kind"] != "daily" and a["best_day"]:
        out.append(f"Your most productive day was {date.fromisoformat(a['best_day']).strftime('%A %d %B')}.")
    if a["categories"]:
        c = a["categories"][0]
        out.append(f"Most of your time went to {c['name']} ({dur(c['seconds'])}).")
    if t["focus_min"]:
        out.append(f"{t['focus_sessions']} focus session{'s' if t['focus_sessions'] != 1 else ''} added up to {dur(t['focus_min'] * 60)}.")
    w = a["wellbeing"]
    if w["longest_stretch"]:
        out.append(f"Your longest stretch without a break was {w['longest_stretch']} minutes" + (f"; {w['over_min']} minutes were beyond your break point of {w['due']}." if w["over_min"] else "."))
    return out[:6]


def build_pdf(kind: str, d: date, username: str | None = None) -> bytes:
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import BaseDocTemplate, Flowable, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle
    except Exception as exc:  # pragma: no cover
        raise Unavailable("PDF reports need the ReportLab package. Install it with: pip install reportlab") from exc

    a = aggregate(kind, d)
    b = a["bounds"]
    W, H = A4
    M = 18 * mm
    cw = W - 2 * M
    hexc = colors.HexColor

    def style(name, size=10, lead=None, color=INK, bold=False, after=0):
        return ParagraphStyle(name, fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size, leading=lead or size * 1.35, textColor=hexc(color), spaceAfter=after, alignment=TA_LEFT)
    body, small = style("body", 10, 14), style("small", 8.5, 11, MUTED)

    class Section(Flowable):
        def __init__(self, text):
            super().__init__()
            self.text, self.width, self.height = text, cw, 26

        def draw(self):
            c = self.canv
            c.setFillColor(hexc(ACCENT))
            c.roundRect(0, 6, 4, 16, 2, stroke=0, fill=1)
            c.setFillColor(hexc(INK))
            c.setFont("Helvetica-Bold", 13)
            c.drawString(11, 9, self.text)

    class Stacked(Flowable):
        """Bars of productive / neutral / distracting time."""
        def __init__(self, series, height=120):
            super().__init__()
            self.series, self.width, self.height = series, cw, height

        def draw(self):
            c, s = self.canv, self.series
            top = max((x["productive"] + x["neutral"] + x["distracting"] for x in s), default=0) or 1
            hours_unit = top >= 3600
            plot_h, base = self.height - 30, 18
            n = max(1, len(s))
            step = self.width / n
            bw = min(26, step * 0.7)
            c.setStrokeColor(hexc(LINE))
            c.setLineWidth(.5)
            for i in range(4):
                y = base + plot_h * i / 3
                c.line(0, y, self.width, y)
                c.setFillColor(hexc(MUTED))
                c.setFont("Helvetica", 7)
                v = top * i / 3
                c.drawString(0, y + 2, f"{v / 3600:.1f}h" if hours_unit else f"{round(v / 60)}m")
            for i, x in enumerate(s):
                x0 = i * step + (step - bw) / 2
                y = base
                for key in ("productive", "neutral", "distracting"):
                    h = plot_h * x[key] / top
                    if h > 0.3:
                        c.setFillColor(hexc(CLS[key]))
                        c.rect(x0, y, bw, h, stroke=0, fill=1)
                        y += h
                c.setFillColor(hexc(MUTED))
                c.setFont("Helvetica", 6.5 if n > 20 else 7.5)
                if n <= 31 and (n <= 14 or i % 2 == 0):
                    c.drawCentredString(x0 + bw / 2, 6, x["label"])
            lx = self.width - 190
            for j, (key, name) in enumerate((("productive", "Productive"), ("neutral", "Neutral"), ("distracting", "Distracting"))):
                c.setFillColor(hexc(CLS[key]))
                c.rect(lx + j * 64, self.height - 9, 7, 7, stroke=0, fill=1)
                c.setFillColor(hexc(MUTED))
                c.setFont("Helvetica", 7.5)
                c.drawString(lx + j * 64 + 10, self.height - 8, name)

    class HBars(Flowable):
        def __init__(self, rows, width):
            super().__init__()
            self.rows, self.width, self.height = rows, width, max(14, 17 * len(rows))

        def draw(self):
            c = self.canv
            top = max((r["seconds"] for r in self.rows), default=0) or 1
            label_w = self.width * 0.40
            for i, r in enumerate(self.rows):
                y = self.height - 14 - i * 17
                c.setFillColor(hexc(INK))
                c.setFont("Helvetica", 8.5)
                name = r["name"] if len(r["name"]) <= 30 else r["name"][:29] + "..."
                c.drawString(0, y + 2, name)
                bw = (self.width - label_w - 44) * r["seconds"] / top
                c.setFillColor(hexc("#EEF1F6"))
                c.roundRect(label_w, y, self.width - label_w - 44, 9, 3, stroke=0, fill=1)
                c.setFillColor(hexc(CLS.get(r["class"], ACCENT)))
                if bw > 1:
                    c.roundRect(label_w, y, max(bw, 3), 9, 3, stroke=0, fill=1)
                c.setFillColor(hexc(MUTED))
                c.setFont("Helvetica", 8)
                c.drawRightString(self.width, y + 1.5, dur(r["seconds"]))

    def kpi(label, value, sub="", tone=INK):
        return [Paragraph(f'<font size="7.5" color="{MUTED}">{label.upper()}</font>', body), Paragraph(f'<font size="17" color="{tone}"><b>{value}</b></font>', style("k", 17, 20)),
                Paragraph(sub or "&nbsp;", small)]

    def delta_text(now, before, lower_better=True):
        if not before or a["bounds"]["partial"] and a["kind"] != "daily":
            return ""
        pct = round(100 * (now - before) / before)
        if abs(pct) < 3:
            return "about the same as before"
        return f'<font color="{"#22A06B" if (pct < 0) == lower_better else "#F0603A"}">{"up" if pct > 0 else "down"} {abs(pct)}%</font> on the period before'

    t, sc = a["tot"], a["score"]
    n_days = max(1, a["active_days"])
    avg_line = f"{dur(t['seconds'] / n_days)} a day" if a["kind"] != "daily" else ""
    cards = [
        kpi("Screen time", dur(t["seconds"]), delta_text(t["seconds"], a["ptot"]["seconds"]) or avg_line),
        kpi("Productive", dur(t["productive"]), f"{round(100 * t['productive'] / t['seconds'])}% of your time" if t["seconds"] else "", "#22A06B"),
        kpi("Distracting", dur(t["distracting"]), delta_text(t["distracting"], a["ptot"]["distracting"]), "#F0603A"),
        kpi("Focus score", str(sc["value"]) if sc else "-", "out of 100"),
    ]
    cards2 = [
        kpi("Focus sessions", str(t["focus_sessions"]), dur(t["focus_min"] * 60) if t["focus_min"] else "none yet"),
        kpi("Blocked attempts", str(t["blocks"]), delta_text(t["blocks"], a["ptot"]["blocks"])),
        kpi("Water", f"{round(t['water_ml'] / 1000, 1)} L" if a["kind"] == "daily" else (f"{round(a['water']['avg'] / 1000, 1)} L" if a["water"]["avg"] else "-"),
            f"of {round(a['water']['goal'] / 1000, 1)} L goal" if a["kind"] == "daily" else f"a day, goal met {a['water']['goal_days']} of {a['water']['logged_days']} days"),
        kpi("Wellbeing score", str(a["wellbeing"]["score_avg"]) if a["wellbeing"]["score_avg"] is not None else "-", "water, breaks, breathing, mood"),
    ]

    def card_row(items):
        tb = Table([items], colWidths=[cw / 4] * 4)
        tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), hexc("#F6F7FB")), ("BOX", (0, 0), (-1, -1), .5, hexc(LINE)), ("LINEAFTER", (0, 0), (-2, -1), .5, hexc(LINE)),
                                ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return tb

    story = [Spacer(1, 4)]
    story += [card_row(cards), Spacer(1, 6), card_row(cards2), Spacer(1, 14)]
    story.append(Section("Highlights"))
    for line in a["highlights"]:
        story.append(Paragraph(f'<font color="{ACCENT}">&bull;</font>&nbsp;&nbsp;{_esc(line)}', style("hl", 10, 14.5, INK, after=2)))
    story.append(Spacer(1, 10))
    if any(x["productive"] + x["neutral"] + x["distracting"] for x in a["series"]):
        story.append(KeepTogether([Section(a["series_title"]), Stacked(a["series"]), Spacer(1, 10)]))
    if a["categories"]:
        story.append(KeepTogether([Section("Where the time went"), HBars(a["categories"], cw), Spacer(1, 10)]))
    two = []
    for title, rows in (("Top apps", a["apps"][:6]), ("Top sites", a["sites"][:6])):
        two.append([Paragraph(f"<b>{title}</b>", style("t", 10.5, 14, INK, after=3)), HBars(rows, cw / 2 - 8) if rows else Paragraph("Nothing recorded.", small)])
    if a["apps"] or a["sites"]:
        tb = Table([[two[0], two[1]]], colWidths=[cw / 2, cw / 2])
        tb.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (0, 0), 12)]))
        story += [KeepTogether([Section("Apps and sites"), tb, Spacer(1, 10)])]

    w = a["wellbeing"]
    wl = []
    if w["longest_stretch"] is not None:
        wl.append(("Longest time without a break", f"{w['longest_stretch']} min", f"your break point is about {w['due']} min"))
    wl += [("Eye rests (20-20-20)", str(w["eyes"]), ""), ("Stretches", str(w["stretch"]), ""), ("Breathing sessions", str(w["breathe"]), f"{w['mindful_min']} min" if w["mindful_min"] else ""), ("Walks", str(w["walk"]), "")]
    if w["mood_avg"] is not None:
        wl.append(("Average mood", f"{w['mood_avg']} of 5", ""))
    if w["sleep_avg"] is not None:
        wl.append(("Average sleep", f"{w['sleep_avg']} h", ""))
    rows = [[Paragraph(x[0], body), Paragraph(f"<b>{x[1]}</b>", body), Paragraph(x[2], small)] for x in wl]
    tb = Table(rows, colWidths=[cw * .45, cw * .2, cw * .35])
    tb.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), .4, hexc(LINE)), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(KeepTogether([Section("Looking after yourself"), tb, Spacer(1, 10)]))

    extra = [f"Goals reached: <b>{a['goal_wins']}</b>", f"Limits reached: <b>{a['limit_hits']}</b>"]
    if a["forest"]["level"]:
        extra.append(f"Forest stage: <b>{_esc(a['forest']['level'])}</b>")
    story.append(Paragraph("&nbsp;&nbsp;&nbsp;&nbsp;".join(extra), body))

    who = None
    if username:
        try:
            username.encode("latin-1")
            who = username
        except UnicodeEncodeError:
            who = None
    generated = datetime.now().strftime("%d %b %Y, %H:%M")

    def page(c, doc):
        c.saveState()
        c.setFillColor(hexc(ACCENT))
        c.rect(0, H - 34 * mm, W, 34 * mm, stroke=0, fill=1)
        c.setFillColor(hexc("#6C63F5"))
        c.circle(W - 14 * mm, H - 6 * mm, 26 * mm, stroke=0, fill=1)
        c.setFillColor(hexc("#FFFFFF"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(M, H - 12 * mm, "PEERSIVE")
        c.setFont("Helvetica-Bold", 22)
        c.drawString(M, H - 22 * mm, b["title"])
        c.setFont("Helvetica", 11)
        c.drawString(M, H - 29 * mm, b["label"] + ("  (so far)" if b["partial"] and kind != "daily" else ""))
        if who:
            c.setFont("Helvetica", 9)
            c.drawRightString(W - M, H - 29 * mm, f"for {who}")
        c.setStrokeColor(hexc(LINE))
        c.line(M, 14 * mm, W - M, 14 * mm)
        c.setFillColor(hexc(MUTED))
        c.setFont("Helvetica", 7.5)
        c.drawString(M, 9.5 * mm, f"Made by Peersive on {generated}. Kept on this computer; this file is not encrypted, so store it somewhere safe.")
        c.drawRightString(W - M, 9.5 * mm, f"Page {doc.page}")
        c.restoreState()

    buf = io.BytesIO()
    doc = BaseDocTemplate(buf, pagesize=A4, leftMargin=M, rightMargin=M, topMargin=34 * mm + 8, bottomMargin=20 * mm, title=f"Peersive {b['title']} {b['label']}", author="Peersive")
    doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(M, 20 * mm, cw, H - 34 * mm - 8 - 20 * mm, id="f", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=page)])
    doc.build(story)
    return buf.getvalue()


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def filename(kind: str, d: date) -> str:
    b = bounds(kind, d)
    return f"peersive-{kind}-{b['start'].isoformat()}" + ("" if kind == "daily" else f"-to-{b['end'].isoformat()}") + ".pdf"


def preview(kind: str, d: date) -> dict:
    """What the report will say, as plain data for the page (no PDF)."""
    a = aggregate(kind, d)
    b = a["bounds"]
    return {"kind": kind, "title": b["title"], "label": b["label"], "start": b["start"].isoformat(), "end": b["end"].isoformat(), "partial": b["partial"], "filename": filename(kind, d),
            "totals": a["tot"], "score": a["score"], "highlights": a["highlights"], "active_days": a["active_days"], "categories": a["categories"][:5]}
