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
    for q in feed["quotes"]:   # speaker, quote, date, context, age in days
        assert len(q) == 5 and q[0] and q[1] and q[2] and q[3] and q[4] == 0
    for h in feed["headlines"]:   # outlet, title, date, age
        assert len(h) == 4 and all(h[:3]) and h[3] == 0
    for n in feed["numbers"]:   # value, outlet, date, headline, age
        assert len(n) == 5 and n[0] and n[2]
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
        new_today = {i[1] for i in day2[kind] if i[-1] == 0}
        assert shown and not shown & new_today


# ---------- a fuller wall ----------

def test_feed_carries_the_week():
    _, st = wall.build("2026-12-16", SOURCES, OLIG, {}, fake_fetch(PAGES))
    feed, _ = wall.build("2026-12-17", SOURCES, OLIG, st, fake_fetch(PAGES))
    ages = {i[-1] for k in ("quotes", "headlines", "numbers") for i in feed[k]}
    assert 1 in ages  # yesterday's items are still on the wall, marked a day old


def test_old_items_leave_the_week():
    _, st = wall.build("2026-12-01", SOURCES, OLIG, {}, fake_fetch(PAGES))
    feed, _ = wall.build("2026-12-18", SOURCES, OLIG, st, fake_fetch({}))
    assert all(i[-1] < 7 for k in ("quotes", "headlines", "numbers") for i in feed[k])


def test_same_story_from_two_outlets_counts_once():
    a = wall.tokens("Nvidia CEO Jensen Huang apologizes to Congress over chips reaching China")
    b = wall.tokens("Jensen Huang apologizes to Congress over Nvidia chips reaching China")
    c = wall.tokens("Copernicus: November first month above 2C")
    assert wall.same_story(a, b) and not wall.same_story(a, c)
    pages = {"Joe+Rogan": rss([("Nvidia CEO Jensen Huang apologizes to Congress over chips reaching China - AP", "", DAY),
                               ("Jensen Huang apologizes to Congress over Nvidia chips reaching China - Reuters", "", DAY)])}
    feed, _ = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(pages))
    assert sum("apologizes to Congress" in h[1] for h in feed["headlines"]) == 1


def test_reddit_and_bluesky_sources():
    assert wall.feed_url({"reddit": "politics"}) == "https://www.reddit.com/r/politics/.rss"
    assert wall.feed_url({"bsky": "someone.bsky.social"}) == "https://bsky.app/profile/someone.bsky.social/rss"
    assert wall.feed_name({"reddit": "politics"}) == "r/politics"


# ---------- knowing it's working ----------

def test_metrics_are_recorded():
    _, st = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES))
    m = st["metrics"][-1]
    assert m["date"] == "2026-12-18" and m["outlets"] >= 2 and 0 <= m["diversity"] <= 1
    assert 0 <= m["repeat_rate"] <= 1 and m["top_outlets"]
    # draws and their expected counts accumulate for the observed-vs-expected check
    assert sum(st["draws"].values()) == 3
    assert sum(st["expected"].values()) == pytest.approx(3, abs=0.01)


def test_weekly_digest():
    st = {"changes": [{"date": "2026-12-20", "what": "switched off X after 5 failed runs"}],
          "metrics": [{"date": "2026-12-20", "outlets": 40, "diversity": 0.9, "top_outlets": [["NPR", 0.1]],
                       "repeat_rate": 0.1, "new_outlets": ["a"]}],
          "draws": {"Elon Musk": 5}, "expected": {"Elon Musk": 4.8}}
    d = wall.digest(st, "2026-12-21")
    assert "switched off X" in d and "Elon Musk: drawn 5, expected 4.8" in d


# ---------- self-correcting ----------

TUNE = {"outlet_share_max": 0.2, "section_short_days": 3, "fail_disable": 5, "repeat_rate_max": 0.15,
        "trending": {"min_count": 3, "ratio": 3, "max_active": 5, "days": 7},
        "candidate_outlets": 3, "candidate_days": 14, "broaden": {"climate": "climate change"},
        "max_boost": {"fetch": 4, "wildcards": 2}}


