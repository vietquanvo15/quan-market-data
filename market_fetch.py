import json, time, datetime, urllib.request, urllib.error, sys
import os
OUT = os.environ.get('MARKET_OUT', 'market.json')
NOW = int(time.time())
START = NOW - 3 * 365 * 86400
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

def vndirect(sym):
    j = get(f'https://dchart-api.vndirect.com.vn/dchart/history?resolution=D&symbol={sym}&from={START}&to={NOW}')
    if not j or j.get('s') not in (None, 'ok') or not j.get('t'):
        return []
    return [[t * 1000, o, h, l, c, v] for t, o, h, l, c, v in zip(j['t'], j['o'], j['h'], j['l'], j['c'], j['v'])
            if None not in (o, h, l, c)]

def yahoo(sym):
    j = get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=3y&interval=1d')
    r = (j or {}).get('chart', {}).get('result')
    if not r: return []
    r = r[0]; q = r['indicators']['quote'][0]; bars = []
    for i, t in enumerate(r.get('timestamp', [])):
        o, h, l, c = q['open'][i], q['high'][i], q['low'][i], q['close'][i]
        if None in (o, h, l, c): continue
        bars.append([t * 1000, o, h, l, c, q['volume'][i] or 0])
    return bars

import urllib.parse
SERIES = {
    'VNINDEX': lambda: vndirect('VNINDEX'),
    'VN30': lambda: vndirect('VN30'),
    'XAUUSD': lambda: yahoo('GC=F'),
    'BTCUSDT': lambda: yahoo('BTC-USD'),
    'USDVND': lambda: yahoo('VND=X'),
    'SPX': lambda: yahoo('^GSPC'),
}
result = {'updated': datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC'), 'series': {}}
report = {}
for code, fn in SERIES.items():
    try:
        bars = fn()
    except Exception as e:
        bars = []; report[code] = f'lỗi: {e}'
        time.sleep(3); continue
    if bars:
        result['series'][code] = {'bars': bars}
        report[code] = f'{len(bars)} phiên, đến {datetime.datetime.utcfromtimestamp(bars[-1][0]/1000).date()}'
    else:
        report.setdefault(code, 'không có dữ liệu')
    time.sleep(3)
# keep previous series that failed this run
try:
    old = json.load(open(OUT))
    for code in SERIES:
        if code not in result['series'] and code in old.get('series', {}):
            result['series'][code] = old['series'][code]
            report[code] += ' (giữ dữ liệu cũ)'
except Exception:
    pass
json.dump(result, open(OUT, 'w'), ensure_ascii=False)
for k, v in report.items(): print(k, '->', v)
