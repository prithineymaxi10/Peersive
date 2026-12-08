"""Daily wisdom: one quote and one short story a day, chosen to suit how yesterday went."""
from __future__ import annotations

import random
from datetime import date, timedelta

from . import db

THEMES = {
    "focus": "Focus", "calm": "Calm", "rest": "Rest", "health": "Body & water",
    "growth": "Growth", "time": "Time", "nature": "Nature", "resilience": "Resilience",
}

QUOTES: list[tuple[str, str, str]] = [
    ("Let every act and word and thought be those of someone who might leave life this very moment.", "Marcus Aurelius", "focus"),
    ("The impediment to action advances action. What stands in the way becomes the way.", "Marcus Aurelius", "resilience"),
    ("We suffer more often in imagination than in reality.", "Seneca", "calm"),
    ("It is not that we have a short time to live, but that we waste a lot of it.", "Seneca", "time"),
    ("Well begun is half done.", "Greek proverb", "growth"),
    ("A journey of a thousand miles begins with a single step.", "Lao Tzu", "growth"),
    ("Nature does not hurry, yet everything is accomplished.", "Lao Tzu", "nature"),
    ("The best time to plant a tree was twenty years ago. The second best time is now.", "Proverb", "growth"),
    ("Do what you can, with what you have, where you are.", "Theodore Roosevelt", "growth"),
    ("The sun's rays do not burn until brought to a focus.", "Alexander Graham Bell", "focus"),
    ("Until we can manage time, we can manage nothing else.", "Peter Drucker", "time"),
    ("The key is not to prioritise what's on your schedule, but to schedule your priorities.", "Stephen Covey", "focus"),
    ("Lost time is never found again.", "Benjamin Franklin", "time"),
    ("It does not matter how slowly you go as long as you do not stop.", "Confucius", "resilience"),
    ("He who has a why to live can bear almost any how.", "Friedrich Nietzsche", "resilience"),
    ("We are what we repeatedly do. Excellence, then, is not an act but a habit.", "Will Durant", "growth"),
    ("Small deeds done are better than great deeds planned.", "Peter Marshall", "growth"),
    ("Energy and persistence conquer all things.", "Benjamin Franklin", "resilience"),
    ("Drop by drop is the water pot filled.", "The Dhammapada", "health"),
    ("Water is the driving force of all nature.", "Leonardo da Vinci", "health"),
    ("Nothing in the world is more yielding than water, yet nothing is better at wearing down the hard and strong.", "Lao Tzu", "resilience"),
    ("The mountains are calling and I must go.", "John Muir", "nature"),
    ("Adopt the pace of nature: her secret is patience.", "Ralph Waldo Emerson", "nature"),
    ("The creation of a thousand forests is in one acorn.", "Ralph Waldo Emerson", "nature"),
    ("Sometimes lying on the grass under trees on a summer day, listening to the murmur of water, is by no means a waste of time.", "John Lubbock", "rest"),
    ("Almost everything will work again if you unplug it for a few minutes, including you.", "Anne Lamott", "rest"),
    ("Within you there is a stillness and a sanctuary to which you can retreat at any time.", "Hermann Hesse", "calm"),
    ("People are disturbed not by things, but by the views they take of them.", "Epictetus", "calm"),
    ("No one is free who is not master of himself.", "Epictetus", "focus"),
    ("First say to yourself what you would be; then do what you have to do.", "Epictetus", "growth"),
    ("The soul becomes dyed with the colour of its thoughts.", "Marcus Aurelius", "calm"),
    ("Waste no more time arguing about what a good person should be. Be one.", "Marcus Aurelius", "growth"),
    ("While we are postponing, life speeds by.", "Seneca", "time"),
    ("Begin at once to live, and count each separate day as a separate life.", "Seneca", "time"),
    ("Success is the sum of small efforts, repeated day in and day out.", "Robert Collier", "growth"),
    ("Attention is the rarest and purest form of generosity.", "Simone Weil", "focus"),
    ("My experience is what I agree to attend to.", "William James", "focus"),
    ("To do two things at once is to do neither.", "Publilius Syrus", "focus"),
    ("The ability to simplify means to eliminate the unnecessary so that the necessary may speak.", "Hans Hofmann", "focus"),
    ("Take rest; a field that has rested gives a bountiful crop.", "Ovid", "rest"),
    ("Rest and be thankful.", "William Wordsworth", "rest"),
    ("Health is a state of complete physical, mental and social well-being, and not merely the absence of disease.", "World Health Organization", "health"),
    ("Take care of your body. It's the only place you have to live.", "Jim Rohn", "health"),
    ("I went to the woods because I wished to live deliberately.", "Henry David Thoreau", "nature"),
    ("In all things of nature there is something of the marvellous.", "Aristotle", "nature"),
    ("Great things are done by a series of small things brought together.", "Vincent van Gogh", "growth"),
    ("Genius is one percent inspiration and ninety-nine percent perspiration.", "Thomas Edison", "resilience"),
    ("The man who moves a mountain begins by carrying away small stones.", "Proverb", "growth"),
    ("Fall seven times, stand up eight.", "Japanese proverb", "resilience"),
    ("Happiness is when what you think, what you say and what you do are in harmony.", "Mahatma Gandhi", "calm"),
    ("To be calm is the highest achievement of the self.", "Zen proverb", "calm"),
    ("Breathe in deeply to bring your mind home to your body.", "Thich Nhat Hanh", "calm"),
    ("How much more grievous are the consequences of anger than the causes of it.", "Marcus Aurelius", "calm"),
    ("The earth laughs in flowers.", "Ralph Waldo Emerson", "nature"),
    ("Early to bed and early to rise makes a person healthy, wealthy and wise.", "Benjamin Franklin", "health"),
    ("A calm mind is not an empty mind. It is a mind with room to think.", "Peersive", "calm"),
    ("You don't need a new day. You need the next ten minutes, done well.", "Peersive", "focus"),
]

