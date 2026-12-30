"""Fetch public metrics and headlines into one JSON file. Stdlib only."""
import csv, io, json, sys, time, datetime as dt, urllib.parse, urllib.request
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
    'labor_share': ('PRS85006173', None),
    'china_imports': ('IMPCH', None),
    'china_exports': ('EXPCH', None),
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
NEWS = {
    'ai_work': 'AI replacing jobs layoffs automation',
    'living': 'wages cost of living inflation US',
    'inequality': 'wealth inequality redistribution tax policy',
    'china_tech': 'China US chips AI export controls rare earths',
    'robots': 'humanoid robots',
    'world': 'Iran war oil Strait of Hormuz trade truce',
    'power': 'Big Tech lobbying',
    'local': 'Seattle economy',
}

def headlines(query):
    url = 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': query + ' when:7d', 'hl': 'en-US', 'gl': 'US', 'ceid': 'US:en'})
    items = []
    for it in ET.fromstring(get(url)).iter('item'):
        outlet = (it.findtext('source') or '').strip()
        title = it.findtext('title', '').removesuffix(' - ' + outlet)
        date = parsedate_to_datetime(it.findtext('pubDate')).date().isoformat()
        items.append({'title': title, 'outlet': outlet, 'date': date, 'url': it.findtext('link')})
    return sorted(items, key=lambda x: x['date'], reverse=True)[:8]

def main(out):
    cutoff = '1990-01-01'
    result = {'fetched': dt.datetime.now(dt.timezone.utc).isoformat(timespec='minutes'), 'metrics': {}, 'news': {}, 'failed': []}
    for kind, table, fn in (('metrics', METRICS, lambda f: [p for p in f() if p[0] >= cutoff]), ('news', NEWS, headlines)):
        for key, arg in table.items():
            try:
                result[kind][key] = fn(arg)
            except Exception as e:
                result['failed'].append(f'{key}: {type(e).__name__}')
            time.sleep(1)
    with open(out, 'w') as f:
        json.dump(result, f)
    print('metrics', {k: len(v) for k, v in result['metrics'].items()}, 'news', {k: len(v) for k, v in result['news'].items()}, 'failed', result['failed'])

if __name__ == '__main__':
    main(sys.argv[1])
