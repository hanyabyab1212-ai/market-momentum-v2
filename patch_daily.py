"""Apply the non-momentum daily presentation layer after momentum.py runs."""
from pathlib import Path

path = Path('docs/index.html')
html = path.read_text(encoding='utf-8')

old_en = "const EN={'다우존스':'Dow Jones Industrial Average','S&P500':'S&P 500','나스닥':'Nasdaq Composite','필라델피아 반도체':'Philadelphia Semiconductor Index','상하이종합':'Shanghai Composite','선전성분':'Shenzhen Component','촹예반':'ChiNext','항셍':'Hang Seng','대만 가권':'Taiwan Weighted','코스피':'KOSPI','코스닥':'KOSDAQ'};"
new_en = "const EN={'다우존스':'다우존스','S&P500':'S&P 500','나스닥':'나스닥','필라델피아 반도체':'필라델피아 반도체','상하이종합':'상하이종합','선전성분':'선전종합','촹예반':'창업판','항셍':'항셍','대만 가권':'대만 가권','코스피':'코스피','코스닥':'코스닥'};"
html = html.replace(old_en, new_en)
html = html.replace("fetch(f,{cache:'no-store'})", "fetch(f+'?v='+Date.now(),{cache:'no-store'})")
html = html.replace(
    "function marketLabel(k){return k==='us'?['🇺🇸','미국','Overnight-Market','11:00~18:00']:k==='kr'?['🇰🇷','한국','Korea-Market','09:00~15:30']:['🇨🇳','중국','China-Market','10:30~16:00']}",
    "function marketLabel(k){return k==='us'?['🇺🇸','미국','Overnight-Market','11:00~18:00']:k==='kr'?['🇰🇷','한국','Korea-Market','09:00~15:30']:k==='cn'?['🇨🇳','중국','China-Market','10:30~16:00']:['🌐','경제 전반','Macro-Market','핵심 매크로·물가·고용']}"
)
old_eco = "let dailyCards=d.cards||[];if(k==='eco'&&Q&&Q.cards&&Q.cards.eco){const seen=new Set(dailyCards.map(x=>x[0]));dailyCards=dailyCards.concat(Object.entries(Q.cards.eco).filter(([n])=>!seen.has(n)).map(([n,v])=>[n,v[0],v[1],v[2]+' 기준',v[2],null]))}"
new_eco = "let dailyCards=d.cards||[];if(k==='eco'&&Q&&Q.cards&&Q.cards.eco){dailyCards=Object.entries(Q.cards.eco).map(([n,v])=>[n,v[0],v[1],v[2]+' 기준',v[2],null]);el('asof').textContent=`최신 발표·종가 기준 · 정리 ${X.updated}`}"
html = html.replace(old_eco, new_eco)
path.write_text(html, encoding='utf-8')