STORIES: list[tuple[str, str, str, str]] = [
    ("The Archer and the Crows", "focus",
     "An archer practised beside a field full of crows. Every time he drew his bow a crow cawed, and every time he turned to look, "
     "the arrow went wide. A teacher watched for a week and said nothing. On the eighth day she hung a cloth over the field. "
     "The archer hit the target ten times in a row. \"Nothing changed about you,\" she said. \"I only took away what asked for your eyes.\"",
     "Your attention goes where it is invited. Remove the invitations."),
    ("The Bee and the Meadow", "focus",
     "A young bee arrived at a meadow with ten thousand flowers and tried to visit them all in a morning. By noon she had touched every petal "
     "and carried home almost nothing. An old bee showed her: one flower, stay until it's empty, then the next. By evening her pouches were full. "
     "\"The meadow is not too big,\" the old bee said. \"You were just standing in all of it at once.\"",
     "Finish one flower before you look at the next."),
    ("The Frog and the Dry Pond", "health",
     "In a hot summer a frog noticed that her pond was a little lower each day, and each day she told herself it would rain tomorrow. "
     "She grew slow and dull and stopped hearing the other frogs. When she finally climbed out and walked to the stream, "
     "she drank for a long time. \"It was never about the big rain,\" she said later. \"I just needed to go to the stream a little, all day.\"",
     "You don't wait for a downpour. You take small sips, all day long."),
    ("The Little Jar", "health",
     "A potter's daughter set a clay jar on the windowsill and poured one cup of water into it every morning. The neighbours laughed. "
     "\"A cup will not change anything.\" By midsummer the basil in that jar was the only green thing on the whole street. "
     "The neighbours stopped laughing and started asking what she did. \"One cup,\" she said, \"every morning.\"",
     "Small and steady beats large and rare."),
    ("The Hare Who Kept Looking Back", "focus",
     "The hare was twice as fast as the tortoise, and everyone knew it, including the hare. But every rustle in the grass made him stop and look, "
     "every butterfly deserved a chase, every sound a closer listen. The tortoise heard nothing and saw only the finish line. "
     "She crossed it at dusk. The hare arrived at midnight, certain that he had been robbed.",
     "Speed is useless if it keeps getting interrupted."),
    ("The Stream and the Boulder", "resilience",
     "A boulder sat in the middle of a mountain stream and refused to move. The stream didn't argue. It went around, then over, then a little under. "
     "It did this every day for a thousand years. One spring the boulder was a smooth pebble, and the stream, as always, was on its way to the sea.",
     "Persistence doesn't have to be loud to win."),
    ("The Overflowing Teapot", "rest",
     "A busy visitor came to a tea master with questions. The master listened, then began to pour tea. The cup filled, then overflowed, "
     "and tea ran across the table onto the floor. \"Stop!\" cried the visitor. \"It's full!\" \"So are you,\" said the master. "
     "\"Come back when you have made some room.\"",
     "A full mind can't take anything in. Make room."),
    ("The Bear's Winter", "rest",
     "The young bear thought sleeping all winter was a waste of good months. The old bear only said, \"Try it.\" "
     "In spring the young bear woke thin and strong, with a head so clear that he could hear a trout turn in the river from a mile away. "
     "\"I thought I was losing the winter,\" he said. \"You were saving it,\" said the old bear.",
     "Rest isn't the opposite of progress. It's where progress is stored."),
    ("The Seed Under the Snow", "growth",
     "A seed lay in the dark under a foot of snow and felt certain she had been buried by mistake. Nothing moved. Nothing grew. "
     "But in the dark she was quietly doing the only job she had: getting ready. When the sun finally warmed the ground, "
     "she broke through in a single morning, and the whole meadow said, \"Where did that come from?\"",
     "Most of growth happens where no one is watching."),
    ("The Lighthouse Keeper's Rule", "growth",
     "Every evening a keeper lit the great lamp, though the sea had been empty for months. A visitor asked why. "
     "\"The rule is that the lamp is lit, not that a ship comes,\" he said. One stormy night the sea filled with lights, "
     "and every captain found the shore by the one lamp that had never once been late.",
     "Be the thing you do every day, not just the thing you do when it matters."),
    ("Forty Pages", "growth",
     "A man who wanted to write a book kept waiting for a free month. It never came. His neighbour wrote one page a day, before breakfast, "
     "often badly. At the end of the year she handed him a manuscript three hundred and sixty-five pages long. "
     "\"Where did you find the time?\" he asked. \"Ten minutes,\" she said, \"that I was going to spend on waiting.\"",
     "A year is just a lot of ordinary mornings."),
    ("The Fox and the Owl", "calm",
     "A fox ran everywhere, and everywhere he ran he found the rabbits already gone. At night he asked the owl what he was doing wrong. "
     "\"Sit here,\" said the owl. The fox sat. For an hour nothing moved. Then, in the moonlight, a rabbit stepped out of the grass, "
     "twenty paces away, in no hurry at all. \"You were so loud,\" the owl said gently, \"that the forest was hiding from you.\"",
     "Stillness can see what hurry scares away."),
    ("The Hummingbird's Hour", "rest",
     "A hummingbird's heart beats faster than anything in the forest, which is why she stops to sit on a branch every few minutes, "
     "wings folded, doing nothing. Other birds mocked her for the waste. But she was the only one in the valley still flying at the end of the day.",
     "The ones who last are the ones who stop on purpose."),
    ("The Koi and the Waterfall", "resilience",
     "A koi swam up a river every spring and every spring a waterfall turned him back. The other fish said it couldn't be climbed. "
     "The koi went at it again, and each time he went a little higher, and each time he learned where the water was kind to him. "
     "He did not conquer the waterfall in one leap. He just found it a little less impossible every day.",
     "Hard things get climbed in small pieces."),
    ("The Squirrel's Acorns", "time",
     "All autumn a squirrel buried a few acorns a day, and the other animals laughed at how little he did in any one afternoon. "
     "In February, with the whole forest white, they came to his door. He gave away more than they'd ever believed he could. "
     "\"It wasn't much on any one day,\" he said. \"It was just every day.\"",
     "Tiny savings, made often, become a store."),
    ("The Butterfly Who Opened Early", "growth",
     "A caterpillar peeked out of her cocoon too soon and found that her wings were still damp and small. "
     "She tried to fly anyway and fell. An older butterfly said, \"Go back in.\" She did, and when she came out the second time, "
     "the whole sky was hers. \"It wasn't that I wasn't ready to leave,\" she said. \"It's that I wasn't done becoming.\"",
     "Don't confuse hurry with progress. Let things finish."),
    ("The Wolf Who Walked Alone", "focus",
     "A grey wolf took a long way home through the hills while the rest of the pack played in the valley. They called him boring. "
     "But he was the one who knew where the water was, where the shade was, and where the snow would come first. "
     "When the winter came, the pack followed him, and nobody called him boring again.",
     "Discipline looks dull until the season it's needed."),
    ("The Borrowed Hours", "time",
     "A merchant who was always late began to \"borrow\" hours from his sleep to finish his work. At first he felt rich. "
     "Then he noticed that the hours he borrowed always came back with interest: tired mornings, slow afternoons, "
     "and the work he'd borrowed time for took longer than it used to. One day he paid back all his sleep and finished faster than ever.",
     "Time borrowed from rest is repaid with interest."),
    ("The Bridge of Planks", "growth",
     "A builder had to cross a gorge before winter, and had only enough rope to hang one plank a day. He hung one plank, then the next. "
     "The people on the other side said it was impossible. In late autumn he stepped onto the last plank and walked across. "
     "\"It looked impossible,\" he said, \"only if you counted the whole gorge instead of the next plank.\"",
     "Look only at the next plank."),
    ("The Door of the Quiet Hour", "calm",
     "In a noisy house there was a small door that opened onto a quiet room, and nobody used it because they were all too busy. "
     "One day a child opened it, sat down, and stayed ten minutes. She came out unhurried and kind, and decided what to do next in half the time. "
     "Over the years the whole household found the door, one at a time.",
     "Ten quiet minutes is not a luxury. It's a tool."),
    ("The Rabbit and the Hill", "resilience",
     "A rabbit slipped on the same steep hill four times and each time looked up at how far she'd fallen. "
     "On the fifth try she looked only at the next patch of grass, then the next, and she didn't look down at all. "
     "\"It's the same hill,\" she told the others at the top. \"I just stopped measuring what I'd lost.\"",
     "Look at the next step, not the last fall."),
]