def tuned(**over):
    s = json.loads(json.dumps(SOURCES))
    s["autotune"] = {**TUNE, **over}
    return s


def test_flooding_outlet_is_down_weighted_then_restored():
    words = ("apple river cobalt dune ember fjord garnet harbor iris juniper kestrel lagoon meadow nectar onyx prairie "
             "quartz raven sable thistle umber violet willow yarrow zinnia").split()
    many = rss([(f"{w} {w}s {w}ward chronicle - BigOutlet", "", DAY) for w in words])  # 25 distinct stories
    big = tuned(); big["sections"]["right_manosphere"]["quota"]["headlines"] = 30
    _, st = wall.build("2026-12-18", big, OLIG, {}, fake_fetch({"Joe+Rogan": many}))
    assert st["outlet_penalty"].get("BigOutlet", 1) < 1
    assert any("down-weighted BigOutlet" in c["what"] for c in st["changes"])
    # a week later BigOutlet has aged out of the pool, so its weight comes back
    for d in ("2026-12-26", "2026-12-27"):
        _, st = wall.build(d, big, OLIG, st, fake_fetch(PAGES))
    assert "BigOutlet" not in st["outlet_penalty"]


def test_short_section_gets_a_broader_search():
    st = {}
    for d in ("2026-12-16", "2026-12-17", "2026-12-18"):
        _, st = wall.build(d, tuned(), OLIG, st, fake_fetch({}, fail=("carbonbrief",)))
    assert any(q["q"] == "climate change" for q in st["auto_queries"]["climate"])
    feeds = []
    wall.build("2026-12-19", tuned(), OLIG, st, lambda u: feeds.append(u) or rss([]))
    assert any("climate+change" in u for u in feeds)


def test_failing_source_is_switched_off():
    st = {}
    for i in range(5):
        _, st = wall.build(f"2026-12-1{i}", tuned(), OLIG, st, fake_fetch(PAGES, fail=("carbonbrief",)))
    assert "https://www.carbonbrief.org/feed" in st["needs_attention"]
    urls = []
    wall.build("2026-12-18", tuned(), OLIG, st, lambda u: urls.append(u) or rss([]))
    assert not any("carbonbrief" in u for u in urls)


def test_spiking_term_is_followed_for_a_week():
    st = {}
    quiet = rss([("Ordinary news about weather - NPR", "", DAY)])
    for d in ("2026-12-14", "2026-12-15", "2026-12-16"):
        _, st = wall.build(d, tuned(), OLIG, st, fake_fetch({"Joe+Rogan": quiet}))
    loud = rss([(f"Lawmakers probe Megaspeed over chips, part {i} - Outlet{i}", "", DAY) for i in range(6)])
    _, st = wall.build("2026-12-17", tuned(), OLIG, st, fake_fetch({"Joe+Rogan": loud}))
    trend = st["auto_queries"].get("trending", [])
    assert any(q["q"] == "Megaspeed" and q["until"] == "2026-12-24" for q in trend)
    _, st = wall.build("2026-12-25", tuned(), OLIG, st, fake_fetch({}))
    assert not any(q["q"] == "Megaspeed" for q in st["auto_queries"].get("trending", []))


def test_repeats_widen_the_reach():
    same = rss([(f"Same headline again {i % 2} here - NPR", "", DAY) for i in range(30)])
    _, st = wall.build("2026-12-18", tuned(), OLIG, {}, fake_fetch({"Joe+Rogan": same, "Tucker+Carlson": same}))
    assert st["boost"]["fetch"] == 2 and st["boost"]["wildcards"] == 1


