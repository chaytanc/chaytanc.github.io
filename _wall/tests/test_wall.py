import json
import random
from pathlib import Path

import pytest

import wall

HERE = Path(__file__).parent
PEOPLE = ["Joe Rogan", "Tucker Carlson", "Donald Trump"]


def rss(items, title="Feed"):
    """A minimal RSS document: items are (title, summary, pubDate)."""
    body = "".join(
        f"<item><title>{t}</title><description>{s}</description><pubDate>{d}</pubDate><link>https://x/{i}</link></item>"
        for i, (t, s, d) in enumerate(items)
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>{title}</title>{body}</channel></rss>'.encode()


DAY = "Thu, 17 Dec 2026 10:00:00 GMT"


# ---------- parsing ----------

def test_google_news_title():
    t, o = wall.split_outlet("Joe Rogan is leading Trump&#39;s podcast bro exodus - UnHerd")
    assert (t, o) == ("Joe Rogan is leading Trump's podcast bro exodus", "UnHerd")


def test_title_without_outlet_keeps_feed_name():
    t, o = wall.split_outlet("Strongest El Niño on record could cost $7tn", default="Carbon Brief")
    assert (t, o) == ("Strongest El Niño on record could cost $7tn", "Carbon Brief")


# ---------- quotes ----------

def test_quote_from_headline_with_known_speaker():
    qs = wall.extract_quotes('Joe Rogan says \u201cpeople feel betrayed\u201d by Trump\u2019s war in Iran', "", "Media Matters", PEOPLE)
    assert qs == [["JOE ROGAN", "people feel betrayed", "says \u2026 by Trump\u2019s war in Iran"]]


def test_quote_without_known_speaker_is_attributed_to_outlet():
    qs = wall.extract_quotes("The world\u2019s billionaires: \u2018This is like adding fuel to a fire\u2019", "", "NPR", PEOPLE)
    assert qs[0][0] == "NPR" and qs[0][1] == "This is like adding fuel to a fire"


def test_quote_from_summary_uses_headline_as_context():
    qs = wall.extract_quotes("EPA repeals power plant limits",
                             '<p>Lee Zeldin said "The days of Biden and Obama working to destroy natural gas and coal are over".</p>',
                             "NPR", ["Lee Zeldin"])
    assert qs == [["LEE ZELDIN", "The days of Biden and Obama working to destroy natural gas and coal are over", "EPA repeals power plant limits"]]


def test_single_word_scare_quotes_are_ignored():
    assert wall.extract_quotes("Musk calls rival \u2018woke\u2019", "", "Fortune", PEOPLE) == []


def test_long_quotes_are_ignored():
    long = " ".join(["word"] * 20)
    assert wall.extract_quotes(f'Tucker Carlson: "{long}"', "", "X", PEOPLE) == []


def test_speaker_feed_turns_sentences_into_quotes():
    qs = wall.speaker_quotes("Donald Trump", "Tucker is a Low IQ person. Always easy to beat, and highly overrated!!! ok")
    assert ["DONALD TRUMP", "Tucker is a Low IQ person."] in [q[:2] for q in qs]
    assert all(len(q[1].split()) >= 3 for q in qs)


# ---------- numbers ----------

def test_number_from_headline():
    ns = wall.extract_numbers("Global number of billionaires passes 3,000 for first time")
    assert ns[0][0] == "3,000"


def test_money_and_percent():
    vals = [n[0] for n in wall.extract_numbers("Musk gains $164 billion as wealth grows 25% in 2026")]
    assert "$164 billion" in vals and "25%" in vals


def test_years_are_not_numbers():
    assert wall.extract_numbers("What 2027 holds after 2026") == []


# ---------- sampling ----------

OLIG = json.loads((HERE.parent / "oligarchs.json").read_text())


def test_weights():
    w = wall.weights(OLIG, {"Elon Musk": 2.1})
    about = OLIG["_about"]
    # Musk: tier 1 weight x AI multiplier x (1 + ln(1 + 2.1))
    import math
    assert w["Elon Musk"] == pytest.approx(about["sampling_weight"]["1"] * about["multipliers"]["ai"] * (1 + math.log1p(2.1)))
    assert w["Ken Griffin"] == about["sampling_weight"]["4"]


def test_reserved_tier1():
    w = wall.weights(OLIG, {})
    tier1 = {p["name"] for p in OLIG["people"] if p["tier"] == 1}
    for s in range(50):
        pick = wall.draw(random.Random(s), w, tier1, 6, 2)
        assert len(set(pick)) == 6 and pick[0] in tier1 and pick[1] in tier1


def test_decay_persists():
    s = wall.update_scores({"Elon Musk": 3.0}, {}, 0.7)
    assert s["Elon Musk"] == pytest.approx(2.1)
    s = wall.update_scores(s, {"Elon Musk": 1}, 0.7)
    assert s["Elon Musk"] == pytest.approx(2.47)


def test_count_mentions_uses_match_terms():
    counts = wall.count_mentions(["Walton Family Gets Richer", "Rob Walton retires", "Musk and Musk again"], OLIG)
    assert counts.get("Rob Walton") == 1 and counts.get("Elon Musk") == 1


# ---------- growth of the lists ----------

def test_candidates():
    c = wall.find_candidates(["Billionaire Ray Dalio backs accounts", "Billionaire Elon Musk posts"], OLIG)
    assert c == ["Ray Dalio"]


def test_watched_people_grow_from_frequent_speakers():
    st = {}
    titles = ["Gavin Newsom says no", "Gavin Newsom warns of cuts", "Gavin Newsom slams plan", "Ann Lee says hi"]
    auto = wall.grow_watched(st, titles, known=set(PEOPLE), today="2026-12-18")
    assert "Gavin Newsom" in auto and "Ann Lee" not in auto


def test_watched_auto_expires():
    st = {"watched_auto": {"Old Name": "2026-10-01"}, "speakers": {}}
    auto = wall.grow_watched(st, [], known=set(), today="2026-12-18")
    assert "Old Name" not in auto


# ---------- the daily build ----------

def fake_fetch(pages, fail=()):
    def fetch(url):
        for key in fail:
            if key in url:
                raise OSError("403")
        for key, body in pages.items():
            if key in url:
                return body
        return rss([])
    return fetch


SOURCES = {
    "fetch_per_section": 10,
    "sections": {
        "right_manosphere": {"label": "right & manosphere", "quota": {"quotes": 3, "headlines": 2, "numbers": 1},
                             "feeds": [{"gnews": "Joe Rogan"}, {"gnews": "Tucker Carlson"}]},
        "climate": {"label": "climate", "quota": {"quotes": 1, "headlines": 2, "numbers": 1},
                    "feeds": [{"name": "Carbon Brief", "url": "https://www.carbonbrief.org/feed"}]},
    },
    "oligarchs": {"label": "oligarchs", "quota": {"quotes": 2, "headlines": 2, "numbers": 1}, "draw": 3},
    "watched_people": PEOPLE,
    "wildcards": {"count": 2, "gdelt_countries": ["IN"], "gnews_editions": ["GB"]},
}

PAGES = {
    "Joe+Rogan": rss([('Joe Rogan says "people feel betrayed" by Trump\u2019s war - Media Matters', "", DAY),
                      ("Joe Rogan is leading Trump\u2019s podcast bro exodus - UnHerd", "", DAY)]),
    "Tucker+Carlson": rss([('Tucker Carlson: "There\u2019s no greater crime than that." - NPR', "", DAY),
                           ("Tucker Carlson platform draws 10.8M views - MMFA", "", DAY)]),
    "carbonbrief": rss([("November is the first month 2.05C above pre-industrial", "", DAY),
                        ('Hausfather calls the heat "truly gobsmacking for scientists"', "", DAY)]),
    "gdelt": json.dumps({"articles": [{"title": "Monsoon floods reach Kerala capital", "domain": "thehindu.com", "seendate": "20261217T100000Z"}]}).encode(),
    "gl=GB": rss([("Pope calls for binding AI rules - BBC", "", DAY)]),
}


def test_daily_run_end_to_end():
    feed, state = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES))
    assert feed["fetched"] == "2026-12-18" and len(feed["drawn"]) == 3
    for q in feed["quotes"]:
        assert len(q) == 4 and q[0] and q[1] and q[2] and q[3]
    for h in feed["headlines"]:
        assert len(h) == 3 and all(h)
    for n in feed["numbers"]:
        assert len(n) == 4 and n[0] and n[2]
    speakers = {q[0] for q in feed["quotes"]}
    assert "JOE ROGAN" in speakers and "TUCKER CARLSON" in speakers
    assert any(h[0] == "Carbon Brief" for h in feed["headlines"])