DAILY_THEME_ROTATION = ["growth", "calm", "nature", "resilience", "time", "focus", "rest", "health"]


def _quote(i: int) -> dict:
    t, a, th = QUOTES[i]
    return {"id": i, "text": t, "author": a, "theme": th, "theme_name": THEMES[th]}


def _story(i: int) -> dict:
    title, th, text, moral = STORIES[i]
    words = len(text.split())
    return {"id": i, "title": title, "theme": th, "theme_name": THEMES[th], "text": text, "moral": moral,
            "minutes": max(1, round(words / 190)), "words": words}


def _notebook_tone(day: date) -> tuple[str, str] | None:
    """If you wrote a notebook page today or yesterday, read how it sounds (the pretrained sentiment model) and pick a theme that suits it."""
    try:
        from . import ml
        if not (ml._enabled() and ml.AVAILABLE):
            return None
        from .ml import sentiment
        since = (day - timedelta(days=1)).isoformat()
        for r in db.rows("SELECT title, body, day FROM journal_entries WHERE day>=? AND day<=? AND length(body)>20 ORDER BY updated_at DESC LIMIT 3", (since, day.isoformat())):
            text = f"{r['title']}. {r['body']}"
            tone = sentiment.read(text)
            if tone and tone["label"] != "neutral" and tone["confidence"] >= 0.55:
                when = "today" if r["day"] == day.isoformat() else "yesterday"
                return sentiment.theme_for(text, tone["label"], day), f"Chosen to go with what you wrote in your notebook {when}."
    except Exception:
        return None
    return None


