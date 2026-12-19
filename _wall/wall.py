"""Builds the homepage wall: what flies past the portal door each day.

Run once a day by .github/workflows/wall-feed.yml. It reads sources.yml and
oligarchs.json, fetches a random few feeds per section, samples today's
oligarchs, pulls attributed quotes, headlines and numbers out of what it fetched,
mixes them by section quotas, and writes feed.json for the portal page.

state.json carries what has to survive between days: mention scores (for the
oligarch sampling), which feeds were used recently, what was already shown
(no repeats for 14 days), the last 7 days of items (to fill in when sources
fail), and the lists that grow on their own (watched_auto, candidates).

The job also tunes itself (autotune in sources.yml): it down-weights an outlet
that floods the wall, broadens a section that keeps coming up short, switches
off a source that keeps failing, follows terms that suddenly spike in the news
for a week, widens its reach when repeats climb, and adds a new name to the
oligarch list once several outlets cover them. Every change is logged in
state.json and summed up in a weekly GitHub issue.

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
SAME_STORY = 0.6     # share of shared words at which two headlines are the same story
METRIC_DAYS = 30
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


SMALL = {"a", "an", "and", "of", "the", "to", "in", "on", "for", "or", "at", "by"}
LEAD_RE = re.compile(r"^([A-Z][\w.'\-]+(?: [A-Z][\w.'\-]+){1,2})(?=:|\s+(?:says|said|argues|tells|warns|claims|calls|admits|reacts|slams)\b)")


def name_like(q):
    """A short span in title case ('Sexual Urges', 'AI Czar', 'Tax the Rich') is a name or a slogan, not a quote."""
    words = q.split()
    return len(words) <= 4 and not re.search(r"[.!?,]", q) and all(w[0].isupper() or w.lower() in SMALL for w in words if w)


def extract_quotes(title, summary, outlet, people):
    """Quotes in quotation marks, 2-15 words, credited to a known person or else the outlet.
    Returns [SPEAKER, quote, context]."""
    out = []
    for text, from_title in ((title, True), (clean(summary), False)):
        for m in QUOTE_RE.finditer(text):
            q = next(g for g in m.groups() if g).strip().rstrip(",")
            n = len(q.split())
            if not QUOTE_WORDS[0] <= n <= QUOTE_WORDS[1] or name_like(q):
                continue
            who = _speaker(text, m.start(), people)
            if not who and from_title:
                lead = LEAD_RE.match(text)
                if lead and lead.end() <= m.start():
                    who = lead.group(1)
            if from_title:
                ctx = text.replace(m.group(0), "\u2026").strip()
                if who and ctx.startswith(who):
                    ctx = ctx[len(who):].lstrip(" :,-\u2013\u2014")
                if ctx.startswith("\u2026") and len(ctx) > 3:
                    ctx = ctx.lstrip("\u2026 :,-\u2013\u2014")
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
    known = _known_terms(olig) + olig["_about"].get("exclude", [])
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


# ---------- same story ----------

STOP = set("""a an and are as at be been but by for from has have he her his how in into is it its new no not of on or
our out over says said she so than that the their them they this to up was we were what when who why will with you your
after amid about more most just could would should may can after before again""".split())


def tokens(text):
    return sorted({w for w in re.findall(r"[a-z0-9$%]+", text.lower()) if len(w) >= 3 and w not in STOP})


def same_story(a, b):
    """Two headlines that share most of their words are the same story from different outlets."""
    a, b = set(a), set(b)
    if len(a) < 3 or len(b) < 3:
        return a == b
    return len(a & b) / len(a | b) >= SAME_STORY


# ---------- fetching ----------

def gnews_url(q):
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": f"{q} when:7d", "hl": "en-US", "gl": "US", "ceid": "US:en"})


def feed_url(f):
    if f.get("url"):
        return f["url"]
    if f.get("reddit"):
        return f"https://www.reddit.com/r/{f['reddit']}/.rss"
    if f.get("bsky"):
        return f"https://bsky.app/profile/{f['bsky']}/rss"
    return gnews_url(f["gnews"])


def feed_name(f):
    return f.get("name") or (f"r/{f['reddit']}" if f.get("reddit") else f"@{f['bsky']}" if f.get("bsky") else None)


def feed_key(f):
    for k in ("url", "reddit", "bsky", "gnews"):
        if f.get(k):
            return f"{k}:{f[k]}" if k != "url" else f[k]
    return repr(f)


def _why():
    """A short reason for the exception being handled, for the failed-sources list."""
    e = sys.exc_info()[1]
    return f"{type(e).__name__}: {str(e)[:60]}" if e else "unknown"


GDELT_GAP = 6.0   # seconds between GDELT requests; it throttles rapid ones
_gdelt_last = [0.0]


GDELT_RETRY = 30.0   # seconds to wait before the one retry after a 429


def gdelt_get(fetch, url):
    """GDELT throttles busy shared servers (GitHub's included): space requests out, and retry a 429 once."""
    import time
    for attempt in (0, 1):
        wait = _gdelt_last[0] + GDELT_GAP - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            return fetch(url)
        except Exception as e:
            if attempt == 0 and "429" in str(e):
                time.sleep(GDELT_RETRY)
                continue
            raise
        finally:
            _gdelt_last[0] = time.monotonic()


def http_fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "chaytanc.github.io wall-feed (+https://chaytanc.github.io)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def read_feed(f, fetch, today_label):
    """Fetch one source and turn its entries into (title, summary, outlet, date)."""
    parsed = feedparser.parse(fetch(feed_url(f)))
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"unreadable feed: {parsed.bozo_exception}")
    default = feed_name(f) or clean(parsed.feed.get("title", "")) or None
    out = []
    for e in parsed.entries[:40]:
        title, outlet = split_outlet(e.get("title", ""), default)
        if not title:
            continue
        date = fmt_date(e.get("published_parsed") or e.get("updated_parsed"), today_label)
        out.append((title, e.get("summary", ""), outlet or default or "", date))
    return out


