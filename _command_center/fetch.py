"""Fetch public metrics and headlines into one JSON file. Stdlib only."""
import csv, io, json, re, sys, time, datetime as dt, urllib.parse, urllib.request
from pathlib import Path
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; command-center)', 'Accept': '*/*'})
    for attempt in (1, 2, 3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read().decode('utf-8')
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * attempt)

def fred(series):
    rows = list(csv.reader(io.StringIO(get(f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}'))))[1:]
    return [(d, float(v)) for d, v in rows if v not in ('', '.')]

def yoy(points):
    by_date = dict(points)
    out = []
    for d, v in points:
        prev = by_date.get(str(int(d[:4]) - 1) + d[4:])
        if prev:
            out.append((d, round((v / prev - 1) * 100, 2)))
    return out

def real_wages():
    pay = dict(yoy(fred('CES0500000003')))
    return [(d, round(((1 + pay[d] / 100) / (1 + p / 100) - 1) * 100, 2)) for d, p in yoy(fred('CPIAUCSL')) if d in pay]

# id -> (FRED series, transform). Transform "yoy" is percent change from a year earlier.
SERIES = {
    'ai_software_jobs': ('IHLIDXUSTPSOFTDEVE', None),
    'ai_info_jobs': ('USINFO', None),
    'ai_productivity': ('OPHNFB', 'yoy'),
    'unemployment': ('UNRATE', None),
    'layoffs': ('JTSLDL', None),
    'openings': ('JTSJOL', None),
    'inflation': ('CPIAUCSL', 'yoy'),
    'gas': ('GASREGW', None),
    'electricity': ('APU000072610', None),
    'top1_share': ('WFRBST01134', None),
    'bottom50_share': ('WFRBSB50215', None),
    'share_90_99': ('WFRBSN09161', None),
    'share_50_90': ('WFRBSN40188', None),
    'medical_prices': ('CPIMEDSL', 'yoy'),
    'factory_jobs': ('MANEMP', None),
    'factory_output': ('IPMAN', 'yoy'),
    'mining_output': ('IPMINE', 'yoy'),
    'copper': ('PCOPPUSDM', None),
    'wa_factory_jobs': ('WAMFG', None),
    'fertility_world': ('SPDYNTFRTINWLD', None),
    'fertility_us': ('SPDYNTFRTINUSA', None),
    'fertility_china': ('SPDYNTFRTINCHN', None),
    'us_over65': ('SPPOP65UPTOZSUSA', None),
    'us_pop_growth': ('SPPOPGROWUSA', None),
    'wa_population': ('WAPOP', None),
    'seattle_population': ('STWPOP', None),
    'labor_share': ('PRS85006173', None),
    'china_imports': ('IMPCH', None),
    'china_exports': ('EXPCH', None),
    'chip_output': ('IPG3344S', 'yoy'),
    'sea_freight': ('WPU301301', 'yoy'),
    'oil_volatility': ('OVXCLS', None),
    'commodities': ('PALLFNFINDEXM', None),
    'brent': ('DCOILBRENTEU', None),
    'policy_uncertainty': ('USEPUINDXM', None),
    'world_uncertainty': ('GEPUCURRENT', None),
    'wa_unemployment': ('WAUR', None),
    'seattle_unemployment': ('SEAT653URN', None),
    'seattle_prices': ('CUURA423SA0', 'yoy'),
    'seattle_homes': ('SEXRSA', None),
    'treasury_10y': ('DGS10', None),
    'stocks': ('SP500', None),
    'stock_fear': ('VIXCLS', None),
    'federal_debt': ('GFDEGDQ188S', None),
    'debt_interest': ('A091RC1Q027SBEA', None),
    'card_late': ('DRCCLACBS', None),
    'mortgage': ('MORTGAGE30US', None),
    'defense_spending': ('FDEFX', None),
    'euro_inflation': ('CP0000EZ19M086NEST', 'yoy'),
    'euro_gas': ('PNGASEUUSDM', None),
    'euro_dollar': ('DEXUSEU', None),
    'dollar_index': ('DTWEXBGS', None),
    'food_prices': ('CPIUFDSL', 'yoy'),
    'tech_stocks': ('NASDAQCOM', None),
    'power_output': ('IPG2211S', 'yoy'),
    'grad_unemployment': ('CGBD2024', None),
    'bank_stress': ('STLFSI4', None),
    'bitcoin': ('CBBTCUSD', None),
    'ether': ('CBETHUSD', None),
    'farm_prices': ('WPU01', 'yoy'),
    'world_food_prices': ('PFOODINDEXM', None),
}

def real_wages():
    pay = dict(yoy(fred('CES0500000003')))
    return [(d, round(((1 + pay[d] / 100) / (1 + p / 100) - 1) * 100, 2)) for d, p in yoy(fred('CPIAUCSL')) if d in pay]

def series(code, transform):
    return lambda: yoy(fred(code)) if transform == 'yoy' else fred(code)

METRICS = {key: series(*spec) for key, spec in SERIES.items()}
METRICS['real_wages'] = real_wages
METRICS.update({
    'exploited_flaws': lambda: exploited_flaws(),
    'robot_stocks': lambda: robot_stocks(),
    'robot_installations': lambda: robot_installations(),
    'democracy_us': lambda: vdem('USA'),
    'democracy_world': lambda: vdem('OWID_WRL'),
    'protest_world': lambda: protest_coverage('theme:PROTEST'),
    'tone_inflation': lambda: protest_coverage('inflation', 'timelinetone'),
    'tone_unemployment': lambda: protest_coverage('unemployment', 'timelinetone'),
    'tone_china': lambda: protest_coverage('China', 'timelinetone'),
    'tone_protest': lambda: protest_coverage('theme:PROTEST', 'timelinetone'),
    'hunger_world': lambda: owid('prevalence-of-undernourishment', 'OWID_WRL'),
    'drought_us': lambda: us_drought(),
    'major_strikes': lambda: major_strikes(),
    'profit_share': lambda: profit_share(),
    'global_temp': lambda: global_temperature(),
    'co2': lambda: co2(),
    'renewables_us': lambda: owid('share-electricity-renewables', 'USA'),
    'renewables_world': lambda: owid('share-electricity-renewables', 'OWID_WRL'),
    'conflict_deaths': lambda: owid('deaths-in-state-based-conflicts-by-region', 'OWID_WRL'),
})
# Figures with no free feed, typed in from the publisher's own report. Add a row when a new one comes out.
BY_HAND = {
    # Gallup: share of US adults who felt lonely "a lot of the day yesterday", by polling month.
    'loneliness_us': [('2020-03-01', 24), ('2020-04-01', 25), ('2020-05-01', 24), ('2020-06-01', 21), ('2020-07-01', 23),
                      ('2020-08-01', 23), ('2020-09-01', 22), ('2020-10-01', 22), ('2020-11-01', 22), ('2020-12-01', 25),
                      ('2021-01-01', 22), ('2021-02-01', 23), ('2021-03-01', 25), ('2021-04-01', 20), ('2021-05-01', 20),
                      ('2021-06-01', 19), ('2021-07-01', 18), ('2021-08-01', 18), ('2021-09-01', 20), ('2021-10-01', 17),
                      ('2021-12-01', 20), ('2022-02-01', 19), ('2022-04-01', 17), ('2022-07-01', 18), ('2022-10-01', 20),
                      ('2023-02-01', 17), ('2023-09-01', 18), ('2023-12-01', 18), ('2024-02-01', 17), ('2024-06-01', 18),
                      ('2024-09-01', 20), ('2024-12-01', 21), ('2025-02-01', 19), ('2025-06-01', 21), ('2025-09-01', 19),
                      ('2025-12-01', 20), ('2026-02-01', 20)],
    # Gallup World Poll, same question, about 140 countries.
    'loneliness_world': [('2023-01-01', 23), ('2025-01-01', 23)],
    # Challenger, Gray & Christmas: job cuts where the employer cited AI, January through November of each year.
    'ai_layoffs': [('2025-11-01', 54694), ('2026-11-01', 142393)],
    # Bright Line Watch expert rating of US democracy, 0 to 100, by survey month.
    'democracy_experts': [('2020-10-01', 61), ('2021-11-01', 66), ('2024-11-01', 67), ('2025-02-01', 55), ('2025-04-01', 53), ('2025-09-01', 54), ('2026-01-01', 58),
                          ('2026-02-01', 57), ('2026-07-01', 60), ('2026-10-01', 61), ('2026-11-01', 69)],
    # OpenSecrets: federal lobbying per year, and all federal election spending in midterm cycles (2026 is its projection), billions.
    'lobbying': [('2024-01-01', 4.4), ('2025-01-01', 5.0)],
    'midterm_money': [('2022-11-01', 8.9), ('2026-11-01', 11.9)],
    # Public Citizen: corporate money put into midterm elections, millions.
    'corporate_election_money': [('2022-11-01', 184.1), ('2026-11-01', 737)],
}
METRICS.update({key: (lambda rows=rows: rows) for key, rows in BY_HAND.items()})
def monthly(pairs, combine):
    """Group (date, value) pairs by month, leaving out the month still in progress."""
    months = {}
    for date, value in pairs:
        months.setdefault(date[:7], []).append(value)
    this_month = dt.date.today().isoformat()[:7]
    return [(m + '-01', round(combine(v), 4)) for m, v in sorted(months.items()) if m < this_month]

def exploited_flaws():
    """Software flaws CISA newly confirmed as being used in attacks, per month."""
    data = json.loads(get('https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json'))
    return monthly([(v['dateAdded'], 1) for v in data['vulnerabilities'] if v['dateAdded'] >= '2022-01-01'], sum)

def robot_stocks():
    """A robotics fund (BOTZ) against the whole US market (SPY), starting at 100."""
    def closes(symbol):
        url = f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=10y&interval=1mo'
        r = json.loads(get(url))['chart']['result'][0]
        return monthly([(dt.date.fromtimestamp(t).isoformat(), v) for t, v in zip(r['timestamp'], r['indicators']['adjclose'][0]['adjclose']) if v], lambda v: v[-1])
    fund, market = closes('BOTZ'), dict(closes('SPY'))
    ratio = [(d, v / market[d]) for d, v in fund if d in market]
    return [(d, round(v / ratio[0][1] * 100, 1)) for d, v in ratio]

def global_temperature():
    """NASA GISTEMP: each month's global temperature above the 1951-1980 average, in degrees C."""
    lines = get('https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv').splitlines()[1:]
    months = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
    return [(f"{r['Year']}-{i:02d}-01", float(r[m])) for r in csv.DictReader(lines) for i, m in enumerate(months, 1) if '*' not in r[m]]

def co2():
    """NOAA: carbon dioxide in the air at Mauna Loa, parts per million, by month."""
    lines = [l for l in get('https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv').splitlines() if not l.startswith('#')]
    return [(f"{r['year']}-{int(r['month']):02d}-01", float(r['average'])) for r in csv.DictReader(lines)]

def owid(chart, code):
    """A yearly Our World in Data series for one country code (OWID_WRL is the world)."""
    rows = csv.DictReader(io.StringIO(get(f'https://ourworldindata.org/grapher/{chart}.csv?v=1&csvType=full&useColumnShortNames=true')))
    names = {c.lower(): c for c in rows.fieldnames}
    column = next(c for c in rows.fieldnames if c.lower() not in ('entity', 'code', 'year', 'owid_region'))
    print('column', chart, column, 'from', rows.fieldnames, code)
    return [(r[names['year']] + '-01-01', round(float(r[column]), 2)) for r in rows if r[names['code']] == code and r[column]]

def vdem(code):
    """V-Dem liberal democracy index (0 to 1), via Our World in Data."""
    rows = csv.DictReader(io.StringIO(get('https://ourworldindata.org/grapher/liberal-democracy-index.csv?v=1&csvType=full&useColumnShortNames=true')))
    column = next(c for c in rows.fieldnames if 'libdem' in c and 'low' not in c and 'high' not in c)
    key = next(c for c in rows.fieldnames if c.lower() == 'code')
    return [(r[rows.fieldnames[2]] + '-01-01', round(float(r[column]), 3)) for r in rows if r[key] == code and r[column]]

def protest_coverage(query, mode='timelinevol'):
    """Monthly news from GDELT: the share of coverage (%) on a subject, or with mode timelinetone its average tone."""
    now = dt.datetime.now(dt.timezone.utc)
    url = 'https://api.gdeltproject.org/api/v2/doc/doc?' + urllib.parse.urlencode({'query': query, 'mode': mode, 'format': 'json',
        'startdatetime': f'{now.year - 2}0101000000', 'enddatetime': now.strftime('%Y%m%d%H%M%S')})
    for wait in (10, 45, 90):  # GDELT refuses rapid requests from shared servers
        time.sleep(wait)
        try:
            text = get(url)
            data = json.loads(text)['timeline'][0]['data']
            break
        except (OSError, ValueError, KeyError, IndexError) as e:
            error = f'{type(e).__name__} {str(e)[:60]}'
    else:
        raise RuntimeError(error)
    if not data:
        raise RuntimeError('GDELT returned no points')
    return monthly([(f"{p['date'][:4]}-{p['date'][4:6]}-{p['date'][6:8]}", p['value']) for p in data], lambda v: sum(v) / len(v))

def major_strikes():
    """Strikes and lockouts of 1,000 or more workers beginning each month (BLS WSU100)."""
    data = json.loads(get('https://api.bls.gov/publicAPI/v1/timeseries/data/WSU100'))['Results']['series'][0]['data']
    return sorted((f"{r['year']}-{r['period'][1:]}-01", float(r['value'])) for r in data if r['period'] != 'M13')

def profit_share():
    """After-tax corporate profits as a share of the whole economy."""
    gdp = dict(fred('GDP'))
    return [(d, round(v / gdp[d] * 100, 2)) for d, v in fred('CP') if d in gdp]

def robot_installations():
    # Entered by hand from the IFR World Robotics executive summaries (2025 and 2026 editions).
    return [('2024-01-01', 542076), ('2025-01-01', 603307)]

HERE = Path(__file__).parent
SEARCHES = json.loads((HERE / 'searches.json').read_text(encoding='utf-8'))
OUTLETS = json.loads((HERE / 'outlets.json').read_text(encoding='utf-8'))

SAME_STORY = 0.4      # share of shared words at which two headlines are the same story
REMEMBER_DAYS = 14    # a story shown on an earlier day stays out this long
STOP = set('a an and are as at be by for from has have how in into is it its new of on or says than that the their this to was what when why will with after amid over about more could would'.split())

def tokens(text):
    return {w for w in re.findall(r'[a-z0-9$%]+', text.lower()) if len(w) >= 3 and w not in STOP}

def same_story(a, b):
    return bool(a and b) and len(a & b) / len(a | b) >= SAME_STORY

def weight(outlet):
    rating = OUTLETS.get(outlet, '')
    for start, value in (('High', 3.0), ('Medium-high', 2.5), ('Medium', 1.5), ('Low', 0.3)):
        if rating.startswith(start):
            return value
    return 0.8

def search(query):
    url = 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': query + ' when:7d', 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'})
    items = []
    for it in ET.fromstring(get(url)).iter('item'):
        outlet = (it.findtext('source') or '').strip()
        title = it.findtext('title', '').removesuffix(' - ' + outlet)
        date = parsedate_to_datetime(it.findtext('pubDate')).date().isoformat()
        if title.startswith('Breaking News'):  # a site's front page, not a story
            continue
        items.append({'title': title, 'outlet': outlet, 'date': date, 'url': it.findtext('link'), 'search': query})
    return items

def cluster(items):
    """Merge headlines about the same story. The best-rated outlet's version represents it."""
    groups = []
    for item in items:
        words = tokens(item['title'])
        group = next((g for g in groups if same_story(words, g['words'])), None)
        if group:
            group['items'].append(item)
        else:
            groups.append({'words': words, 'items': [item]})
    for g in groups:
        g['outlets'] = {i['outlet'] for i in g['items']}
        g['score'] = sum(weight(o) for o in g['outlets'])
        g['best'] = max(g['items'], key=lambda i: (weight(i['outlet']), i['date']))
    return groups

def stem(word):
    for end in ('ers', 'ing', 'er', 'ed', 'es', 's'):
        if word.endswith(end) and len(word) - len(end) >= 3:
            word = word[:-len(end)]
            break
    return word.rstrip('e') or word

def retelling(a, b):
    """Looser than same_story, for the few stories shown side by side: three shared word stems."""
    a, b = {stem(w) for w in a}, {stem(w) for w in b}
    shared = len(a & b)
    return shared >= 3 and shared / min(len(a), len(b)) >= 0.3

def merge_retellings(ranked):
    kept = []
    for g in ranked:
        match = next((k for k in kept if retelling(k['words'], g['words'])), None)
        if match:
            match['outlets'] |= g['outlets']
        else:
            kept.append(g)
    return kept

def pick(main_items, wider_items, seen, today):
    """"big": up to three most widely covered stories. "miss": two from the wider searches that few others carry."""
    old = [set(words) for day, words in seen if day < today]
    groups = [g for g in cluster(main_items + wider_items) if not any(same_story(g['words'], o) for o in old)]
    ranked = merge_retellings(sorted(groups, key=lambda g: (g['score'], g['best']['date']), reverse=True))
    groups = ranked
    # Only stories that several outlets carry count as big; a quiet week shows just the top one.
    big = [g for g in ranked if len(g['outlets']) > 1][:3] or ranked[:1]
    wider = {i['url'] for i in wider_items}
    rest = [g for g in groups if g not in big and len(g['outlets']) <= 2 and g['best']['url'] in wider and weight(g['best']['outlet']) >= 1.5]
    rest.sort(key=lambda g: (g['best']['date'], weight(g['best']['outlet'])), reverse=True)
    miss = []
    for g in rest:  # one per search first, so a single site cannot fill the list
        if g['best']['search'] not in {m['best']['search'] for m in miss}:
            miss.append(g)
        if len(miss) == 2:
            break
    out = {}
    for name, chosen in (('big', big), ('miss', miss)):
        out[name] = [dict(g['best'], outlets=len(g['outlets']), score=round(g['score'], 1)) for g in chosen]
    seen.extend([today, sorted(g['words'])] for g in big + miss)
    return out

def flag_overlap(smart):
    """A story picked under two trends stays under the first one and is tagged with the other."""
    kept = []  # (trend, story)
    for trend, lists in smart.items():
        if trend.startswith('q_'):
            continue
        for name, chosen in lists.items():
            stay = []
            for story in chosen:
                words = tokens(story['title'])
                first = next((s for t, s in kept if t != trend and retelling(words, tokens(s['title']))), None)
                if first:
                    if trend not in first.setdefault('also', []):
                        first['also'].append(trend)
                else:
                    stay.append(story)
                    kept.append((trend, story))
            lists[name] = stay

STATES = 'AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY'.split()
FIPS = dict(zip(STATES, '01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56'.split()))
AGO = (1, 3, 5, 10)  # years a map can be compared across

def fred_places(codes, retry=True):
    """Latest value and the value 1, 3, 5 and 10 years before it, for {place: FRED series id}."""
    now, past, dates = {}, {str(n): {} for n in AGO}, []
    places = list(codes)
    fetch = lambda group: list(csv.DictReader(io.StringIO(get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + ','.join(codes[c] for c in group)))))
    for i in range(0, len(places), 10):
        group = places[i:i + 10]
        try:
            batches = [(group, fetch(group))]
        except urllib.error.HTTPError:  # one missing series fails its whole batch, so ask one at a time
            batches = []
            for place in group:
                try:
                    batches.append(([place], fetch([place])))
                except urllib.error.HTTPError:
                    pass
        for members, rows in batches:
            for place in members:
                points = dict((r['observation_date'], float(r[codes[place]])) for r in rows if r.get(codes[place]) not in (None, '', '.'))
                if not points:
                    continue
                date = max(points)
                now[place] = points[date]
                dates.append(date)
                for n in AGO:
                    then = str(int(date[:4]) - n) + date[4:]
                    if then in points:
                        past[str(n)][place] = points[then]
        time.sleep(1)
    missing = [p for p in places if p not in now]
    if missing and retry:  # FRED can silently leave a series out of a combined download
        for place in missing:
            try:
                one = fred_places({place: codes[place]}, retry=False)
            except (OSError, ValueError):
                # Some states only publish this job count without seasonal adjustment (series id ending in N).
                if not codes[place].endswith(('MFG', 'INFO')):
                    continue
                try:
                    one = fred_places({place: codes[place] + 'N'}, retry=False)
                except (OSError, ValueError):
                    continue
            now.update(one[0]); dates.append(one[2])
            for n, values in one[1].items():
                past[n].update(values)
        print('still missing', [codes[p] for p in places if p not in now])
    if retry and len(now) < 0.6 * len(codes):
        raise ValueError(f'only {len(now)} of {len(codes)} places answered')
    if not dates:
        raise ValueError('no places answered')
    return now, past, max(dates)

def owid_countries(chart, lag=2):
    """Each country's newest finished year from an Our World in Data chart, and the years before it.
    Countries whose newest year is more than lag years behind the newest of all are left out."""
    rows = csv.DictReader(io.StringIO(get(f'https://ourworldindata.org/grapher/{chart}.csv?v=1&csvType=full&useColumnShortNames=true')))
    names = {c.lower(): c for c in rows.fieldnames}
    skip = ('entity', 'code', 'year', 'day', 'owid_region', 'time')
    column = next(c for c in rows.fieldnames if c.lower() not in skip and not any(w in c.lower() for w in ('_low', '_high', 'projection', 'region')))
    print('column', chart, column, 'from', rows.fieldnames)
    this_year = time.gmtime().tm_year
    series = {}
    for r in rows:
        year = int(r[names['year']])
        if len(r[names['code']]) == 3 and r[column] and year < this_year:  # a part year would look like a fall
            series.setdefault(r[names['code']], {})[year] = float(r[column])
    newest = max(max(v) for v in series.values())
    now, past = {}, {str(n): {} for n in AGO}
    for code, values in series.items():
        year = max(values)
        if year < newest - lag:
            continue
        now[code] = round(values[year], 3)
        for n in AGO:
            if year - n in values:
                past[str(n)][code] = round(values[year - n], 3)
    if len(now) < 5:
        raise ValueError(f'only {len(now)} countries in the data')
    return now, past, f'{newest}-01-01'

def states(pattern):
    return lambda: fred_places({s: pattern.format(st=s, fips=FIPS[s]) for s in STATES})

def countries(chart, lag=2):
    return lambda: owid_countries(chart, lag)

# Long-term government bond yields that FRED carries, by three-letter and two-letter country code.
BOND_COUNTRIES = dict(pair.split(':') for pair in 'AUS:AU AUT:AT BEL:BE CAN:CA CHL:CL CZE:CZ DNK:DK FIN:FI FRA:FR DEU:DE GRC:GR HUN:HU ISL:IS IRL:IE ISR:IL ITA:IT JPN:JP KOR:KR LUX:LU MEX:MX NLD:NL NZL:NZ NOR:NO POL:PL PRT:PT SVK:SK SVN:SI ESP:ES SWE:SE CHE:CH GBR:GB USA:US'.split())

FRED_HIGH = 'High: official statistics'
ACADEMIC = 'High: academic research data'
COMPILED = 'Medium-high: research compilation'
ESTIMATE = 'High: international agency figures'

def state_map(key, trend, metrics, name, unit, change, publisher, pattern, level=True, note='', rating=FRED_HIGH):
    return dict(id=key, trend=trend, metrics=metrics, name=name, unit=unit, change=change, level=level, note=note, geo='us', publisher=publisher,
                rating=rating, url='https://fred.stlouisfed.org/series/' + pattern.format(st='WA', fips='53'), fn=states(pattern))

def world_map(key, trend, metrics, name, unit, change, publisher, chart, rating=COMPILED, note='', lag=2):
    return dict(id=key, trend=trend, metrics=metrics, name=name, unit=unit, change=change, level=True, note=note, geo='world', publisher=publisher + ' via Our World in Data',
                rating=rating, url='https://ourworldindata.org/grapher/' + chart, fn=countries(chart, lag))

def drought_rows(area, aoi, start, end):
    """U.S. Drought Monitor: percent of each area in each drought level, one row per area per week."""
    text = get(f'https://usdmdataservices.unl.edu/api/{area}/GetDroughtSeverityStatisticsByAreaPercent?aoi={aoi}'
               f'&startdate={start.month}/{start.day}/{start.year}&enddate={end.month}/{end.day}/{end.year}&statisticsType=1').strip()
    rows = json.loads(text) if text.startswith('[') else list(csv.DictReader(io.StringIO(text)))
    out = []
    for row in rows:
        r = {k.lower(): v for k, v in row.items()}
        day = str(r['mapdate']).replace('-', '')[:8]
        out.append((r.get('stateabbreviation'), f'{day[:4]}-{day[4:6]}-{day[6:]}', float(r['d1'])))
    return out

def us_drought():
    """Share of the United States in moderate drought or worse, averaged by month."""
    today, rows = dt.date.today(), []
    for year in range(today.year - 11, today.year + 1):
        rows += drought_rows('USStatistics', 'us', dt.date(year, 1, 1), min(today, dt.date(year, 12, 31)))
        time.sleep(1)
    return monthly([(date, v) for _, date, v in rows], lambda v: round(sum(v) / len(v), 1))

def state_drought():
    """Each state's share in moderate drought or worse: this week and the same week 1, 3, 5 and 10 years before."""
    today = dt.date.today()
    def week(n):
        end = today - dt.timedelta(days=round(365.25 * n) + 3)
        try:
            rows = drought_rows('StateStatistics', ','.join(FIPS.values()), end - dt.timedelta(days=8), end)
        except (OSError, ValueError, KeyError):
            rows = []
        if len({s for s, _, _ in rows}) < 40:  # the service may want one state at a time
            rows = [r for code in FIPS.values() for r in drought_rows('StateStatistics', code, end - dt.timedelta(days=8), end)]
        latest = {}
        for state, date, v in sorted(rows, key=lambda r: r[1]):
            if state in FIPS:
                latest[state] = (v, date)
        if len(latest) < 40:
            raise ValueError(f'only {len(latest)} states answered')
        return {s: v for s, (v, _) in latest.items()}, max(d for _, d in latest.values())
    now, date = week(0)
    return now, {str(n): week(n)[0] for n in AGO}, date

# Sectors for the breakdown card: Federal Reserve production indexes, plus farming from the national accounts.
SECTORS = [('Farming, forestry and fishing', 'RVAAFH'), ('Mining', 'IPMINE'), ('Food and drink', 'IPG311A2S'), ('Chemicals', 'IPG325S'),
           ('Cars and parts', 'IPG3361T3S'), ('Aerospace and other transport', 'IPG3364T9S'), ('Computers and electronics', 'IPG334S'),
           ('Machinery', 'IPG333S'), ('Electrical equipment', 'IPG335S'), ('Primary metals', 'IPG331S'), ('Metal products', 'IPG332S'),
           ('Oil and coal products', 'IPG324S'), ('Plastics and rubber', 'IPG326S'), ('Wood', 'IPG321S'), ('Paper', 'IPG322S'),
           ('Furniture', 'IPG337S'), ('Textiles', 'IPG313A4S')]

def sectors(last, failed):
    out = []
    for name, code in SECTORS:
        try:
            points = dict(fred(code))
            date = max(points)
            change = {str(n): round((points[date] / points[then] - 1) * 100, 2) for n in AGO
                      if (then := str(int(date[:4]) - n) + date[4:]) in points}
            out.append({'name': name, 'code': code, 'date': date, 'change': change})
        except Exception as e:
            failed.append(f'sector {code}: {type(e).__name__} {str(e)[:60]}')
            out += [s for s in last if s['code'] == code]
    return out

# change: how two years are compared. "percent" for counts and indexes, "points" for percentages, "diff" for the rest.
MAPS = [
    state_map('state_unemployment', 'local', ['unemployment', 'wa_unemployment', 'seattle_unemployment'], 'Unemployment by state', '%', 'points', 'Bureau of Labor Statistics via FRED', '{st}UR'),
    state_map('state_house_prices', 'living', ['seattle_homes'], 'House prices by state', '', 'percent', 'Federal Housing Finance Agency via FRED', '{st}STHPI', level=False),
    state_map('state_hourly_pay', 'living', ['real_wages'], 'Hourly pay by state', ' USD', 'percent', 'Bureau of Labor Statistics via FRED', 'SMU{fips}000000500000003', note='Before inflation.'),
    state_map('state_income', 'inequality', ['real_wages'], 'Middle household income by state, after inflation', ' USD', 'percent', 'Census Bureau via FRED', 'MEHOINUS{st}A672N'),
    state_map('state_factory_jobs', 'industry', ['factory_jobs', 'wa_factory_jobs'], 'Factory jobs by state', 'k', 'percent', 'Bureau of Labor Statistics via FRED', '{st}MFG', level=False, note='A few states are not seasonally adjusted.'),
    state_map('state_info_jobs', 'ai_work', ['ai_info_jobs'], 'Information industry jobs by state', 'k', 'percent', 'Bureau of Labor Statistics via FRED', '{st}INFO', level=False, note='A few states are not seasonally adjusted.'),
    state_map('state_postings', 'ai_work', ['ai_software_jobs', 'openings'], 'Job postings by state (all jobs, Feb 2020 = 100)', '', 'percent', 'Indeed via FRED', 'IHLIDXUS{st}', note='All kinds of jobs, not only software.', rating='Medium-high: private data or research index'),
    state_map('state_population', 'demographics', ['us_pop_growth', 'wa_population', 'seattle_population'], 'Population by state', 'k', 'percent', 'Census Bureau via FRED', '{st}POP', level=False),
    state_map('state_farm_output', 'industry', ['farm_prices'], 'Farm, forestry and fishing output by state', ' M USD', 'percent', 'Bureau of Economic Analysis via FRED', '{st}AGRNQGSP', level=False, note='Before inflation, so prices are part of the change.'),
    state_map('state_factory_output', 'industry', ['factory_output'], 'Manufacturing output by state', ' M USD', 'percent', 'Bureau of Economic Analysis via FRED', '{st}MANNQGSP', level=False, note='Before inflation, so prices are part of the change.'),
    dict(id='state_drought', trend='climate', metrics=['drought_us'], name='Share of each state in drought', unit='%', change='points', level=True, note='Moderate drought or worse.', geo='us',
         publisher='U.S. Drought Monitor', rating=FRED_HIGH, url='https://droughtmonitor.unl.edu/', fn=state_drought),
    world_map('world_farm_share', 'industry', ['farm_prices', 'world_food_prices'], 'Farming as a share of each economy', '%', 'points', 'World Bank', 'agriculture-share-gdp', ESTIMATE, note='A few countries report late, so their number can be some years old.', lag=5),
    world_map('world_manufacturing', 'industry', ['factory_jobs', 'factory_output'], 'Manufacturing as a share of each economy', '%', 'points', 'World Bank', 'manufacturing-value-added-to-gdp', ESTIMATE, note='A few countries report late, so their number can be some years old.', lag=5),
    world_map('world_cereals', 'industry', ['farm_prices', 'world_food_prices'], 'Grain grown by country', ' t', 'percent', 'UN Food and Agriculture Organization', 'cereal-production', ESTIMATE),
    world_map('world_hunger', 'climate', ['hunger_world', 'world_food_prices'], 'Share of people who go hungry, by country', '%', 'points', 'UN Food and Agriculture Organization', 'prevalence-of-undernourishment', ESTIMATE, note='The source reports 2.5% for any country at or below that.'),
    world_map('world_unemployment', 'living', ['unemployment'], 'Unemployment by country', '%', 'points', 'ILO and World Bank', 'unemployment-rate', ESTIMATE),
    world_map('world_inflation', 'europe', ['inflation', 'euro_inflation'], 'Inflation by country', '%', 'points', 'IMF and World Bank', 'inflation-of-consumer-prices', ESTIMATE),
    world_map('world_wealth_top1', 'inequality', ['top1_share'], 'Wealth held by the top 1%, by country', '%', 'points', 'World Inequality Database', 'wealth-share-richest-1-percent', ACADEMIC),
    world_map('world_labor_share', 'inequality', ['labor_share'], "Workers' share of the economy by country", '%', 'points', 'International Labour Organization', 'labor-share-of-gdp', ESTIMATE, note='Many countries are missing or report late.', lag=5),
    world_map('world_robots', 'robots', ['robot_installations'], 'Industrial robots installed in a year', '', 'percent', 'International Federation of Robotics', 'annual-industrial-robots-installed'),
    world_map('world_oil', 'world', ['brent', 'commodities'], 'Oil production by country', ' TWh', 'percent', 'Energy Institute', 'oil-production-by-country'),
    world_map('world_fertility', 'demographics', ['fertility_world', 'fertility_us', 'fertility_china'], 'Births per woman by country', '', 'diff', 'United Nations', 'children-born-per-woman', ESTIMATE),
    world_map('world_over65', 'demographics', ['us_over65'], 'People 65 and over per 100 of working age', '', 'diff', 'United Nations', 'age-dependency-ratio-old', ESTIMATE),
    world_map('world_democracy', 'democracy', ['democracy_world', 'democracy_us', 'democracy_experts'], 'Liberal democracy score by country (0 to 1)', '', 'diff', 'V-Dem', 'liberal-democracy-index', 'Medium-high: academic expert survey'),
    world_map('world_renewables', 'climate', ['renewables_world', 'renewables_us'], 'Share of electricity from renewables', '%', 'points', 'Ember and Energy Institute', 'share-electricity-renewables'),
    world_map('world_co2', 'climate', ['co2'], 'Carbon dioxide emissions per person', ' t', 'percent', 'Global Carbon Project', 'co-emissions-per-capita', ACADEMIC),
    world_map('world_warming', 'climate', ['global_temp'], 'How much warmer than usual, by country', ' °C', 'diff', 'Copernicus ERA5', 'annual-temperature-anomalies', ACADEMIC, note='Compared with the 1991 to 2020 average. The world temperature graph uses 1951 to 1980, so its numbers are larger.'),
    world_map('world_conflict', 'wars', ['conflict_deaths'], 'Deaths in armed conflicts by where they happened', '', 'diff', 'Uppsala Conflict Data Program', 'deaths-in-armed-conflicts-by-country', 'High: academic conflict data'),
    world_map('world_military', 'wars', ['defense_spending'], 'Military spending as a share of the economy', '%', 'points', 'SIPRI', 'military-spending-as-a-share-of-gdp-sipri', ACADEMIC),
    dict(id='world_bond_yields', trend='markets', metrics=['treasury_10y'], name='10-year government bond yield by country', unit='%', change='points', level=True, note='Mostly richer countries; others are not in this data.',
         geo='world', publisher='OECD via FRED', rating=FRED_HIGH, url='https://fred.stlouisfed.org/series/IRLTLT01USM156N',
         fn=lambda: fred_places({c: f'IRLTLT01{two}M156N' for c, two in BOND_COUNTRIES.items()})),
]

def maps(last, failed):
    out = []
    for spec in MAPS:
        item = {k: v for k, v in spec.items() if k != 'fn'}
        try:
            item['values'], item['past'], item['date'] = spec['fn']()
            out.append(item)
        except Exception as e:
            failed.append(f"{spec['id']}: {type(e).__name__} {str(e)[:80]}")
            out += [m for m in last if m['id'] == spec['id']]
    return out

# What people are suddenly looking up. Both are free public feeds.
GOOGLE_TRENDS = 'https://trends.google.com/trending/rss?geo=US'
WIKI_TOP = 'https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/'
NOT_ARTICLES = ('Main_Page', 'Special:', 'Wikipedia:', 'Portal:', 'File:', 'Help:', 'Category:', 'Template:')
ADULT = re.compile(r'porn|xxx|xnxx|xvideos|onlyfans|\\bsex\\b', re.I)

def google_searches():
    """Google's fast-rising US searches, each with the first news story it lists."""
    out = []
    for it in ET.fromstring(get(GOOGLE_TRENDS)).iter('item'):
        found = {}
        for node in it.iter():
            found.setdefault(node.tag.split('}')[-1], (node.text or '').strip())
        term, url = found.get('title', ''), found.get('news_item_url', '')
        if term and not ADULT.search(term):
            out.append({'term': term, 'traffic': found.get('approx_traffic', ''), 'story': found.get('news_item_title', ''),
                        'outlet': found.get('news_item_source', ''), 'url': url if url.startswith('https://') else ''})
    return out[:10]

def wiki_day(day):
    return json.loads(get(WIKI_TOP + day.strftime('%Y/%m/%d')))['items'][0]['articles']

def wiki_views():
    """The most viewed English Wikipedia articles of the latest full day. New means not on the list a week before."""
    today = dt.datetime.now(dt.timezone.utc).date()
    try:
        day = today - dt.timedelta(days=1)
        top = wiki_day(day)
    except OSError:  # yesterday is not published yet
        day = today - dt.timedelta(days=2)
        top = wiki_day(day)
    before = {a['article'] for a in wiki_day(day - dt.timedelta(days=7))}
    rows = [a for a in top if not a['article'].startswith(NOT_ARTICLES) and not ADULT.search(a['article'])]
    return {'date': day.isoformat(), 'articles': [{'title': a['article'].replace('_', ' '), 'views': a['views'], 'new': a['article'] not in before,
            'url': 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(a['article'])} for a in rows[:10]]}

def trending(last, failed):
    out = {}
    for key, fn in (('google', google_searches), ('wikipedia', wiki_views)):
        try:
            out[key] = fn()
            if not out[key]:
                raise ValueError('empty')
        except Exception as e:
            failed.append(f'trending {key}: {type(e).__name__} {str(e)[:80]}')
            if last.get(key):
                out[key] = last[key]
    return out

def headlines(out_dir, result):
    state_file = out_dir / 'state.json'
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    today = dt.date.today().isoformat()
    oldest = (dt.date.today() - dt.timedelta(days=REMEMBER_DAYS)).isoformat()
    for key, spec in SEARCHES.items():
        found = {'main': [], 'wider': []}
        for kind in found:
            for query in spec[kind]:
                try:
                    found[kind] += search(query)
                except Exception as e:
                    result['failed'].append(f'{key} "{query}": {type(e).__name__}')
                time.sleep(1)
        if not found['main'] and not found['wider']:
            continue  # keep the old memory and show nothing rather than a false "no news"
        seen = [s for s in state.get(key, []) if s[0] >= oldest]
        result['smart'][key] = pick(found['main'], found['wider'], seen, today)
        result['news'][key] = sorted(found['main'], key=lambda x: x['date'], reverse=True)[:8]
        if key.startswith('q_'):  # an open question: the two newest results for each of its searches
            result['news'][key] = [n for q in spec['main'] for n in sorted((x for x in found['main'] if x['search'] == q), key=lambda x: x['date'], reverse=True)[:2]]
        state[key] = [list(x) for x in {(day, tuple(words)) for day, words in seen}]
    flag_overlap(result['smart'])
    state_file.write_text(json.dumps(state))

def spoken(result):
    """The smart filter's headlines alone, small enough to fetch and read aloud. Open questions are left out."""
    sections = {trend: [{'title': s['title'], 'outlet': s['outlet'], 'date': s['date'], 'lead': name == 'big'} for name in ('big', 'miss') for s in lists[name]]
                for trend, lists in result['smart'].items() if not trend.startswith('q_')}
    return {'fetched': result['fetched'], 'sections': sections, 'trending': result.get('trending', {})}

def main(out):
    out = Path(out)
    cutoff = '1990-01-01'
    result = {'fetched': dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes'), 'metrics': {}, 'news': {}, 'smart': {}, 'searches': SEARCHES, 'outlets': OUTLETS, 'failed': []}
    for key, fn in METRICS.items():
        try:
            result['metrics'][key] = [p for p in fn() if p[0] >= cutoff]
        except Exception as e:
            result['failed'].append(f'{key}: {type(e).__name__} {str(e)[:80]}')
        time.sleep(1)
    previous = json.loads(out.read_text()) if out.exists() else {}
    result['maps'] = maps(previous.get('maps', []), result['failed'])
    result['sectors'] = sectors(previous.get('sectors', []), result['failed'])
    result['trending'] = trending(previous.get('trending', {}), result['failed'])
    if previous:  # a source that fails today keeps its last numbers instead of going blank
        last = previous.get('metrics', {})
        for key in METRICS:
            if key not in result['metrics'] and key in last:
                result['metrics'][key] = last[key]
    headlines(out.parent, result)
    out.write_text(json.dumps(result))
    out.with_name('headlines.json').write_text(json.dumps(spoken(result), indent=1))
    print('metrics', {k: len(v) for k, v in result['metrics'].items()})
    print('smart', {k: (len(v['big']), len(v['miss']), [g['outlets'] for g in v['big']]) for k, v in result['smart'].items()})
    for m in result['maps']:
        print('map', m['id'], len(m['values']), m['date'], 'home', m['values'].get('WA', m['values'].get('USA')), 'range', min(m['values'].values()), max(m['values'].values()), 'past', {n: len(v) for n, v in m.get('past', {}).items()})
    print('sectors', [(x['code'], x['date'], x['change'].get('1')) for x in result['sectors']])
    print('new', {k: result['metrics'].get(k, [None])[-1] for k in ('bitcoin', 'ether', 'farm_prices', 'world_food_prices', 'hunger_world', 'drought_us', 'tone_inflation', 'tone_unemployment', 'tone_china', 'tone_protest')})
    print('trending', {k: len(v) for k, v in result['trending'].items()}, [x['term'] for x in result['trending'].get('google', [])][:5], [x['title'] for x in result['trending'].get('wikipedia', {}).get('articles', [])][:5])
    print('failed', result['failed'])

if __name__ == '__main__':
    main(sys.argv[1])