def _yesterday_need(day: date) -> tuple[str, str]:
    """Pick a theme from what you wrote and how yesterday went. Returns (theme, a short reason shown to the user)."""
    wrote = _notebook_tone(day)
    if wrote:
        return wrote
    y = day - timedelta(days=1)
    a, b = y.strftime("%Y-%m-%dT00:00:00"), day.strftime("%Y-%m-%dT00:00:00")
    rows = db.rows("SELECT category, SUM(duration_sec) s FROM usage WHERE ts>=? AND ts<? GROUP BY category", (a, b))
    total = sum(int(r["s"] or 0) for r in rows)
    if total >= 30 * 60:
        dist = sum(int(r["s"] or 0) for r in rows if db.category_class(r["category"]) == "distracting")
        if dist / total >= 0.35:
            return "focus", "Yesterday had a lot of scattered time, so here is something on focus."
        goal = int(db.get_setting("daily_goal_minutes") or 480) * 60
        if total > goal:
            return "rest", "Yesterday ran long. Today's pick is about resting well."
    water = db.one("SELECT COALESCE(SUM(ml),0) s FROM water WHERE ts>=? AND ts<?", (a, b)) if _has_water() else None
    goal_ml = int(db.get_setting("hydration_goal_ml") or 2500)
    if water is not None and 0 < int(water["s"] or 0) < goal_ml * 0.6:
        return "health", "Water ran low yesterday, so today's pick is about looking after yourself."
    try:
        from . import ml
        if ml._enabled() and ml.AVAILABLE:
            from .ml import bandit
            learned = bandit.theme_for(day)
            if learned:
                return learned
    except Exception:
        pass
    th = DAILY_THEME_ROTATION[day.toordinal() % len(DAILY_THEME_ROTATION)]
    return th, "A fresh pick for today."