def wildcards(cfg, n, rng, fetch, today_label, failed, fresh=lambda r: True):
    """Headlines from outside the list on purpose: GDELT for a random country or theme,
    else a random Google News country edition."""
    if not n:
        return []
    opts = [f"sourcecountry:{c}" for c in cfg.get("gdelt_countries", [])] + [f"theme:{t}" for t in cfg.get("gdelt_themes", [])]
    got = []
    if opts:
        q = rng.choice(opts)
        try:
            url = ("https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode(
                {"query": q, "mode": "artlist", "format": "json", "maxrecords": 75, "timespan": "1d", "sort": "hybridrel"}))
            rows = []
            for a in json.loads(gdelt_get(fetch, url)).get("articles", []):
                d = a.get("seendate", "")
                date = f"{calendar.month_abbr[int(d[4:6])]} {int(d[6:8])}, {d[:4]}" if len(d) >= 8 else today_label
                rows.append([a.get("domain", "GDELT"), clean(a.get("title", "")), date])
            rows = [r for r in rows if r[1] and fresh(r)]
            got = rng.sample(rows, min(n, len(rows)))
        except Exception:
            failed.append(f"gdelt:{q} ({_why()})")
    if len(got) < n and cfg.get("gnews_editions"):
        ed = rng.choice(cfg["gnews_editions"])
        try:
            rows = [[o, t, d] for t, _, o, d in read_feed({"url": f"https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-{ed}&gl={ed}&ceid={ed}:en"}, fetch, today_label)]
            rows = [r for r in rows if fresh(r) and r not in got]
            got += rng.sample(rows, min(n - len(got), len(rows)))
        except Exception:
            failed.append(f"gnews-edition:{ed} ({_why()})")
    return got


# ---------- trending terms ----------

TERM_STOP = set("""January February March April May June July August September October November December Monday Tuesday
Wednesday Thursday Friday Saturday Sunday Trump Biden Says Said News Report Reports First After Amid Over This That What
Here With From Will Could Would Inside Video Live Update Breaking Analysis Opinion Watch""".split())


def title_terms(title):
    """Capitalised words past the first one: names and places, not sentence starts."""
    words = re.findall(r"\b[A-Z][a-zA-Z\-]{3,}\b", title)
    first = re.match(r"\W*([A-Za-z\-]+)", title)
    first = first.group(1) if first else ""
    return sorted({w for w in words if w != first and w not in TERM_STOP})


# ---------- balance across people ----------

def people_in(kind, item, people):
    """Who an item is by or about: a quote's speaker, plus anyone named in its text."""
    text = " ".join(str(x) for x in item[:4] if isinstance(x, str))
    names = [n for n in people if re.search(r"\b" + re.escape(n) + r"\b", text, re.I)]
    if kind == "quotes" and item[0].title() in {n.title() for n in people}:
        names.append(item[0].title())
    return sorted({n.title() for n in names})


# ---------- the news tab: what everyone else is covering ----------