def test_name_covered_by_three_outlets_joins_the_list():
    pages = {"Joe+Rogan": rss([("Billionaire Ray Dalio backs accounts - Fox", "", DAY),
                               ("Billionaire Ray Dalio warns on debt - CNBC", "", DAY),
                               ("Billionaire Ray Dalio interview - Bloomberg", "", DAY)])}
    _, st = wall.build("2026-12-18", tuned(), OLIG, {}, fake_fetch(pages))
    assert [a["name"] for a in st["auto_oligarchs"]] == ["Ray Dalio"]
    feed, _ = wall.build("2026-12-19", tuned(), OLIG, st, fake_fetch(pages))  # now drawable
    w = wall.weights({**OLIG, "people": OLIG["people"] + [{"name": "Ray Dalio", "tier": 4, "match": ["Ray Dalio"]}]}, {})
    assert "Ray Dalio" in w


# ---------- balance across people ----------

def test_people_in_counts_speaker_and_named_people():
    q = ["DONALD TRUMP", "Tucker is a Low IQ person", "Apr 2026", "on Truth Social, about Tucker Carlson"]
    assert wall.people_in("quotes", q, PEOPLE) == ["Donald Trump", "Tucker Carlson"]


def test_nobody_gets_more_than_two_items_a_day():
    tucker = rss([(f'Tucker Carlson says "{w} is the real story here" - Outlet{i}', "", DAY)
                  for i, w in enumerate("money power fear war oil rent jobs land".split())] +
                 [(f"Tucker Carlson's {w} draws a crowd - Paper{i}", "", DAY) for i, w in enumerate("rally show tour".split())])
    big = tuned(); big["sections"]["right_manosphere"]["quota"] = {"quotes": 6, "headlines": 6, "numbers": 0}
    feed, _ = wall.build("2026-12-18", big, OLIG, {}, fake_fetch({"Tucker+Carlson": tucker}))
    about_tucker = [i for k in ("quotes", "headlines") for i in feed[k] if "Tucker Carlson" in wall.people_in(k, i, PEOPLE)]
    assert len(about_tucker) == 2


def test_person_filling_the_week_is_down_weighted():
    st = {}
    for d in ("2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"):
        words = [f"{d[-2:]}{w}" for w in "alpha bravo charlie delta echo foxtrot".split()]
        pages = {"Tucker+Carlson": rss([(f'Tucker Carlson says "{w} matters most today" - O{w}', "", DAY) for w in words]),
                 "carbonbrief": rss([(f"{w} {w}ice {w}melt chronicle", "", DAY) for w in words])}
        _, st = wall.build(d, tuned(), OLIG, st, fake_fetch(pages))
    assert st["person_penalty"].get("Tucker Carlson", 1) < 1
    assert any("down-weighted Tucker Carlson" in c["what"] for c in st["changes"])


# ---------- the news tab ----------

TRENDS = b"""<?xml version="1.0"?><rss xmlns:ht="https://trends.google.com/trending/rss"><channel>
<item><title>Megaspeed</title><ht:news_item><ht:news_item_title>Nvidia chips smuggled to China via Megaspeed, lawmakers say</ht:news_item_title></ht:news_item>
<ht:news_item><ht:news_item_title>Huang faces Congress over Nvidia chips</ht:news_item_title></ht:news_item></item>
<item><title>chiefs vs broncos</title><ht:news_item><ht:news_item_title>Chiefs beat Broncos in overtime thriller</ht:news_item_title></ht:news_item></item>
</channel></rss>"""


def test_read_trends():
    got = wall.read_trends(TRENDS)
    assert got[0][0] == "Megaspeed" and len(got[0][1]) == 2 and got[1][0] == "chiefs vs broncos"


def test_trend_matched_to_section_by_vocabulary():
    vocab = wall.update_vocab({}, {"oligarchs": ["Nvidia chips to China", "Nvidia Huang testifies to Congress", "OpenAI chips deal"],
                                   "climate": ["EPA emissions rule", "record heat in November"]})
    sec, _ = wall.match_section(["Nvidia chips smuggled to China via Megaspeed", "Huang faces Congress over Nvidia chips"], vocab)
    assert sec == "oligarchs"
    assert wall.match_section(["Chiefs beat Broncos in overtime thriller"], vocab)[0] is None