def _has_water() -> bool:
    return bool(db.one("SELECT name FROM sqlite_master WHERE type='table' AND name='water'"))


def _pick(kind: str, day: date, theme: str) -> int:
    pool_src = QUOTES if kind == "quote" else STORIES
    pool = [i for i, x in enumerate(pool_src) if (x[2] if kind == "quote" else x[1]) == theme] or list(range(len(pool_src)))
    rng = random.Random(f"{kind}-{day.isoformat()}")
    return rng.choice(pool)


def today(day: date | None = None) -> dict:
    day = day or date.today()
    theme, reason = _yesterday_need(day)
    qi, si = _pick("quote", day, theme), _pick("story", day, theme)
    saved = saved_ids()
    q, s = _quote(qi), _story(si)
    q["saved"], s["saved"] = qi in saved["quote"], si in saved["story"]
    seen = db.one("SELECT day FROM daily_seen WHERE day=?", (day.isoformat(),))
    return {"date": day.isoformat(), "theme": theme, "theme_name": THEMES[theme], "reason": reason, "quote": q, "story": s,
            "seen": bool(seen), "streak": streak(day), "saved_count": len(saved["quote"]) + len(saved["story"]),
            "week": week(day), "total_days": (db.one("SELECT COUNT(*) n FROM daily_seen") or {"n": 0})["n"]}