def read_trends(body):
    """Google Trends 'Trending now' RSS: each trending search with the headlines Google links to it."""
    text = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
    out = []
    for item in re.findall(r"<item>(.*?)</item>", text, re.S):
        t = re.search(r"<title>(.*?)</title>", item, re.S)
        if not t:
            continue
        heads = [clean(h) for h in re.findall(r"<ht:news_item_title>(.*?)</ht:news_item_title>", item, re.S)]
        out.append((clean(re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1))), heads))
    return out


def news_tab(cfg, fetch, today_label, failed):
    """Terms from Google News's own sections and searches, English-language outlets in chosen countries
    (via GDELT), and Google Trends, each with the headlines around it.
    Returns (term_groups, titles): term_groups is [(term, [headlines])]."""
    groups, titles = [], []
    for topic in cfg.get("gnews_sections", []):
        url = ("https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en" if topic == "TOP" else
               f"https://news.google.com/rss/headlines/section/topic/{topic}?hl=en-US&gl=US&ceid=US:en")
        try:
            for title, _, _, _ in read_feed({"url": url}, fetch, today_label):
                titles.append(title)
                for term in title_terms(title):
                    groups.append((term, [title]))
        except Exception:
            failed.append(f"news-tab:{topic} ({_why()})")
    for q in cfg.get("gnews_queries", []):
        try:
            for title, _, _, _ in read_feed({"gnews": q}, fetch, today_label):
                titles.append(title)
                for term in title_terms(title):
                    groups.append((term, [title]))
        except Exception:
            failed.append(f"news-tab:{q} ({_why()})")
    for country in cfg.get("gdelt_countries", []):
        # English-language outlets based in that country (GDELT returns original-language titles otherwise)
        try:
            url = ("https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode(
                {"query": f"sourcecountry:{country} sourcelang:english", "mode": "artlist", "format": "json",
                 "maxrecords": 75, "timespan": "1d", "sort": "hybridrel"}))
            for a in json.loads(gdelt_get(fetch, url)).get("articles", []):
                title = clean(a.get("title", ""))
                if title:
                    titles.append(title)
                    for term in title_terms(title):
                        groups.append((term, [title]))
        except Exception:
            failed.append(f"news-tab:gdelt:{country} ({_why()})")
    for geo in cfg.get("trends_geos", []):
        try:
            for term, heads in read_trends(fetch(f"https://trends.google.com/trending/rss?geo={geo}")):
                titles += heads
                groups.append((term, heads))
        except Exception:
            failed.append(f"trends:{geo} ({_why()})")
    return groups, titles


VOCAB_DECAY = 0.9


def update_vocab(vocab, section_titles):
    """Each section's vocabulary: the words that keep showing up in its headlines, fading slowly."""
    out = {}
    for sec in set(vocab) | set(section_titles):
        v = {w: c * VOCAB_DECAY for w, c in vocab.get(sec, {}).items() if c * VOCAB_DECAY > 0.2}
        for t in section_titles.get(sec, []):
            for w in tokens(t):
                if not w.isdigit():
                    v[w] = v.get(w, 0) + 1
        out[sec] = dict(sorted(v.items(), key=lambda x: -x[1])[:200])
    return out


def match_section(heads, vocab, min_shared=2):
    """Which section a news-tab term belongs to: the one whose top words its headlines share most."""
    words = set(tokens(" ".join(heads)))
    best, best_score = None, 0.0
    for sec, v in vocab.items():
        top = dict(sorted(v.items(), key=lambda x: -x[1])[:60])
        shared = words & set(top)
        if len(shared) >= min_shared:
            score = sum(top[w] for w in shared)
            if score > best_score:
                best, best_score = sec, score
    return best, best_score


# ---------- the daily build ----------

def _days_ago(today, n):
    return (dt.date.fromisoformat(today) - dt.timedelta(days=n)).isoformat()


def _pick_feeds(feeds, k, used, today, rng):
    """A random k feeds, less likely the more they were used this past week."""
    week = _days_ago(today, 7)
    pool, pick = list(feeds), []
    for _ in range(min(k, len(pool))):
        w = [1 / (1 + sum(1 for d in used.get(feed_key(f), []) if d >= week)) for f in pool]
        f = rng.choices(pool, w)[0]
        pick.append(f)
        pool.remove(f)
    return pick


def _wsample(rng, items, k, w):
    """k items without replacement, weighted."""
    items, w, out = list(items), list(w), []
    for _ in range(min(k, len(items))):
        i = rng.choices(range(len(items)), w)[0]
        out.append(items.pop(i))
        w.pop(i)
    return out


def inclusion(w, tier1, k, reserved, rng, sims):
    """Each person's chance of being drawn on a day, by simulation."""
    hits = {n: 0 for n in w}
    for _ in range(sims):
        for n in draw(rng, w, tier1, k, reserved):
            hits[n] += 1
    return {n: c / sims for n, c in hits.items()}


