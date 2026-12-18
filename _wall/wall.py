"""Builds the homepage wall: what flies past the portal door each day.

Run once a day by .github/workflows/wall-feed.yml. It reads sources.yml and
oligarchs.json, fetches a random few feeds per section, samples today's
oligarchs, pulls attributed quotes, headlines and numbers out of what it fetched,
mixes them by section quotas, and writes feed.json for the portal page.

state.json carries what has to survive between days: mention scores (for the
oligarch sampling), which feeds were used recently, what was already shown
(no repeats for 14 days), the last 7 days of items (to fill in when sources
fail), and the lists that grow on their own (watched_auto, candidates).

The day's date seeds every random choice, so a day can be rebuilt exactly.
"""
import argparse
import calendar
import copy
import datetime as dt
import html
import json
import math
import random
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import feedparser
import yaml

DECAY = 0.7            # mention scores: a story fades over about a week
SPEAKER_DECAY = 0.8    # how fast a frequent speaker's count fades
SPEAKER_PROMOTE = 3.0  # decayed count at which a speaker joins watched_auto
WATCH_EXPIRY_DAYS = 30
SEEN_DAYS = 14
POOL_DAYS = 7
MIN_ITEMS = 20
QUOTE_WORDS = (2, 15)


# ---------- text ----------

def clean(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


def split_outlet(title, default=None):
    """Google News titles end with " - Outlet"; other feeds carry the outlet in the feed itself."""
    title = clean(title)
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        if 0 < len(tail) <= 40:
            return head.strip(), tail.strip()
    return title, default


QUOTE_RE = re.compile(r"\u201c([^\u201d]{3,200})\u201d|\"([^\"]{3,200})\"|\u2018([^\u2019]{3,200})\u2019(?!\w)")


def _speaker(text, start, people):
    """The known person named closest before the quote, else anywhere in the text."""
    best, best_pos = None, -1
    for name in people:
        for m in re.finditer(r"\b" + re.escape(name) + r"\b", text):
            if m.start() < start and m.start() > best_pos:
                best, best_pos = name, m.start()
    if best:
        return best
    for name in people:
        if re.search(r"\b" + re.escape(name) + r"\b", text):
            return name
    return None


def extract_quotes(title, summary, outlet, people):
    """Quotes in quotation marks, 2-15 words, credited to a known person or else the outlet.
    Returns [SPEAKER, quote, context]."""
    out = []
    for text, from_title in ((title, True), (clean(summary), False)):
        for m in QUOTE_RE.finditer(text):
            q = next(g for g in m.groups() if g).strip().rstrip(",")
            n = len(q.split())
            if not QUOTE_WORDS[0] <= n <= QUOTE_WORDS[1]:
                continue
            who = _speaker(text, m.start(), people)
            if from_title:
                ctx = text.replace(m.group(0), "\u2026").strip()
                if who and ctx.startswith(who):
                    ctx = ctx[len(who):].lstrip(" :,-\u2013\u2014")
                if ctx.strip(" \u2026.:") == "":
                    ctx = title
            else:
                ctx = title
            out.append([(who or outlet or "").upper(), q, ctx])
    return out


def speaker_quotes(speaker, text):
    """For feeds that are one person's own words (Truth Social): each sentence of 3-20 words is a quote."""
    out = []
    for s in re.split(r"(?<=[.!?])\s+", clean(text)):
        if 3 <= len(s.split()) <= 20:
            out.append([speaker.upper(), s.strip(), ""])
    return out


NUM_RE = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:trillion|billion|million|tn|bn)\b|[TBMK]\b)?"
    r"|\b\d+(?:\.\d+)?\s?%"
    r"|\b\d{1,3}(?:,\d{3})+\b"
)


def extract_numbers(title):
    """Money, percentages and comma-grouped counts. Bare years and dates are left out."""
    return [[m.group(0).strip(), title] for m in NUM_RE.finditer(title)]


def fmt_date(t, fallback):
    if not t:
        return fallback
    return f"{calendar.month_abbr[t.tm_mon]} {t.tm_mday}, {t.tm_year}"


