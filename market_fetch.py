import json, time, datetime, os, urllib.request, urllib.error, urllib.parse
OUT = os.environ.get('MARKET_OUT', 'market.json')
NOW = int(time.time())
UA = {'User-Agent': 'Mozilla/5.0'}

def get(url, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            if e.code == 429 and k < tries - 1:
                time.sleep(20 * (k + 1)); continue
            raise
    return None

def vndirect(sym, res, days):
    j = get(f'https://dchart-api.vndirect.com.vn/dchart/history?resolution={res}&symbol={sym}&from={NOW - days*86400}&to={NOW}')
    if not j or not j.get('t'): return []
    return [[t * 1000, o, h, l, c, v] for t, o, h, l, c, v in zip(j['t'], j['o'], j['h'], j['l'], j['c'], j['v'])
            if None not in (o, h, l, c)]

def yahoo(sym, interval, rng):
    j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range={rng}&interval={interval}')
    r = (j or {}).get('chart', {}).get('result')
    if not r: return []
    r = r[0]; q = r['indicators']['quote'][0]; bars = []
    for i, t in enumerate(r.get('timestamp', [])):
        o, h, l, c = q['open'][i], q['high'][i], q['low'][i], q['close'][i]
        if None in (o, h, l, c): continue
        bars.append([t * 1000, o, h, l, c, q['volume'][i] or 0])
    return bars

def to4h(h1):
    out, key, cur = [], None, None
    for b in h1:
        k = (b[0] // 1000) // (4*3600)
        if k != key:
            if cur: out.append(cur)
            key, cur = k, [b[0], b[1], b[2], b[3], b[4], b[5]]
        else:
            cur[2] = max(cur[2], b[2]); cur[3] = min(cur[3], b[3]); cur[4] = b[4]; cur[5] += b[5]
    if cur: out.append(cur)
    return out

SERIES = {
    'VNINDEX': dict(d=lambda: vndirect('VNINDEX', 'D', 1100), h1=lambda: vndirect('VNINDEX', '60', 60)),
    'VN30':    dict(d=lambda: vndirect('VN30', 'D', 1100), h1=lambda: vndirect('VN30', '60', 60)),
    'XAUUSD':  dict(d=lambda: yahoo('GC=F', '1d', '3y'), h1=lambda: yahoo('GC=F', '1h', '60d')),
    'BTCUSDT': dict(d=lambda: yahoo('BTC-USD', '1d', '3y'), h1=lambda: yahoo('BTC-USD', '1h', '60d')),
    'USDVND':  dict(d=lambda: yahoo('VND=X', '1d', '3y'), h1=lambda: yahoo('VND=X', '1h', '60d')),
    'SPX':     dict(d=lambda: yahoo('^GSPC', '1d', '3y'), h1=lambda: yahoo('^GSPC', '1h', '60d')),
}
result = {'updated': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC'), 'series': {}}
report = {}
prev = {}
try:
    prev = json.load(open(OUT)).get('series', {})
except Exception:
    pass
for code, fns in SERIES.items():
    entry = {}
    for key, fn in (('bars', fns['d']), ('h1', fns['h1'])):
        try:
            entry[key] = fn()
        except Exception as e:
            entry[key] = []; report[code + ' ' + key] = f'lỗi: {e}'
        time.sleep(3)
    if entry['h1']:
        entry['h4'] = to4h(entry['h1'])
    if entry.get('bars'):
        result['series'][code] = entry
        last = datetime.datetime.fromtimestamp(entry['bars'][-1][0]/1000, datetime.timezone.utc).date()
        report[code] = f"D {len(entry['bars'])} phiên đến {last}; H1 {len(entry.get('h1', []))}; H4 {len(entry.get('h4', []))}"
    elif code in prev:
        result['series'][code] = prev[code]
        report[code] = 'lỗi, giữ dữ liệu cũ'
    else:
        report[code] = 'không có dữ liệu'
json.dump(result, open(OUT, 'w'), ensure_ascii=False)
for k, v in report.items(): print(k, '->', v)