def build(today, sources, olig, state, fetch, sims=1000):
    rng = random.Random(today)
    st = copy.deepcopy(state or {})
    tune = sources.get("autotune", {})
    today_d = dt.date.fromisoformat(today)
    today_label = f"{calendar.month_abbr[today_d.month]} {today_d.day}, {today_d.year}"
    used, failed, changes = st.get("used", {}), [], []
    fails = dict(st.get("fails", {}))
    disabled = {k for k, v in fails.items() if v >= tune.get("fail_disable", 5)}
    boost = dict(st.get("boost", {"fetch": 0, "wildcards": 0}))
    auto_q = {s: [q for q in qs if q["until"] >= today] for s, qs in st.get("auto_queries", {}).items()}
    penalty = dict(st.get("outlet_penalty", {}))
    ppen = dict(st.get("person_penalty", {}))
    person_cap = tune.get("person_daily_max", 2)
    per_person = {}

    # who is drawn today (the list plus anyone the job promoted)
    olig = copy.deepcopy(olig)
    for a in st.get("auto_oligarchs", []):
        if all(p["name"] != a["name"] for p in olig["people"]):
            olig["people"].append({"name": a["name"], "tier": 4, "ai": False, "match": [a["name"]], "auto": a["since"]})
    w = weights(olig, st.get("scores", {}))
    tier1 = [p["name"] for p in olig["people"] if p["tier"] == 1]
    ocfg = sources["oligarchs"]
    k_draw, reserved = ocfg.get("draw", 6), olig["_about"].get("reserved_tier1_slots", 0)
    drawn = draw(rng, w, tier1, k_draw, reserved)
    p_incl = inclusion(w, tier1, k_draw, reserved, random.Random(today + "/sim"), sims)

    # whose words count as quotes
    people = list(sources.get("watched_people", [])) + sorted(st.get("watched_auto", {})) + [p["name"] for p in olig["people"]]

    # what to fetch: a random few per section, plus the job's own added searches
    sections = {k: dict(v) for k, v in sources["sections"].items()}
    per = sources.get("fetch_per_section", 4) + boost.get("fetch", 0)
    plan = {}
    for sname, sec in sections.items():
        feeds = [f for f in sec["feeds"] if feed_key(f) not in disabled]
        plan[sname] = _pick_feeds(feeds, per, used, today, rng) + [{"gnews": q["q"]} for q in auto_q.get(sname, [])]
    sections["oligarchs"] = ocfg
    plan["oligarchs"] = [{"gnews": f'"{n}"'} for n in drawn]
    trend_cfg = tune.get("trending", {})
    if auto_q.get("trending"):
        sections["trending"] = {"label": "trending", "quota": trend_cfg.get("quota", {"quotes": 2, "headlines": 3, "numbers": 1})}
        plan["trending"] = [{"gnews": q["q"]} for q in auto_q["trending"]]

    found = {k: [] for k in plan}   # (kind, item, outlet)
    titles, cand_hits, sec_titles = [], [], {}
    for sec, feeds in plan.items():
        for f in feeds:
            fk = feed_key(f)
            used.setdefault(fk, []).append(today)
            try:
                entries = read_feed(f, fetch, today_label)
                fails[fk] = 0
            except Exception:
                failed.append(f"{feed_name(f) or fk} ({_why()})")
                fails[fk] = fails.get(fk, 0) + 1
                if fails[fk] == tune.get("fail_disable", 5):
                    changes.append(f"switched off {feed_name(f) or fk} after {fails[fk]} failed runs")
                continue
            for title, summary, outlet, date in entries:
                titles.append(title)
                sec_titles.setdefault(sec, []).append(title)
                for n in find_candidates([title], olig):
                    cand_hits.append((n, outlet))
                found[sec].append(("headlines", [outlet, title, date], outlet))
                qs = speaker_quotes(f["speaker"], summary) if f.get("speaker") else extract_quotes(title, summary, outlet, people)
                for spk, q, ctx in qs:
                    found[sec].append(("quotes", [spk, q, date, ctx or title], outlet))
                for val, label in extract_numbers(title):
                    found[sec].append(("numbers", [val, outlet, date, label], outlet))

    nt_groups, nt_titles = news_tab(tune.get("news_tab", {}), fetch, today_label, failed)

    # no repeats: exact text, and the same story from another outlet, for 14 days
    seen = {k: d for k, d in st.get("seen", {}).items() if d >= _days_ago(today, SEEN_DAYS)}
    seen_tok = [s for s in st.get("seen_tok", []) if s[0] >= _days_ago(today, SEEN_DAYS) and s[0] != today]

    def key(kind, item):
        return kind + "|" + (item[1] if kind != "numbers" else item[0] + item[3]).lower()

    def story(kind, item):
        return tokens(item[1] if kind != "numbers" else item[3])

    considered = dropped = 0
    chosen = {"quotes": [], "headlines": [], "numbers": []}   # (item, outlet, section)
    for sec, rows in found.items():
        quota = sections[sec]["quota"]
        for kind in ("quotes", "headlines", "numbers"):
            fresh, today_tok = [], []
            for k2, it, outlet in rows:
                if k2 != kind:
                    continue
                considered += 1
                tk = story(kind, it)
                if (key(kind, it) in seen and seen[key(kind, it)] != today) \
                        or any(s[1] == kind and same_story(tk, s[2]) for s in seen_tok) \
                        or any(same_story(tk, t) for t in today_tok):
                    dropped += 1
                    continue
                today_tok.append(tk)
                fresh.append((it, outlet))
            # weighted by outlet and person balance; nobody on more than person_cap items a day
            cand = [(it, o, people_in(kind, it, people)) for it, o in fresh]
            wts = [penalty.get(o, 1.0) * math.prod(ppen.get(n, 1.0) for n in ps) for _, o, ps in cand]
            need = quota.get(kind, 0)
            while need and cand:
                i = rng.choices(range(len(cand)), wts)[0]
                it, o, ps = cand.pop(i)
                wts.pop(i)
                if any(per_person.get(n, 0) >= person_cap for n in ps):
                    continue
                for n in ps:
                    per_person[n] = per_person.get(n, 0) + 1
                chosen[kind].append((it, o, sec))
                need -= 1

    n_wild = sources.get("wildcards", {}).get("count", 0) + boost.get("wildcards", 0)
    taken = [story("headlines", it) for it, _, _ in chosen["headlines"]]
    wild = wildcards(sources.get("wildcards", {}), n_wild, rng, fetch, today_label, failed,
                     fresh=lambda r: seen.get(key("headlines", r), today) == today and
                     not any(same_story(tokens(r[1]), s[2]) for s in seen_tok) and
                     not any(same_story(tokens(r[1]), t) for t in taken))
    chosen["headlines"] += [(r, r[0], "wildcard") for r in wild]

    # the week's pool: today's picks plus the last 6 days', newest first
    pool = [p for p in st.get("pool", []) if p["date"] >= _days_ago(today, POOL_DAYS - 1) and p["date"] != today]
    for kind in ("quotes", "headlines", "numbers"):
        for it, o, sec in chosen[kind]:
            pool.append({"date": today, "kind": kind, "item": it, "outlet": o, "section": sec,
                         "people": people_in(kind, it, people)})
            seen.setdefault(key(kind, it), today)
            seen_tok.append([today, kind, story(kind, it)])
    uniq, pool_out = set(), []
    for p in sorted(pool, key=lambda p: p["date"], reverse=True):
        k3 = key(p["kind"], p["item"])
        if k3 not in uniq:
            uniq.add(k3)
            pool_out.append(p)
    pool_out = pool_out[:800]

    feed = {"fetched": today, "drawn": drawn, "quotes": [], "headlines": [], "numbers": [], "failed": failed}
    for p in pool_out:
        age = (today_d - dt.date.fromisoformat(p["date"])).days
        feed[p["kind"]].append(list(p["item"]) + [age])

    # ---------- what the job learns from today ----------
    week = [p for p in pool_out if p["date"] >= _days_ago(today, 6)]
    outlets = {}
    for p in week:
        outlets[p.get("outlet") or "?"] = outlets.get(p.get("outlet") or "?", 0) + 1
    total = sum(outlets.values()) or 1
    shares = {o: c / total for o, c in outlets.items()}
    ent = -sum(s * math.log(s) for s in shares.values())
    diversity = ent / math.log(len(shares)) if len(shares) > 1 else 0.0
    repeat_rate = dropped / considered if considered else 0.0
    today_out = {o for _, o, _ in chosen["headlines"]} | {o for _, o, _ in chosen["quotes"]}
    known_out = dict(st.get("outlets_seen", {}))
    new_out = sorted(o for o in today_out if o and o not in known_out)
    for o in new_out:
        known_out[o] = today

    draws, expected = dict(st.get("draws", {})), dict(st.get("expected", {}))
    for n in drawn:
        draws[n] = draws.get(n, 0) + 1
    for n, pr in p_incl.items():
        expected[n] = expected.get(n, 0) + pr

    # 1. an outlet flooding the wall gets down-weighted until it's back under
    cap = tune.get("outlet_share_max", 0.2)
    if total >= 20:
        for o, sh in shares.items():
            if sh > cap:
                new = max(0.1, penalty.get(o, 1.0) * 0.5)
                if new != penalty.get(o):
                    changes.append(f"down-weighted {o} ({sh:.0%} of the week's items) to {new:g}")
                penalty[o] = new
    for o in list(penalty):
        if shares.get(o, 0) <= cap and penalty[o] < 1:
            penalty[o] = min(1.0, penalty[o] * 2)
            if penalty[o] == 1.0:
                del penalty[o]
                changes.append(f"restored {o}'s weight")

    # 1b. the same for people: anyone in too much of the week's wall gets down-weighted
    pcap = tune.get("person_share_max", 0.10)
    pcount = {}
    for p in week:
        for n in p.get("people", []):
            pcount[n] = pcount.get(n, 0) + 1
    if total >= 20:
        for n, c in pcount.items():
            sh = c / total
            if sh > pcap:
                new = max(0.1, ppen.get(n, 1.0) * 0.5)
                if new != ppen.get(n):
                    changes.append(f"down-weighted {n} ({sh:.0%} of the week's items) to {new:g}")
                ppen[n] = new
    for n in list(ppen):
        if pcount.get(n, 0) / max(total, 1) <= pcap and ppen[n] < 1:
            ppen[n] = min(1.0, ppen[n] * 2)
            if ppen[n] == 1.0:
                del ppen[n]
                changes.append(f"restored {n}'s weight")

    # the news tab: today's top stories and trending searches, matched to sections by vocabulary
    vocab = update_vocab(st.get("vocab", {}), sec_titles)
    nt_matches, nt_sizes = {}, {}
    # how many headlines stand behind each term: a trend's linked stories, or separate top stories naming it
    for term, heads in nt_groups:
        n_entries = sum(1 for t2, _ in nt_groups if t2 == term)
        nt_sizes[term] = max(nt_sizes.get(term, 0), len(heads), n_entries)
    for term, heads in nt_groups:
        sec_m, score = match_section(heads, {k: v for k, v in vocab.items() if k in sources["sections"]}, min_shared=3)
        if sec_m:
            best = nt_matches.get(sec_m)
            if not best or score > best[1]:
                nt_matches[sec_m] = (term, score)

    # 2. a section that keeps coming up short gets a broader search
    # (counted in days, not runs: a rerun replaces today's count instead of adding to it)
    short, streak = {}, {}
    for sname, sec in sources["sections"].items():
        got = sum(1 for kind in chosen for _, _, s in chosen[kind] if s == sname)
        prev = st.get("short", {}).get(sname)
        prev = prev if isinstance(prev, dict) else {"n": 0, "day": None, "before": 0}
        before = prev["before"] if prev["day"] == today else prev["n"]
        streak[sname] = before + 1 if got < sum(sec["quota"].values()) else 0
        short[sname] = {"n": streak[sname], "day": today, "before": before}
        broad, why = tune.get("broaden", {}).get(sname), "its fixed fallback"
        if sname in nt_matches:
            broad, why = nt_matches[sname][0], "today's news"
        if broad and streak[sname] >= tune.get("section_short_days", 3) and not any(q["q"] == broad for q in auto_q.get(sname, [])):
            auto_q.setdefault(sname, []).append({"q": broad, "until": (today_d + dt.timedelta(days=14)).isoformat(), "since": today})
            changes.append(f"{sec.get('label', sname)} came up short {streak[sname]} days running; added a search for \"{broad}\" (from {why}) for 14 days")
            short[sname] = {"n": 0, "day": today, "before": 0}

    # 3. terms that suddenly spike in the news get followed for a week
    terms = st.get("terms", {})
    tcount = {}
    for t in titles + nt_titles:
        for term in title_terms(t):
            tcount[term] = tcount.get(term, 0) + 1
    runs = sorted({d for d in st.get("run_days", []) if d >= _days_ago(today, METRIC_DAYS) and d != today})[-METRIC_DAYS:]
    covered = {w.lower() for p in people for w in p.split()} | {q["q"].lower() for qs in auto_q.values() for q in qs}
    spikes = []
    for term, c in tcount.items():
        hist = terms.get(term, {})
        mean = sum(v for d, v in hist.items() if d in runs) / max(1, len(runs))
        if len(runs) >= 3 and c >= trend_cfg.get("min_count", 5) and c >= trend_cfg.get("ratio", 3) * (mean + 1) and term.lower() not in covered:
            spikes.append((c / (mean + 1), term))
    # a trending search that matches one of our sections is followed too, if it isn't covered
    # (only once the section vocabularies have a few days behind them, and only for a term
    # with several headlines around it: one stray headline is not a trend)
    if len(runs) >= 3:
        for sec_m, (term, score) in nt_matches.items():
            if nt_sizes.get(term, 0) >= 2 and term.lower() not in covered and all(t != term for _, t in spikes):
                spikes.append((score, term))
    active = auto_q.get("trending", [])
    for _, term in sorted(spikes, reverse=True):
        if any(q["q"] == term for q in active):
            continue
        if len(active) >= trend_cfg.get("max_active", 5):
            break
        active.append({"q": term, "until": (today_d + dt.timedelta(days=trend_cfg.get("days", 7))).isoformat(), "since": today})
        changes.append(f"\"{term}\" is spiking ({tcount.get(term, 0)} headlines today); following it for {trend_cfg.get('days', 7)} days")
    if active:
        auto_q["trending"] = active
    for term, c in tcount.items():
        terms.setdefault(term, {})[today] = c
    terms = {t: {d: v for d, v in h.items() if d >= _days_ago(today, METRIC_DAYS)} for t, h in terms.items()}
    terms = dict(sorted(((t, h) for t, h in terms.items() if h), key=lambda x: -sum(x[1].values()))[:3000])

    # 4. too many repeats: reach further for a while
    rmax, mb = tune.get("repeat_rate_max", 0.15), tune.get("max_boost", {"fetch": 4, "wildcards": 2})
    if considered >= 20 and repeat_rate > rmax and (boost.get("fetch", 0) < mb["fetch"] or boost.get("wildcards", 0) < mb["wildcards"]):
        boost = {"fetch": min(mb["fetch"], boost.get("fetch", 0) + 2), "wildcards": min(mb["wildcards"], boost.get("wildcards", 0) + 1)}
        changes.append(f"repeat rate {repeat_rate:.0%}; now fetching {boost['fetch']} more sources per section and {boost['wildcards']} more wildcards")
    elif repeat_rate < rmax / 2 and (boost.get("fetch") or boost.get("wildcards")):
        boost = {"fetch": max(0, boost.get("fetch", 0) - 1), "wildcards": max(0, boost.get("wildcards", 0) - 1)}

    # 5. a new name covered by several outlets joins the oligarch list
    co = {n: dict(v) for n, v in st.get("cand_outlets", {}).items()}
    for n, o in cand_hits:
        co.setdefault(n, {})[o] = today
    co = {n: {o: d for o, d in v.items() if d >= _days_ago(today, tune.get("candidate_days", 14))} for n, v in co.items()}
    co = {n: v for n, v in co.items() if v}
    auto_olig = list(st.get("auto_oligarchs", []))
    have = {p["name"] for p in olig["people"]}
    for n, v in co.items():
        if len(v) >= tune.get("candidate_outlets", 3) and n not in have:
            auto_olig.append({"name": n, "since": today, "outlets": sorted(v)})
            changes.append(f"added {n} to the oligarch list at tier 4 ({len(v)} outlets in {tune.get('candidate_days', 14)} days)")

    cands = dict(st.get("candidates", {}))
    for n, _ in cand_hits:
        cands.setdefault(n, today)

    metrics = [m for m in st.get("metrics", []) if m["date"] != today] + [{
        "date": today, "items_today": sum(len(chosen[k]) for k in chosen), "week_items": total,
        "outlets": len(shares), "diversity": round(diversity, 3),
        "top_outlets": [[o, round(s, 3)] for o, s in sorted(shares.items(), key=lambda x: -x[1])[:5]],
        "repeat_rate": round(repeat_rate, 3),
        "top_people": [[n, round(c / max(total, 1), 3)] for n, c in sorted(pcount.items(), key=lambda x: -x[1])[:5]],
        "wildcard_share": round(len(wild) / max(1, len(chosen["headlines"])), 3),
        "new_outlets": new_out, "failed": failed}]
    log = [c for c in st.get("changes", []) if c["date"] >= _days_ago(today, METRIC_DAYS)] + [{"date": today, "what": c} for c in changes]

    st.update({
        "scores": update_scores(st.get("scores", {}), count_mentions(titles + nt_titles, olig)),
        "used": {k: [d for d in v if d >= _days_ago(today, 7)] for k, v in used.items()},
        "seen": seen, "seen_tok": seen_tok, "pool": pool_out, "candidates": cands, "failed": failed,
        "fails": fails, "needs_attention": sorted(k for k, v in fails.items() if v >= tune.get("fail_disable", 5)),
        "boost": boost, "auto_queries": auto_q, "outlet_penalty": penalty, "person_penalty": ppen, "vocab": vocab, "short": short, "terms": terms,
        "run_days": [d for d in runs if d != today] + [today], "outlets_seen": known_out, "draws": draws, "expected": expected,
        "cand_outlets": co, "auto_oligarchs": auto_olig, "metrics": metrics[-METRIC_DAYS:], "changes": log, "new_changes": len(changes),
        "last_run": today,
    })
    grow_watched(st, titles, set(people), today)
    return feed, st