# ---------- oligarch sampling ----------

def weights(olig, scores):
    about = olig["_about"]
    tw, mult = about["sampling_weight"], about.get("multipliers", {})
    return {p["name"]: tw[str(p["tier"])] * (mult.get("ai", 1) if p.get("ai") else 1)
            * (1 + math.log1p(scores.get(p["name"], 0))) for p in olig["people"]}


def draw(rng, w, tier1, k, reserved):
    """k people, the first `reserved` from tier 1, all weighted, no repeats."""
    pick, pool = [], list(w)
    for i in range(min(k, len(pool))):
        cand = [n for n in pool if i >= reserved or n in tier1] or pool
        n = rng.choices(cand, [w[c] for c in cand])[0]
        pick.append(n)
        pool.remove(n)
    return pick


def update_scores(scores, counts, decay=DECAY):
    out = {n: s * decay for n, s in scores.items()}
    for n, c in counts.items():
        out[n] = out.get(n, 0) + c
    return {n: s for n, s in out.items() if s > 0.01}


def count_mentions(titles, olig):
    pats = {p["name"]: re.compile(r"\b(?:" + "|".join(map(re.escape, p["match"])) + r")\b") for p in olig["people"]}
    counts = {}
    for t in titles:
        for n, pat in pats.items():
            if pat.search(t):
                counts[n] = counts.get(n, 0) + 1
    return counts


# ---------- lists that grow ----------

NAME = r"([A-Z][a-z]+ [A-Z][a-z]+)"


def _known_terms(olig):
    return [t for p in olig["people"] for t in [p["name"], *p["match"]]]


def find_candidates(titles, olig):
    known = _known_terms(olig)
    out = []
    for t in titles:
        for m in re.finditer(r"(?:[Bb]illionaire|[Cc]o-?[Ff]ounder|CEO|[Ff]ounder)\s+" + NAME, t):
            n = m.group(1)
            if not any(k in n or n in k for k in known) and n not in out:
                out.append(n)
    return out


SPEAK_RE = re.compile(NAME + r"\s+(?:says|said|warns|claims|calls|slams|blasts|tells|urges|argues|admits)\b")


def grow_watched(state, titles, known, today):
    """People quoted often in headlines join the watched list on their own, and drop off after 30 quiet days."""
    sp = {n: s * SPEAKER_DECAY for n, s in state.get("speakers", {}).items() if s * SPEAKER_DECAY > 0.05}
    auto = dict(state.get("watched_auto", {}))
    for t in titles:
        for m in SPEAK_RE.finditer(t):
            n = m.group(1)
            sp[n] = sp.get(n, 0) + 1
            if n in auto:
                auto[n] = today
    for n, s in sp.items():
        if s >= SPEAKER_PROMOTE and n not in known:
            auto[n] = today
    cutoff = (dt.date.fromisoformat(today) - dt.timedelta(days=WATCH_EXPIRY_DAYS)).isoformat()
    auto = {n: d for n, d in auto.items() if d >= cutoff}
    state["speakers"], state["watched_auto"] = sp, auto
    return sorted(auto)


# ---------- fetching ----------

def gnews_url(q):
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": f"{q} when:7d", "hl": "en-US", "gl": "US", "ceid": "US:en"})


def feed_key(f):
    return f.get("url") or "gnews:" + f["gnews"]


def http_fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "chaytanc.github.io wall-feed (+https://chaytanc.github.io)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def read_feed(f, fetch, today_label):
    """Fetch one source and turn its entries into (title, summary, outlet, date)."""
    url = f.get("url") or gnews_url(f["gnews"])
    parsed = feedparser.parse(fetch(url))
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"unreadable feed: {parsed.bozo_exception}")
    default = f.get("name") or clean(parsed.feed.get("title", "")) or None
    out = []
    for e in parsed.entries[:40]:
        title, outlet = split_outlet(e.get("title", ""), default)
        if not title:
            continue
        date = fmt_date(e.get("published_parsed") or e.get("updated_parsed"), today_label)
        out.append((title, e.get("summary", ""), outlet or default or "", date))
    return out


