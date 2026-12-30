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
}

def real_wages():
    pay = dict(yoy(fred('CES0500000003')))
    return [(d, round(((1 + pay[d] / 100) / (1 + p / 100) - 1) * 100, 2)) for d, p in yoy(fred('CPIAUCSL')) if d in pay]

def series(code, transform):
    return lambda: yoy(fred(code)) if transform == 'yoy' else fred(code)

METRICS = {key: series(*spec) for key, spec in SERIES.items()}
METRICS['real_wages'] = real_wages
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

def pick(main_items, wider_items, seen, today):
    """"big": up to three most widely covered stories. "miss": two from the wider searches that few others carry."""
    old = [set(words) for day, words in seen if day < today]
    groups = [g for g in cluster(main_items + wider_items) if not any(same_story(g['words'], o) for o in old)]
    ranked = sorted(groups, key=lambda g: (g['score'], g['best']['date']), reverse=True)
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
        state[key] = [list(x) for x in {(day, tuple(words)) for day, words in seen}]
    state_file.write_text(json.dumps(state))

def main(out):
    out = Path(out)
    cutoff = '1990-01-01'
    result = {'fetched': dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes'), 'metrics': {}, 'news': {}, 'smart': {}, 'searches': SEARCHES, 'outlets': OUTLETS, 'failed': []}
    for key, fn in METRICS.items():
        try:
            result['metrics'][key] = [p for p in fn() if p[0] >= cutoff]
        except Exception as e:
            result['failed'].append(f'{key}: {type(e).__name__}')
        time.sleep(1)
    headlines(out.parent, result)
    out.write_text(json.dumps(result))
    print('metrics', {k: len(v) for k, v in result['metrics'].items()})
    print('smart', {k: (len(v['big']), len(v['miss']), [g['outlets'] for g in v['big']]) for k, v in result['smart'].items()})
    print('failed', result['failed'])

if __name__ == '__main__':
    main(sys.argv[1])
