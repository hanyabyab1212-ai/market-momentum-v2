"""Refresh docs/quotes.json (index, FX and commodity closes). Independent of momentum.py."""
import json, math
import csv, io
from urllib.request import urlopen
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).parent / 'docs' / 'quotes.json'
NY, SH, TP, SE = 'America/New_York', 'Asia/Shanghai', 'Asia/Taipei', 'Asia/Seoul'
# menu: {card name: (Yahoo ticker, exchange zone, time the daily bar is final, format)}
T = {
 'us': {'다우존스': ('^DJI', NY, (16, 30), '{:,.2f}'), 'S&P500': ('^GSPC', NY, (16, 30), '{:,.2f}'),
        '나스닥': ('^IXIC', NY, (16, 30), '{:,.2f}'), '필라델피아 반도체': ('^SOX', NY, (16, 30), '{:,.2f}'),
        '미 국채 10년물': ('^TNX', NY, (16, 30), '{:.3f}%')},
 'cn': {'상하이종합': ('000001.SS', SH, (15, 30), '{:,.2f}'), '선전성분': ('399001.SZ', SH, (15, 30), '{:,.2f}'),
        '촹예반': ('399006.SZ', SH, (15, 30), '{:,.2f}'), '항셍': ('^HSI', SH, (16, 30), '{:,.2f}'),
        '대만 가권': ('^TWII', TP, (14, 0), '{:,.2f}')},
 'kr': {'코스피': ('^KS11', SE, (16, 0), '{:,.2f}'), '코스닥': ('^KQ11', SE, (16, 0), '{:,.2f}'),
        '원/달러': ('KRW=X', 'Europe/London', (23, 0), '{:,.1f}원')},
 'eco': {'달러인덱스': ('DX-Y.NYB', NY, (17, 30), '{:.2f}'), 'WTI': ('CL=F', NY, (17, 30), '${:,.2f}'),
         '브렌트유': ('BZ=F', NY, (18, 30), '${:,.2f}'), '미 10년 국채금리': ('^TNX', NY, (16, 30), '{:.3f}%'),
         '미 단기 국채금리(13주)': ('^IRX', NY, (16, 30), '{:.3f}%'),
         '미 소매판매': ('fred:RSAFS', SE, (0, 0), '${:,.1f}B'),
         '미 산업생산': ('fred:INDPRO', SE, (0, 0), '{:,.1f}'),
         '미 실업률': ('fred:UNRATE', SE, (0, 0), '{:.1f}%'),
         '미 비농업고용': ('fred:PAYEMS', SE, (0, 0), '{:,.0f}천명')},
}

def pick(rows, zone, final, now):
    """Last two finished closes from [(date, close)]; a bar still trading is ignored."""
    local = now.astimezone(ZoneInfo(zone))
    ok = [(d, c) for d, c in rows if c is not None and math.isfinite(c) and c > 0
          and (d < local.date() or (d == local.date() and local.time() >= time(*final)))]
    return ok[-2:] if len(ok) >= 2 else None

def fetch(ticker):
    import yfinance as yf
    h = yf.Ticker(ticker).history(period='1y', auto_adjust=False)
    return [(i.date(), float(c)) for i, c in h['Close'].items()]

def fetch_fred(series):
    url = f'https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}'
    with urlopen(url, timeout=20) as r:
        rows = csv.DictReader(io.TextIOWrapper(r, encoding='utf-8'))
        return [(datetime.strptime(x['observation_date'], '%Y-%m-%d').date(), float(x[series]))
                for x in rows if x[series] not in ('', '.')]

def fetch_series(ticker):
    return fetch_fred(ticker[5:]) if ticker.startswith('fred:') else fetch(ticker)

def build(old, now, get=fetch):
    cards, history, fresh = {}, {}, 0
    for menu, items in T.items():
        cards[menu] = dict(old.get('cards', {}).get(menu, {}))
        history[menu] = dict(old.get('history', {}).get(menu, {}))
        for name, (tick, zone, final, f) in items.items():
            try:
                rows = fetch_series(tick) if get is fetch else get(tick)
                two = pick(rows, zone, final, now)
                if not two: raise ValueError('not enough finished bars')
                (_, a), (d, b) = two
                pct = None if tick == '^TNX' else round((b / a - 1) * 100, 2)
                if pct is not None and abs(pct) > 25: raise ValueError(f'implausible move {pct}%')
                cards[menu][name] = [f.format(b), pct, d.isoformat()]; fresh += 1
                history[menu][name] = [[day.isoformat(), close] for day, close in pick(rows, zone, final, now)[-260:]]
            except Exception as e:
                print(f'keep previous {name}: {e}')
    return {'updated': now.astimezone(ZoneInfo(SE)).strftime('%Y-%m-%d %H:%M KST'), 'cards': cards, 'history': history}, fresh

if __name__ == '__main__':
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    new, fresh = build(old, datetime.now(ZoneInfo('UTC')))
    if not fresh: raise SystemExit('no quotes downloaded; file left unchanged')
    OUT.write_text(json.dumps(new, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'{fresh} quotes updated')