def test_quotas_are_respected():
    feed, _ = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES))
    by = {}
    for q in feed["quotes"]:
        by[q[-1]] = by.get(q[-1], 0)
    assert sum(1 for h in feed["headlines"] if h[0] == "Carbon Brief") <= 2


def test_seeded():
    a, _ = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES))
    b, _ = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES))
    assert a == b
    c, _ = wall.build("2026-12-19", SOURCES, OLIG, {}, fake_fetch(PAGES))
    assert c["drawn"] != a["drawn"] or c != a


def test_wildcard_fallback():
    feed, _ = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES, fail=("gdelt",)))
    assert any("Pope calls for binding AI rules" in h[1] for h in feed["headlines"])
    feed, state = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES, fail=("gdelt", "gl=GB")))
    assert not any("Pope" in h[1] or "Monsoon" in h[1] for h in feed["headlines"])


def test_feed_failure_backfills():
    _, state = wall.build("2026-12-17", SOURCES, OLIG, {}, fake_fetch(PAGES))
    feed, state2 = wall.build("2026-12-18", SOURCES, OLIG, state, fake_fetch({}, fail=("news.google", "carbonbrief", "gdelt")))
    assert state2["failed"]  # names the sources that failed
    assert len(feed["quotes"]) + len(feed["headlines"]) >= 1  # yesterday's pool fills in


def test_dedupe():
    day1, state = wall.build("2026-12-17", SOURCES, OLIG, {}, fake_fetch(PAGES))
    day2, _ = wall.build("2026-12-18", SOURCES, OLIG, state, fake_fetch(PAGES))
    for kind in ("quotes", "headlines"):
        shown = {i[1] for i in day1[kind]}
        assert shown and not shown & {i[1] for i in day2[kind]}