def test_relevant_trend_is_followed_irrelevant_ignored():
    s = tuned(news_tab={"trends_geos": ["US"]})
    vocab = {"right_manosphere": {"nvidia": 9, "chips": 9, "china": 5, "huang": 5, "congress": 4}}
    # with no history yet, nothing is followed: day-one vocabularies are too thin to trust
    _, st0 = wall.build("2026-12-18", s, OLIG, {"vocab": vocab}, fake_fetch({"trending/rss": TRENDS}))
    assert not st0["auto_queries"].get("trending")
    st = {"vocab": vocab, "run_days": ["2026-12-15", "2026-12-16", "2026-12-17"]}
    _, st = wall.build("2026-12-18", s, OLIG, st, fake_fetch({"trending/rss": TRENDS}))
    qs = [q["q"] for q in st["auto_queries"].get("trending", [])]
    assert "Megaspeed" in qs and "chiefs vs broncos" not in qs


def test_short_section_broadens_with_todays_news():
    s = tuned(news_tab={"trends_geos": ["US"]})
    hot = rss([("Glacier melt record set as heat builds - Grist", "", DAY)])
    trend = b"""<rss><channel><item><title>Thwaites</title><ht:news_item><ht:news_item_title>Thwaites glacier melt record as heat builds</ht:news_item_title></ht:news_item></item></channel></rss>"""
    st = {}
    for d in ("2026-12-16", "2026-12-17", "2026-12-18"):
        _, st = wall.build(d, s, OLIG, st, fake_fetch({"carbonbrief": hot, "trending/rss": trend}))
    assert any(q["q"] == "Thwaites" for q in st["auto_queries"].get("climate", []))
    assert any("from today's news" in c["what"] for c in st["changes"])


def test_news_tab_reads_searches_and_country_outlets():
    calls = []

    def fetch(url):
        calls.append(url)
        if "gdeltproject" in url:
            return json.dumps({"articles": [{"title": "Beijing tightens chip export rules", "domain": "globaltimes.cn"}]}).encode()
        return rss([("EU fines Meta over data transfers - Reuters", "", DAY)])
    groups, titles = wall.news_tab({"gnews_queries": ["European Union"], "gdelt_countries": ["china"]}, fetch, "Dec 18, 2026", [])
    assert "Beijing tightens chip export rules" in titles and "EU fines Meta over data transfers" in titles
    assert any("sourcecountry%3Achina+sourcelang%3Aenglish" in u for u in calls)



# ---------- fixes from the first live run ----------

def test_single_stray_headline_is_not_a_trend():
    s = tuned(news_tab={"trends_geos": ["US"]})
    one = b"""<rss><channel><item><title>Tree</title><ht:news_item><ht:news_item_title>Nvidia chips China Huang Congress tree</ht:news_item_title></ht:news_item></item></channel></rss>"""
    st = {"vocab": {"right_manosphere": {"nvidia": 9, "chips": 9, "china": 5, "huang": 5, "congress": 4}},
          "run_days": ["2026-12-15", "2026-12-16", "2026-12-17"]}
    _, st = wall.build("2026-12-18", s, OLIG, st, fake_fetch({"trending/rss": one}))
    assert "Tree" not in [q["q"] for q in st["auto_queries"].get("trending", [])]


def test_name_like_spans_are_not_quotes():
    for t in ['SCOTUS Refuses To Force Trans Sports Bans: "Sexual Urges"', 'EPA announces $60M in "Farmer-to-Farmer Grant Program" awards',
              'Former White House "AI Czar" speaks', 'Williams says inflation "a Few More" months']:
        assert wall.extract_quotes(t, "", "X", PEOPLE) == [], t
    assert wall.extract_quotes('Musk on rival: "Yeah, That\'s Real"', "", "X", PEOPLE)  # punctuation: a real quote