def record_feedback(kind: str, item_id: int, reward: float, only_if_new_today: bool = False) -> None:
    """Remember how you reacted to an item (1 saved, 0 skipped, 0.25 shown and ignored). Feeds the Daily taste model."""
    src = QUOTES if kind == "quote" else STORIES if kind == "story" else None
    if src is None or not (0 <= item_id < len(src)):
        return
    theme = src[item_id][2] if kind == "quote" else src[item_id][1]
    if only_if_new_today and db.one("SELECT id FROM wisdom_feedback WHERE kind=? AND item_id=? AND ts>=?", (kind, item_id, date.today().isoformat() + "T00:00:00")):
        return
    with db.conn() as c:
        c.execute("INSERT INTO wisdom_feedback(ts,kind,item_id,theme,reward) VALUES(?,?,?,?,?)", (db.now_iso(), kind, item_id, theme, reward))


def mark_seen(day: date | None = None) -> dict:
    day = day or date.today()
    try:
        t = today(day)
        record_feedback("quote", t["quote"]["id"], 0.25, True); record_feedback("story", t["story"]["id"], 0.25, True)
    except Exception:
        pass
    with db.conn() as c:
        c.execute("INSERT OR IGNORE INTO daily_seen(day,ts) VALUES(?,?)", (day.isoformat(), db.now_iso()))
    return {"streak": streak(day)}


def week(day: date) -> list[dict]:
    """The last seven days, oldest first, with whether you opened the daily each day."""
    seen = {r["day"] for r in db.rows("SELECT day FROM daily_seen WHERE day>=?", ((day - timedelta(days=6)).isoformat(),))}
    return [{"date": (day - timedelta(days=i)).isoformat(), "seen": (day - timedelta(days=i)).isoformat() in seen} for i in range(6, -1, -1)]


def streak(day: date | None = None) -> int:
    day = day or date.today()
    seen = {r["day"] for r in db.rows("SELECT day FROM daily_seen WHERE day>=?", ((day - timedelta(days=400)).isoformat(),))}
    d = day if day.isoformat() in seen else day - timedelta(days=1)
    n = 0
    while d.isoformat() in seen:
        n += 1
        d -= timedelta(days=1)
    return n


def saved_ids() -> dict:
    out = {"quote": set(), "story": set()}
    for r in db.rows("SELECT kind,item_id FROM wisdom_saved"):
        if r["kind"] in out:
            out[r["kind"]].add(int(r["item_id"]))
    return out


def set_saved(kind: str, item_id: int, saved: bool) -> bool:
    size = len(QUOTES) if kind == "quote" else len(STORIES) if kind == "story" else 0
    if not size or not (0 <= item_id < size):
        return False
    record_feedback(kind, item_id, 1.0 if saved else 0.0)
    with db.conn() as c:
        if saved:
            c.execute("INSERT OR IGNORE INTO wisdom_saved(kind,item_id,ts) VALUES(?,?,?)", (kind, item_id, db.now_iso()))
        else:
            c.execute("DELETE FROM wisdom_saved WHERE kind=? AND item_id=?", (kind, item_id))
    return True


def library(kind: str = "quote", theme: str = "", only_saved: bool = False, q: str = "") -> dict:
    saved = saved_ids()
    items = []
    n = len(QUOTES) if kind == "quote" else len(STORIES)
    for i in range(n):
        it = _quote(i) if kind == "quote" else _story(i)
        it["saved"] = i in saved[kind]
        if theme and it["theme"] != theme:
            continue
        if only_saved and not it["saved"]:
            continue
        if q:
            hay = (it["text"] + " " + it.get("author", "") + " " + it.get("title", "") + " " + it.get("moral", "")).lower()
            if q.lower() not in hay:
                continue
        if kind == "story":
            it = {**it, "text": it["text"]}
        items.append(it)
    return {"kind": kind, "items": items, "themes": THEMES, "total": n}


def random_item(kind: str, theme: str = "", exclude: int | None = None) -> dict:
    src = QUOTES if kind == "quote" else STORIES
    idx = [i for i, x in enumerate(src) if (not theme or (x[2] if kind == "quote" else x[1]) == theme) and i != exclude]
    i = random.choice(idx or list(range(len(src))))
    it = _quote(i) if kind == "quote" else _story(i)
    it["saved"] = i in saved_ids()[kind]
    return it