def digest(state, today):
    """The weekly summary posted as a GitHub issue: what the job changed on its own, and how varied the wall was."""
    week = _days_ago(today, 7)
    ch = [c for c in state.get("changes", []) if c["date"] > week]
    ms = [m for m in state.get("metrics", []) if m["date"] > week]
    lines = [f"What the wall feed did on its own this week (to {today}).", ""]
    lines += ["**Changes**", *(f"- {c['date']}: {c['what']}" for c in ch)] if ch else ["**Changes**: none"]
    if ms:
        m = ms[-1]
        lines += ["", "**How varied it was**",
                  f"- {m['outlets']} outlets in the last 7 days; diversity {m['diversity']} (1 = perfectly even)",
                  f"- top outlets: " + ", ".join(f"{o} {s:.0%}" for o, s in m["top_outlets"]),
                  f"- most present people: " + ", ".join(f"{n} {s:.0%}" for n, s in m.get("top_people", [])),
                  f"- repeat rate (dropped as already shown or the same story): {sum(x['repeat_rate'] for x in ms) / len(ms):.0%} average",
                  f"- new outlets this week: {len({o for x in ms for o in x['new_outlets']})}"]
    dr, ex = state.get("draws", {}), state.get("expected", {})
    if dr:
        off = sorted(((dr.get(n, 0) - e, n) for n, e in ex.items()), key=lambda x: -abs(x[0]))[:5]
        lines += ["", "**Oligarch draws vs expected (all time)**", *(f"- {n}: drawn {dr.get(n, 0)}, expected {ex[n]:.1f}" for _, n in off)]
    att = state.get("needs_attention", [])
    if att:
        lines += ["", "**Switched off (failing 5+ runs)**", *(f"- {a}" for a in att)]
    added = [a for a in state.get("auto_oligarchs", []) if a["since"] > week]
    auto = state.get("watched_auto", {})
    if added or auto:
        lines += ["", "**Lists that grew**", *(f"- oligarch: {a['name']} ({', '.join(a['outlets'])})" for a in added),
                  *(f"- watched: {n}" for n in sorted(auto))]
    lines += ["", "Close this issue if that all looks fine. Comment with anything to undo."]
    return "\n".join(lines)