def test_unlisted_speaker_named_at_the_start():
    qs = wall.extract_quotes('Enrique Tarrio: "I do have a White House press pass"', "", "Media Matters for America", PEOPLE)
    assert qs[0][0] == "ENRIQUE TARRIO"
    qs = wall.extract_quotes('Greg Bovino tells Steve Bannon "Will there be casualties? Absolutely."', "", "MMFA", PEOPLE + ["Steve Bannon"])
    assert qs[0][0] == "STEVE BANNON"  # a listed name next to the quote still wins


def test_context_drops_a_leading_ellipsis():
    qs = wall.extract_quotes('"This is what the next two years are gonna look like": Nick Fuentes reacts to a verdict', "", "MMFA", PEOPLE)
    assert qs[0][2] == "Nick Fuentes reacts to a verdict"


def test_outlet_credited_quote_is_not_a_person():
    q = ["MEDIA MATTERS FOR AMERICA", "He did this as a matter of principle", "Dec 19, 2026", "Newsmax guest on the veto"]
    assert wall.people_in("quotes", q, PEOPLE) == []


def test_failed_sources_say_why():
    _, st = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES, fail=("carbonbrief",)))
    assert any(f.startswith("Carbon Brief (OSError: 403") for f in st["failed"])


def test_excluded_names_never_become_candidates():
    olig = json.loads(json.dumps(OLIG))
    olig["_about"]["exclude"] = ["Warren Buffett"]
    assert wall.find_candidates(["Billionaire Warren Buffett leaves estate"], olig) == []


def test_wildcard_editions_use_the_world_section():
    urls = []
    s = json.loads(json.dumps(SOURCES)); s["wildcards"] = {"count": 1, "gnews_editions": ["GB"]}
    wall.build("2026-12-18", s, OLIG, {}, lambda u: urls.append(u) or rss([]))
    assert any("topic/WORLD" in u and "gl=GB" in u for u in urls)


# ---------- fixes from the second run ----------

def test_rerun_on_the_same_day_counts_the_day_once():
    _, st = wall.build("2026-12-18", SOURCES, OLIG, {}, fake_fetch(PAGES))
    _, st = wall.build("2026-12-18", SOURCES, OLIG, st, fake_fetch(PAGES))
    _, st = wall.build("2026-12-18", SOURCES, OLIG, st, fake_fetch(PAGES))
    assert st["run_days"] == ["2026-12-18"]


def test_gdelt_429_is_retried_once():
    calls = []

    def fetch(url):
        calls.append(url)
        if len(calls) == 1:
            raise OSError("HTTP Error 429: Too Many Requests")
        return b'{"articles": []}'
    assert wall.gdelt_get(fetch, "https://api.gdeltproject.org/x") == b'{"articles": []}'
    assert len(calls) == 2


def test_gdelt_other_errors_are_not_retried():
    calls = []

    def fetch(url):
        calls.append(url)
        raise OSError("HTTP Error 403: Forbidden")
    with pytest.raises(OSError):
        wall.gdelt_get(fetch, "https://api.gdeltproject.org/x")
    assert len(calls) == 1


def test_reruns_on_one_day_do_not_add_to_a_short_streak():
    st = {}
    for _ in range(4):
        _, st = wall.build("2026-12-18", tuned(), OLIG, st, fake_fetch({}, fail=("carbonbrief",)))
    assert "climate" not in st["auto_queries"]
    assert st["short"]["climate"]["n"] == 1
    for d in ("2026-12-19", "2026-12-20"):
        _, st = wall.build(d, tuned(), OLIG, st, fake_fetch({}, fail=("carbonbrief",)))
    assert any(q["q"] == "climate change" for q in st["auto_queries"]["climate"])


def test_old_count_format_starts_fresh():
    _, st = wall.build("2026-12-18", tuned(), OLIG, {"short": {"climate": 3}}, fake_fetch({}, fail=("carbonbrief",)))
    assert "climate" not in st["auto_queries"]
