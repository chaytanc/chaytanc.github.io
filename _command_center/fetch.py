"""Fetch public metrics and headlines into one JSON file. Stdlib only."""
import csv, io, json, sys, time, datetime as dt, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'command-center/1.0'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode('utf-8')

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

METRICS = {
    'us_unemployment': lambda: fred('UNRATE'),
    'us_inflation': lambda: yoy(fred('CPIAUCSL')),
    'us_real_wages': real_wages,
    'us_layoffs': lambda: fred('JTSLDL'),
    'us_gas': lambda: fred('GASREGW'),
    'brent': lambda: fred('DCOILBRENTEU'),
    'wa_unemployment': lambda: fred('WAUR'),
    'seattle_unemployment': lambda: fred('SEAT653URN'),
    'seattle_prices': lambda: yoy(fred('CUURA423SA0')),
}
NEWS = {
    'economy': 'US economy inflation jobs',
    'jobs_ai': 'AI layoffs automation jobs',
    'energy_war': 'Iran Strait of Hormuz oil',
    'china_tech': 'China chips export controls rare earths robots',
    'politics': 'Congress White House 2028',
    'local': 'Seattle OR "Washington state" economy layoffs policy',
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
    cutoff = (dt.date.today() - dt.timedelta(days=3 * 365)).isoformat()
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