def main(argv=None):
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", default=dt.datetime.now(dt.timezone(dt.timedelta(hours=-8))).date().isoformat())
    ap.add_argument("--sources", default=here / "sources.yml")
    ap.add_argument("--oligarchs", default=here / "oligarchs.json")
    ap.add_argument("--state", required=True, help="state.json (read and rewritten)")
    ap.add_argument("--out", required=True, help="feed.json to write")
    ap.add_argument("--digest", help="on Mondays, write the weekly summary here")
    a = ap.parse_args(argv)
    sources = yaml.safe_load(Path(a.sources).read_text())
    olig = json.loads(Path(a.oligarchs).read_text())
    sp = Path(a.state)
    state = json.loads(sp.read_text()) if sp.exists() else {}
    feed, state = build(a.date, sources, olig, state, http_fetch)
    today_n = sum(1 for k in ("quotes", "headlines", "numbers") for it in feed[k] if it[-1] == 0)
    if today_n == 0:
        sys.exit("no new items at all; keeping yesterday's feed")
    Path(a.out).write_text(json.dumps(feed, ensure_ascii=False, indent=1))
    sp.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    if a.digest and dt.date.fromisoformat(a.date).weekday() == 0:
        Path(a.digest).write_text(digest(state, a.date))
    m = state["metrics"][-1]
    print(f"{a.date}: {today_n} new items, week pool {m['week_items']}, {m['outlets']} outlets, diversity {m['diversity']}, "
          f"repeat rate {m['repeat_rate']:.0%}, drawn {feed['drawn']}, failed {feed['failed']}")
    for c in state["changes"][len(state["changes"]) - state["new_changes"]:]:
        print("  changed:", c["what"])


if __name__ == "__main__":
    main()