def wildcards(cfg, rng, fetch, today_label, failed, fresh=lambda r: True):
    """Headlines from outside the list on purpose: GDELT for a random country, else a random Google News edition."""
    n = cfg.get("count", 0)
    if not n:
        return []
    cc = rng.choice(cfg["gdelt_countries"])
    try:
        url = ("https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode(
            {"query": f"sourcecountry:{cc}", "mode": "artlist", "format": "json", "maxrecords": 50, "timespan": "1d", "sort": "hybridrel"}))
        arts = json.loads(fetch(url)).get("articles", [])
        rows = []
        for a in arts:
            d = a.get("seendate", "")
            date = f"{calendar.month_abbr[int(d[4:6])]} {int(d[6:8])}, {d[:4]}" if len(d) >= 8 else today_label
            rows.append([a.get("domain", "GDELT"), clean(a.get("title", "")), date])
        rows = [r for r in rows if r[1] and fresh(r)]
        if rows:
            return rng.sample(rows, min(n, len(rows)))
    except Exception:
        failed.append(f"gdelt:{cc}")
    ed = rng.choice(cfg["gnews_editions"])
    try:
        rows = [[o, t, d] for t, _, o, d in read_feed({"url": f"https://news.google.com/rss?hl=en-{ed}&gl={ed}&ceid={ed}:en"}, fetch, today_label)]
        rows = [r for r in rows if fresh(r)]
        if rows:
            return rng.sample(rows, min(n, len(rows)))
    except Exception:
        failed.append(f"gnews-edition:{ed}")
    return []


# ---------- the daily build ----------

def _pick_feeds(feeds, k, used, today, rng):
    """A random k feeds, less likely the more they were used this past week."""
    week = (dt.date.fromisoformat(today) - dt.timedelta(days=7)).isoformat()
    pool, pick = list(feeds), []
    for _ in range(min(k, len(pool))):
        w = [1 / (1 + sum(1 for d in used.get(feed_key(f), []) if d >= week)) for f in pool]
        f = rng.choices(pool, w)[0]
        pick.append(f)
        pool.remove(f)
    return pick


