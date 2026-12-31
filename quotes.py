"""Refresh docs/quotes.json (index, FX and commodity closes). Independent of momentum.py."""
import json, math, time as time_module
import csv, io
from urllib.request import urlopen, Request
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
 'eco': {
         '달러인덱스': ('DX-Y.NYB', NY, (17, 30), '{:.2f}'),
         'WTI': ('CL=F', NY, (17, 30), '${:,.2f}'),
         '미 10년 국채금리': ('^TNX', NY, (16, 30), '{:.3f}%'),
         '미 단기 국채금리(13주)': ('^IRX', NY, (16, 30), '{:.3f}%'),
         '미 CPI': ('fred:CPIAUCSL', SE, (0, 0), '{:,.1f}'),
         '미 근원 CPI': ('fred:CPILFESL', SE, (0, 0), '{:,.1f}'),
         '미 PCE 물가지수': ('fred:PCEPI', SE, (0, 0), '{:,.1f}'),
         '미 근원 PCE': ('fred:PCEPILFE', SE, (0, 0), '{:,.1f}'),
         '미 실업률': ('fred:UNRATE', SE, (0, 0), '{:.1f}%'),
         '미 비농업고용': ('fred:PAYEMS', SE, (0, 0), '{:,.0f}천명'),
         '미 소매판매': ('fred:RSAFS', SE, (0, 0), '${:,.1f}B'),
         '미 산업생산': ('fred:INDPRO', SE, (0, 0), '{:,.1f}')},
}

def pick(rows, zone, final, now):
    """Last two finished closes from [(date, close)]; a bar still trading is ignored."""
    local = now.astimezone(ZoneInfo(zone))
    ok = [(d, c) for d, c in rows if c is not None and math.isfinite(c) and c > 0
          and (d < local.date() or (d == local.date() and local.time() >= time(*final)))]
    return ok[-2:] if len(ok) >= 2 else None

def fetch(ticker):
    # Yahoo's chart endpoint keeps the updater self-contained; no local
    # yfinance installation is required on the GitHub Actions runner.
    end = int(time_module.time())
    start = end - 366 * 86400
    symbol = ticker.replace('^', '%5E')
    data = None
    for host in ('query1.finance.yahoo.com', 'query2.finance.yahoo.com'):
        try:
            url = f'https://{host}/v8/finance/chart/{symbol}?period1={start}&period2={end}&interval=1d&events=history'
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            data = json.loads(urlopen(req, timeout=30).read().decode('utf-8'))['chart']['result'][0]
            break
        except Exception:
            continue
    if data is None:
        raise RuntimeError(f'Yahoo chart unavailable: {ticker}')
    closes = data['indicators']['quote'][0]['close']
    return [(datetime.fromtimestamp(ts, ZoneInfo('UTC')).date(), float(close))
            for ts, close in zip(data['timestamp'], closes) if close is not None]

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
        previous_cards = old.get('cards', {}).get(menu, {})
        previous_history = old.get('history', {}).get(menu, {})
        # Drop retired indicators so the dashboard cannot keep displaying an
        # old, out-of-scope macro card after the indicator list changes.
        cards[menu] = {name: previous_cards[name] for name in items if name in previous_cards}
        history[menu] = {name: previous_history[name] for name in items if name in previous_history}
        for name, (tick, zone, final, f) in items.items():
            try:
                rows = fetch_series(tick) if get is fetch else get(tick)
                two = pick(rows, zone, final, now)
                if not two: raise ValueError('not enough finished bars')
                (_, a), (d, b) = two
                pct = None if tick == '^TNX' else round((b / a - 1) * 100, 2)
                if pct is not None and abs(pct) > 25: raise ValueError(f'implausible move {pct}%')
                cards[menu][name] = [f.format(b), pct, d.isoformat()]; fresh += 1
                # Keep the full finished daily series for the chart.  `pick()` is
                # intentionally limited to two rows for the change calculation;
                # using it here reduced every chart to two points.
                local = now.astimezone(ZoneInfo(zone))
                finished = [(day, close) for day, close in rows
                            if close is not None and math.isfinite(close) and close > 0
                            and (day < local.date() or (day == local.date() and local.time() >= time(*final)))]
                history[menu][name] = [[day.isoformat(), close] for day, close in finished[-260:]]
            except Exception as e:
                print(f'keep previous {name}: {e}')
    return {'updated': now.astimezone(ZoneInfo(SE)).strftime('%Y-%m-%d %H:%M KST'), 'cards': cards, 'history': history}, fresh

if __name__ == '__main__':
    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    new, fresh = build(old, datetime.now(ZoneInfo('UTC')))
    if fresh:
        OUT.write_text(json.dumps(new, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    elif not OUT.exists():
        raise SystemExit('no quotes downloaded and no previous file exists')
    # The quotes workflow runs independently from momentum.py. Re-apply the
    # daily presentation layer here so a quote-only refresh cannot restore the
    # old English labels or the broad macro card set.
    page = OUT.parent / 'index.html'
    if page.exists():
        html = page.read_text(encoding='utf-8')
        html = html.replace("const EN={'다우존스':'Dow Jones Industrial Average','S&P500':'S&P 500','나스닥':'Nasdaq Composite','필라델피아 반도체':'Philadelphia Semiconductor Index','상하이종합':'Shanghai Composite','선전성분':'Shenzhen Component','촹예반':'ChiNext','항셍':'Hang Seng','대만 가권':'Taiwan Weighted','코스피':'KOSPI','코스닥':'KOSDAQ'};", "const EN={'다우존스':'다우존스','S&P500':'S&P 500','나스닥':'나스닥','필라델피아 반도체':'필라델피아 반도체','상하이종합':'상하이종합','선전성분':'선전종합','촹예반':'창업판','항셍':'항셍','대만 가권':'대만 가권','코스피':'코스피','코스닥':'코스닥'};")
        html = html.replace("fetch(f,{cache:'no-store'})", "fetch(f+'?v='+Date.now(),{cache:'no-store'})")
        html = html.replace("function marketLabel(k){return k==='us'?['🇺🇸','미국','Overnight-Market','11:00~18:00']:k==='kr'?['🇰🇷','한국','Korea-Market','09:00~15:30']:['🇨🇳','중국','China-Market','10:30~16:00']}", "function marketLabel(k){return k==='us'?['🇺🇸','미국','Overnight-Market','11:00~18:00']:k==='kr'?['🇰🇷','한국','Korea-Market','09:00~15:30']:k==='cn'?['🇨🇳','중국','China-Market','10:30~16:00']:['🌐','경제 전반','Macro-Market','핵심 매크로·물가·고용']}")
        html = html.replace("let dailyCards=d.cards||[];if(k==='eco'&&Q&&Q.cards&&Q.cards.eco){const seen=new Set(dailyCards.map(x=>x[0]));dailyCards=dailyCards.concat(Object.entries(Q.cards.eco).filter(([n])=>!seen.has(n)).map(([n,v])=>[n,v[0],v[1],v[2]+' 기준',v[2],null]))}", "let dailyCards=d.cards||[];if(k==='eco'&&Q&&Q.cards&&Q.cards.eco){dailyCards=Object.entries(Q.cards.eco).map(([n,v])=>[n,v[0],v[1],v[2]+' 기준',v[2],null]);el('asof').textContent=`최신 발표·종가 기준 · 정리 ${Q.updated||X.updated}`}")
        page.write_text(html, encoding='utf-8')
    print(f'{fresh} quotes updated')