def build(today, sources, olig, state, fetch):
    rng = random.Random(today)
    st = copy.deepcopy(state or {})
    today_d = dt.date.fromisoformat(today)
    today_label = f"{calendar.month_abbr[today_d.month]} {today_d.day}, {today_d.year}"
    used, failed = st.get("used", {}), []

    # who is drawn today
    w = weights(olig, st.get("scores", {}))
    tier1 = [p["name"] for p in olig["people"] if p["tier"] == 1]
    ocfg = sources["oligarchs"]
    drawn = draw(rng, w, tier1, ocfg.get("draw", 6), olig["_about"].get("reserved_tier1_slots", 0))

    # whose words count as quotes
    people = list(sources.get("watched_people", [])) + sorted(st.get("watched_auto", {})) + [p["name"] for p in olig["people"]]

    sections = {k: dict(v) for k, v in sources["sections"].items()}
    plan = {k: _pick_feeds(v["feeds"], sources.get("fetch_per_section", 4), used, today, rng) for k, v in sections.items()}
    sections["oligarchs"] = ocfg
    plan["oligarchs"] = [{"gnews": f'"{n}"'} for n in drawn]

    found = {k: {"quotes": [], "headlines": [], "numbers": []} for k in plan}
    titles = []
    for sec, feeds in plan.items():
        for f in feeds:
            used.setdefault(feed_key(f), []).append(today)
            try:
                entries = read_feed(f, fetch, today_label)
            except Exception:
                failed.append(f.get("name") or feed_key(f))
                continue
            for title, summary, outlet, date in entries:
                titles.append(title)
                found[sec]["headlines"].append([outlet, title, date])
                qs = speaker_quotes(f["speaker"], summary) if f.get("speaker") else extract_quotes(title, summary, outlet, people)
                for spk, q, ctx in qs:
                    found[sec]["quotes"].append([spk, q, date, ctx or title])
                for val, label in extract_numbers(title):
                    found[sec]["numbers"].append([val, f"{outlet}", date, label])

    # nothing shown in the last 14 days comes back
    seen = st.get("seen", {})
    cutoff = (today_d - dt.timedelta(days=SEEN_DAYS)).isoformat()
    seen = {k: d for k, d in seen.items() if d >= cutoff}

    def key(kind, item):
        return kind + "|" + (item[1] if kind != "numbers" else item[0] + item[3]).lower()

    feed = {"fetched": today, "drawn": drawn, "quotes": [], "headlines": [], "numbers": []}
    for sec, kinds in found.items():
        quota = sections[sec]["quota"]
        for kind, items in kinds.items():
            fresh, keys = [], set()
            for it in items:
                k = key(kind, it)
                if (k in seen and seen[k] != today) or k in keys:
                    continue
                keys.add(k)
                fresh.append(it)
            chosen = rng.sample(fresh, min(quota.get(kind, 0), len(fresh)))
            feed[kind] += chosen

    feed["headlines"] += wildcards(sources.get("wildcards", {}), rng, fetch, today_label, failed,
                                   fresh=lambda r: seen.get(key("headlines", r), today) == today)

    # when sources fail, the last week's items fill the wall back up
    pool = [p for p in st.get("pool", []) if p["date"] >= (today_d - dt.timedelta(days=POOL_DAYS)).isoformat()]
    total = sum(len(feed[k]) for k in ("quotes", "headlines", "numbers"))
    if failed and total < MIN_ITEMS and pool:
        extra = rng.sample(pool, min(len(pool), MIN_ITEMS - total))
        for p in extra:
            if p["item"] not in feed[p["kind"]]:
                feed[p["kind"]].append(p["item"])

    for kind in ("quotes", "headlines", "numbers"):
        for it in feed[kind]:
            seen.setdefault(key(kind, it), today)
            pool.append({"date": today, "kind": kind, "item": it})
    # keep the pool unique and bounded
    uniq, pool_out = set(), []
    for p in reversed(pool):
        k = key(p["kind"], p["item"])
        if k not in uniq:
            uniq.add(k)
            pool_out.append(p)
    pool_out = list(reversed(pool_out))[-600:]

    cands = dict(st.get("candidates", {}))
    for n in find_candidates(titles, olig):
        cands.setdefault(n, today)

    st.update({
        "scores": update_scores(st.get("scores", {}), count_mentions(titles, olig)),
        "used": {k: [d for d in v if d >= (today_d - dt.timedelta(days=7)).isoformat()] for k, v in used.items()},
        "seen": seen, "pool": pool_out, "candidates": cands, "failed": failed, "last_run": today,
    })
    grow_watched(st, titles, set(people), today)
    feed["failed"] = failed
    return feed, st


def main(argv=None):
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", default=dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date().isoformat())
    ap.add_argument("--sources", default=here / "sources.yml")
    ap.add_argument("--oligarchs", default=here / "oligarchs.json")
    ap.add_argument("--state", required=True, help="state.json (read and rewritten)")
    ap.add_argument("--out", required=True, help="feed.json to write")
    a = ap.parse_args(argv)
    sources = yaml.safe_load(Path(a.sources).read_text())
    olig = json.loads(Path(a.oligarchs).read_text())
    sp = Path(a.state)
    state = json.loads(sp.read_text()) if sp.exists() else {}
    feed, state = build(a.date, sources, olig, state, http_fetch)
    Path(a.out).write_text(json.dumps(feed, ensure_ascii=False, indent=1))
    sp.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    n = {k: len(feed[k]) for k in ("quotes", "headlines", "numbers")}
    print(f"{a.date}: {n}, drawn {feed['drawn']}, failed {feed['failed']}")
    if sum(n.values()) == 0:
        sys.exit("no items at all; keeping yesterday's feed")


if __name__ == "__main__":
    main()
