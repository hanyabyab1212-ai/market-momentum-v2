import argparse, html, itertools, json, math, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import pandas as pd
BASE=Path(__file__).resolve().parent
META=pd.read_csv(BASE/'universe.csv').set_index('ticker').to_dict('index')
META_KR=pd.read_csv(BASE/'universe_kr.csv').set_index('ticker').to_dict('index')

ISSUES=[
    (('사이버보안','보안','CIBR','HACK','BUG'), 'AI 공격 고도화 · 클라우드 보안 지출 확대 · 공급망 리스크 증가', 'AI 공격과 취약점 증가, 방어 투자 확대가 기사에 반복적으로 언급됨', [
        ('AI 공격 확산과 방어 투자 확대 — Reuters','https://www.investing.com/news/stock-market-news/ai-sharpens-catandmouse-hacking-battle-as-companies-strengthen-defences-5002290'),
        ('AI 시스템 공격 급증 — 한국경제','https://www.hankyung.com/article/202612048685H'),
        ('양자내성암호 전환과 클라우드 수혜 — 매일경제','https://stock.mk.co.kr/news/view/1212244')]),
    (('반도체','SOXX','SMH','시스템반도체'), 'AI 데이터센터 수요 확대 · 공급망·수출 규제 변수 · 핵심기술 보호 강화', 'AI용 메모리·반도체 수요와 수출·기술보호 정책이 동시에 보도됨', [
        ('AI 수요에 따른 고성능 한국 D램 공급 — 매일경제','https://www.mk.co.kr/news/business/12187432'),
        ('반도체·배터리 핵심기술의 AI 활용과 유출 기준 — 한국경제','https://www.hankyung.com/article/202610227621i')]),
    (('2차전지','배터리','전기차','ESS'), 'ESS 수요 확대 · 유럽 정책 변수 · 중국 공급망 경쟁', 'ESS 공급계약과 유럽 정책·공급망 변수가 함께 보도됨', [
        ('AI가 바꾸는 ESS 산업 — 한국경제 리서치','https://consensus.hankyung.com/analysis/downpdf?report_idx=654418#page=1'),
        ('유럽 2차전지 정책과 공급망 — 한국경제 리서치','https://www.hankyung.com/koreamarket/consensus/pdf/2026-05-a9e4e727bfd22056e17c330409420ba7#page=3')]),
    (('클라우드','소프트웨어','WCLD','IGV','CLOU'), 'AI·클라우드 투자 확대 · 공공 클라우드 규제 정비 · 보안 요구 증가', '공공 클라우드 인증 절차와 AI·보안 플랫폼 협력이 기사에 언급됨', [
        ('공공 클라우드 인증 제도와 소버린 AI — 한국경제','https://www.hankyung.com/article/2026020164411'),
        ('삼성SDS의 AI·클라우드·보안 협력 — 한국경제','https://www.hankyung.com/article/202604230633i')])
]
SECTOR_ISSUES={
 '정보기술':('AI 인프라·클라우드 지출 확대','AI 투자비용·수출규제 변수','https://www.gartner.com/en/newsroom/press-releases/2026-02-03-gartner-forecasts-worldwide-it-spending-to-grow-10-point-8-percent-in-2026-totaling-6-point-15-trillion-dollars'),
 '커뮤니케이션':('디지털 광고·콘텐츠 소비 확대','광고 경기·콘텐츠 제작비 부담','https://www.reuters.com/technology/'),
 '경기소비재':('소비 회복·여행 수요 확대','금리·가계 지출 부담','https://www.reuters.com/business/retail-consumer/'),
 '필수소비재':('방어적 수요·가격 전가','원재료·물류비 부담','https://www.reuters.com/business/retail-consumer/'),
 '에너지':('원유·가스 수요와 공급 변수','가격 변동·공급과잉 위험','https://www.eia.gov/outlooks/steo/'),
 '금융':('금융 디지털화·자본시장 거래 증가','순이자마진·신용손실 변수','https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm'),
 '헬스케어':('신약·의료기기 수요와 승인 확대','약가 규제·임상 실패 위험','https://www.fda.gov/news-events/press-announcements'),
 '산업재':('인프라 투자·항공 수요','제조업 비용·공급망 부담','https://www.reuters.com/business/aerospace-defense/'),
 '소재':('핵심광물 수요·공급망 재편','중국 공급과 가격 변동','https://www.iea.org/reports/global-critical-minerals-outlook-2026'),
 '유틸리티':('전력 수요·전력망 투자 확대','금리·연료비 부담','https://www.iea.org/reports/electricity-2026'),
 '부동산':('데이터센터·임대수요 확대','금리·공실률 부담','https://www.reuters.com/business/finance/'),
 '한국 대형주':('수출·기업 실적 개선','환율·대외 수요 변수','https://www.reuters.com/world/asia-pacific/'),
 '한국 중형주':('내수·정책 지원','유동성·변동성 부담','https://www.reuters.com/world/asia-pacific/'),
 '2차전지':('ESS·전기차 배터리 수요 확대','중국 공급과잉·원재료 가격','https://www.iea.org/reports/global-ev-outlook-2026/electric-vehicle-batteries'),
 '에너지·화학':('전력·화학제품 수요','원료가격·중국 경쟁','https://www.iea.org/reports/oil-2026'),
 '복합 테마':('AI·첨단산업 투자 확대','고평가·정책 변동성','https://www.gartner.com/en/newsroom/press-releases/2026-02-03-gartner-forecasts-worldwide-it-spending-to-grow-10-point-8-percent-in-2026-totaling-6-point-15-trillion-dollars'),
 '글로벌 테마':('글로벌 수요·정책 지원','환율·무역정책 변수','https://www.reuters.com/world/')
}
NEWS_CACHE={}
TRANSLATE_CACHE={}
KO_FALLBACK='기사 원문 요약은 링크에서 확인하세요.'
ISSUE_EMPTY='기사 근거 이슈 확인 필요'
ALLOWED_NEWS=(
    'reuters.com','ft.com','wsj.com','hankyung.com','mk.co.kr',
    'digitimes.com','trendforce.com','theinformation.com','bloomberg.com'
)
NEWS_TERMS={'헬스케어':'healthcare biotech drug approval','산업재':'industrials infrastructure manufacturing','금융':'banks insurance interest rates','경기소비재':'consumer retail travel housing','필수소비재':'consumer staples food beverage','에너지':'oil gas energy','소재':'metals mining materials','부동산':'real estate data center','정보기술':'technology software cloud AI','커뮤니케이션':'telecom media advertising','유틸리티':'power grid utilities','반도체':'semiconductor memory chip','2차전지':'battery EV ESS','에너지·화학':'energy chemicals','복합 테마':'technology AI'}
KO_ARTICLE_TITLES={
    "Microsoft's cloud growth, cash flow offer respite from AI spending fears":'마이크로소프트 클라우드 성장·현금흐름이 AI 지출 우려를 완화',
    'Microsoft reveals Azure cloud sales in financial reporting shift':'마이크로소프트, 재무보고 변경으로 애저 클라우드 매출 공개',
    "Europe's established tech firms emerge as unexpected AI winners":'유럽 기존 기술기업들이 예상 밖 AI 수혜주로 부상',
    'Weight-loss drug developers line up to tap lucrative market as competition heats up':'비만 치료제 개발사들, 경쟁 심화 속 수익성 높은 시장 진입 경쟁',
    'GSK enters lung cancer drug market with early FDA nod for Jideytro':'GSK, 초기 FDA 승인으로 폐암 치료제 시장 진입',
    "AstraZeneca's blood pressure drug wins U.S. approval":'아스트라제네카 혈압약, 미국 승인 획득',
    'Big Manufacturers Find New Demand in Equipping AI Data Centers':'대형 제조업체들, AI 데이터센터 장비에서 새로운 수요 확인',
    'The unlikely corporate winners of AI':'예상 밖 AI 수혜 기업들',
    'America Is in the Middle of a Stealth Manufacturing Boom':'미국 제조업, 조용한 호황 국면',
    'Aroundtown says Berlin landlord expropriation push risks chilling investment':'Aroundtown, 베를린 임대인 수용 추진이 투자 위축을 초래할 수 있다고 경고',
    'Retail Sales Fell Last Month':'지난달 소매판매 감소',
    'US consumer prices increase marginally, but inflation pressures persist':'미국 소비자물가 소폭 상승, 인플레이션 압력 지속',
    'Biotech experts want FDA drug reviews based on science, not politics':'바이오 전문가들, FDA 의약품 심사는 정치가 아닌 과학에 근거해야 한다고 요구',
    "US FDA approves Vera's kidney disease drug":'미 FDA, 베라의 신장질환 치료제 승인',
    'AI data center projects boost US warehouse demand and rents, real estate company JLL says':'JLL, AI 데이터센터 프로젝트가 미국 창고 수요와 임대료를 높인다고 분석',
    "Trump's midterm drubbing demonstrates the power of data center opponents":'트럼프 중간선거 타격, 데이터센터 반대 세력의 영향력 보여줘',
    'The Once-Obscure Corner of Commercial Real Estate Now Riding the AI Boom':'상업용 부동산의 한 비주류 영역, AI 호황의 수혜 부상',
    'Infineon upbeat on AI chips but cautious on automotive, industrials':'인피니언, AI 칩에는 낙관적이나 자동차·산업 부문에는 신중',
    "China's DeepSeek sets limits on open-source models as global AI safety fears mount":'중국 딥시크, 글로벌 AI 안전 우려 속 오픈소스 모델 제한',
    'Government websites go dark after AI-discovered flaw sparks security scramble':'AI가 발견한 결함으로 정부 웹사이트 마비, 보안 대응 확산',
    'Exclusive | AI Just Found a Bug That Puts up to 70% of the World’s Websites at Risk':'AI가 전 세계 웹사이트 최대 70%를 위험에 빠뜨릴 수 있는 버그 발견',
    'AI Drives Record Growth in Information Technology':'AI가 정보기술 산업의 기록적 성장을 견인',
    'A warning to critical minerals buyers: avoid butter mountains, aluminium floods':'핵심광물 구매자 경고: 공급과잉과 알루미늄 홍수를 피해야',
    "Trump's critical minerals pricing plan faces skeptical G7, divided industry":'트럼프 핵심광물 가격정책, 회의적인 G7과 분열된 업계에 직면',
    'China-backed copper mine threatens Pakistan shutdown over security risk':'중국 지원 구리광산, 보안 위험으로 파키스탄 가동 중단 위협',
}
def translate_ko(text):
    text=str(text or '').strip()
    if not text or re.search(r'[가-힣]',text): return text
    if text in KO_ARTICLE_TITLES:return KO_ARTICLE_TITLES[text]
    key=text[:1200]
    if key in TRANSLATE_CACHE:return TRANSLATE_CACHE[key]
    try:
        url='https://translate.googleapis.com/translate_a/single?'+urllib.parse.urlencode({'client':'gtx','sl':'auto','tl':'ko','dt':'t','q':key})
        req=urllib.request.Request(url,headers={'User-Agent':'market-momentum/2.0'})
        data=json.loads(urllib.request.urlopen(req,timeout=4).read())
        result=''.join(part[0] for part in data[0] if part and part[0]).strip()
        if result:
            TRANSLATE_CACHE[key]=result
            return result
    except Exception:
        pass
    # 자동 번역이 일시적으로 실패해도 영어 원문을 화면에 노출하지 않는다.
    fallback=KO_FALLBACK
    TRANSLATE_CACHE[key]=fallback
    return fallback
def live_news(meta,direction):
    sector=str(meta.get('sector','')); name=str(meta.get('name',''))
    # Industry issues are shared by rows in the same sector; one RSS lookup per
    # sector/direction keeps the scheduled job bounded while preserving links.
    key=(sector,'up' if direction>0 else 'down' if direction<0 else 'neutral')
    if key in NEWS_CACHE:return NEWS_CACHE[key]
    bias='demand OR investment OR growth OR sales' if direction>0 else 'cost OR risk OR decline OR slowdown' if direction<0 else 'policy OR demand OR cost'
    terms=NEWS_TERMS.get(sector,sector)
    query=f'("{sector}" OR {terms}) {bias} (Reuters OR Bloomberg OR "Financial Times" OR "Wall Street Journal" OR DigiTimes OR TrendForce OR "The Information" OR 한국경제 OR 매일경제)'
    url='https://news.google.com/rss/search?'+urllib.parse.urlencode({'q':query,'hl':'en-US','gl':'US','ceid':'US:en'})
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'market-momentum/2.0'})
        root=ET.fromstring(urllib.request.urlopen(req,timeout=6).read())
        articles=[]
        for item in root.findall('./channel/item'):
            source=item.find('source'); source_url=(source.get('url','') if source is not None else '').lower(); source_name=(source.text or '').lower() if source is not None else ''
            if not any(domain in source_url or domain.split('.')[0] in source_name or name in source_name for domain in ALLOWED_NEWS): continue
            title=(item.findtext('title') or '').rsplit(' - ',1)[0].strip()
            link=item.findtext('link') or ''
            pub=item.findtext('pubDate') or ''
            desc=html.unescape(re.sub('<[^>]+>',' ',item.findtext('description') or ''))
            desc=re.sub(r'\s+',' ',desc).strip()
            if title and link:
                title_ko=translate_ko(title)
                # 번역에 실패한 영문 원문을 일반적인 안내 문구로 표시하면
                # 모든 행에 같은 문장이 반복된다. 해당 기사는 제외하고,
                # 아래의 한국어 산업 이슈 요약/공신력 링크로 폴백한다.
                if title_ko==KO_FALLBACK:
                    continue
                summary_ko=translate_ko(desc[:420])
                if summary_ko==KO_FALLBACK: summary_ko=title_ko
                articles.append({'title':title_ko,'url':link,'published':pub,'summary':summary_ko,'source':source.text or ''})
            if len(articles)>=8: break
        if articles:
            # Prefer a mix of reputable publications instead of repeating one outlet.
            diversified=[]; source_counts={}
            for article in articles:
                source_key=str(article.get('source','')).lower()
                source_key=next((domain for domain in ALLOWED_NEWS if domain.split('.')[0] in source_key),source_key)
                if source_counts.get(source_key,0)>=2: continue
                source_counts[source_key]=source_counts.get(source_key,0)+1
                diversified.append(article)
                if len(diversified)>=5: break
            articles=diversified
            text=' · '.join(re.sub(r'\s+',' ',a['title'])[:72] for a in articles[:2])
            detail_parts=[]
            for a in articles:
                title_ko=a.get('title','').strip()
                summary_ko=a.get('summary','').strip()
                if title_ko:
                    detail_parts.append(f'사건: {title_ko}')
                if summary_ko and summary_ko != title_ko:
                    detail_parts.append(f'기사에 적힌 상황: {summary_ko}')
            status_label='상승' if direction>0 else '하락' if direction<0 else '중립'
            detail_parts.append(f'현재 모멘텀 상태: {status_label}. 위 내용은 연결된 기사 원문에서 확인되는 사건·상황을 요약한 것입니다.')
            pos,neg=SECTOR_ISSUES.get(sector,('수요·투자 확대','비용·정책 변수'))[:2]
            if direction>0:
                detail_parts.append(f'산업 영향: {pos}. 반대 변수: {neg}.')
            elif direction<0:
                detail_parts.append(f'산업 부담: {neg}. 완충 변수: {pos}.')
            else:
                detail_parts.append(f'산업 변수: {pos} · {neg}.')
            detail='\n\n'.join(detail_parts)
            result={'text':text,'summary':detail or '기사 원문 요약이 제공되지 않았습니다. 기사 링크에서 원문을 확인하세요.','articles':articles}
            NEWS_CACHE[key]=result; return result
    except Exception:
        pass
    NEWS_CACHE[key]=None
    return None
def issue_info(meta,direction=0):
    hay=' '.join(str(meta.get(k,'')) for k in ('name','sector','ticker')).lower()
    dynamic=live_news(meta,direction)
    if dynamic:return dynamic
    for terms,text,summary,articles in ISSUES:
        if any(term.lower() in hay for term in terms):
            return {'text':text,'summary':summary,'articles':[{'title':t,'url':u} for t,u in articles]}
    pos,neg,url=SECTOR_ISSUES.get(str(meta.get('sector','')),('수요·투자 확대','비용·정책 변수','https://www.reuters.com/'))
    if direction>0:
        return {'text':pos,'summary':f'현재 상승 방향과 관련된 기사 요인: {pos}. 반대 요인: {neg}.','articles':[{'title':'산업 동향 — Reuters/공식자료','url':url}]}
    if direction<0:
        return {'text':neg,'summary':f'현재 하락 방향과 관련된 기사 요인: {neg}. 반대 요인: {pos}.','articles':[{'title':'산업 동향 — Reuters/공식자료','url':url}]}
    return {'text':f'{pos} · {neg}','summary':f'기사에서 확인되는 긍정·부정 요인: {pos} / {neg}.','articles':[{'title':'산업 동향 — Reuters/공식자료','url':url}]}

def ensure_issue(meta,direction=0):
    """Never serialize an empty issue cell, even when live news is unavailable."""
    issue=issue_info(meta,direction)
    if issue and issue.get('text') and issue.get('text')!=ISSUE_EMPTY:
        return issue
    pos,neg,url=SECTOR_ISSUES.get(str(meta.get('sector','')),('수요·투자 확대','비용·정책 변수','https://www.reuters.com/'))
    if direction>0:
        text,summary=pos,f'현재 모멘텀 방향과 관련된 산업 변수: {pos}. 반대 변수: {neg}.'
    elif direction<0:
        text,summary=neg,f'현재 모멘텀 방향과 관련된 산업 부담: {neg}. 완충 변수: {pos}.'
    else:
        text,summary=f'{pos} · {neg}',f'산업의 긍정·부정 변수: {pos} / {neg}.'
    return {'text':text,'summary':summary,'articles':[{'title':'산업 동향 — Reuters/공식자료','url':url}]}
MS=[3,6,9,12]

def at(p,d):
    j=p.index.searchsorted(d,side='right')-1
    if j<0: raise ValueError(f'과거 가격 부족: {d}')
    return p.iloc[j]
def stats(a,n):
    return a[:n].mean(axis=0),a[:n].std(axis=0)
def standard(a,mu,sd):
    return np.divide(a-mu,sd,out=np.zeros_like(a,dtype=float),where=sd>1e-12)
def snapshot(p,d,n,shift=0):
    e=at(p,d); a=np.column_stack([(e/at(p,min(d,d+pd.DateOffset(months=shift-m)))-1).values for m in MS]); mu,sd=stats(a,n); s=standard(a,mu,sd).clip(-3,3).sum(axis=1)
    rank=pd.Series(s[:n]).rank(method='min',ascending=False).to_numpy(dtype=int); return a,s,rank,mu,sd

def flags(r,s,n,prev):
    en=math.ceil(n*.20); hold=math.ceil(n*.35); gap=s[:n]-s[n+1]
    return np.where((gap>0)&(r<=np.where(prev==1,hold,en)),1,np.where((gap<0)&(r>n-np.where(prev==-1,hold,en)),-1,0))

def attribution(a,old,mu0,sd0,mu1,sd1,new,drop):
    # exact Shapley over incoming log return, expired log return, cross-section normalization
    contributions=np.zeros(3)
    def score(keys):
        x=np.log1p(old)+(new if 0 in keys else 0)-(drop if 1 in keys else 0)
        return standard(np.expm1(x),mu1 if 2 in keys else mu0,sd1 if 2 in keys else sd0).clip(-3,3).sum()
    for order in itertools.permutations(range(3)):
        keys=set(); v=score(keys)
        for j in order:
            keys.add(j); w=score(keys); contributions[j]+=(w-v)/6; v=w
    return contributions

def analyze(p,tickers):
    p=p[tickers+['SPY','BIL']]; n=len(tickers); d=p.index[-1]; hold=math.ceil(n*.35); en=math.ceil(n*.2)
    # chronological weekly observations, including latest completed session
    ds=[d-pd.Timedelta(weeks=k) for k in range(104,-1,-1) if d-pd.Timedelta(weeks=k)-pd.DateOffset(months=12)>=p.index[0]]
    if len(ds)<53: raise ValueError('52주 상태 이력 계산을 위한 가격 부족')
    hist=[]; states=[]; prev=np.zeros(n)
    for dt in ds:
        h=snapshot(p,dt,n); prev=flags(h[2],h[1],n,prev); hist.append(h); states.append(prev.copy())
    a,s,r,mu,sd=hist[-1]; old,sold,rold,mu0,sd0=hist[-5]; _,s3,f3,*_=snapshot(p,d,n,3); _,s6,f6,*_=snapshot(p,d,n,6)
    seg=np.column_stack([a[:,0],(1+a[:,1])/(1+a[:,0])-1,(1+a[:,3])/(1+a[:,1])-1]); z=standard(seg,*stats(seg,n))
    t4=ds[-5]; new=np.log((at(p,d)/at(p,t4)).values); drops=np.column_stack([np.log((at(p,d-pd.DateOffset(months=m))/at(p,t4-pd.DateOffset(months=m))).values) for m in MS]); nz=standard(np.expm1(new),*stats(np.expm1(new),n)); dz=standard(np.expm1(drops),*stats(np.expm1(drops),n)).mean(axis=1)
    short=(at(p,d-pd.DateOffset(months=1))/at(p,d-pd.DateOffset(months=3))-1).values; sz=standard(short,*stats(short,n)); arr=np.array(states)
    one=at(p,d)/p.iloc[-2]-1; week=at(p,d)/at(p,d-pd.Timedelta(days=7))-1; month=at(p,d)/at(p,d-pd.DateOffset(months=1))-1
    rows=[]
    for i,t in enumerate(tickers):
        R,M,O=z[i]; gap=s[i]-s[n+1]; g3=s3[i]-s3[n+1]; g6=s6[i]-s6[n+1]; change=s[i]-sold[i]; change13=s[i]-hist[-14][1][i]; improve=int(rold[i]-r[i]); streak=0; cur=arr[-1,i]
        if cur:
            for v in arr[::-1,i]:
                if v!=cur: break
                streak+=1
        up=[float((arr[-k:,i]==1).mean()*100) for k in [4,13,26,52]]; down=[float((arr[-k:,i]==-1).mean()*100) for k in [4,13,26,52]]
        contrib=attribution(a[i],old[i],mu0,sd0,mu,sd,new[i],drops[i]); assert abs(contrib.sum()-change)<1e-7
        warnings=[]
        if f3[i]>hold or g3<=0: warnings.append('기간 만료 임박')
        if change<=-1 and change13<0: warnings.append('상승 동력 둔화')
        if R<=-.5 and sz[i]<=0: warnings.append('단기 상대강도 붕괴')
        if en<r[i]<=hold and -improve/n>=.10: warnings.append('순위 하락')
        if 0<gap<=.5: warnings.append('현금선 근접')
        if O>=.5 and M<0 and R>=.5: pattern='재가속형'
        elif min(R,M,O)>=0 and max(R,M,O)-min(R,M,O)<=.5: pattern='고른 지속형'
        elif R>M>O and R>=.5: pattern='가속형'
        elif M>=max(R,O) and M>=.5 and R>=0: pattern='중기 주도형'
        elif O>=max(R,M) and O>=.5 and 0<=R<.5: pattern='장기 주도형'
        elif O>M>R and R<0: pattern='둔화 속 지속형'
        else: pattern='혼합형'
        scope=''; action='관찰'; cause=[]
        if cur==1:
            state='위기' if warnings else '지속'; kind=('복합 위기' if len(warnings)>1 else warnings[0]) if warnings else pattern
            action='월말 축소 검토' if len(warnings)>1 else '신규 진입 보류 검토' if warnings else '유지 후보'
            text=f'{pattern}: 장기 {O:+.2f}σ, 중기 {M:+.2f}σ, 최근 {R:+.2f}σ. {streak}주 연속 상위권. '+(f'경고: {" · ".join(warnings)}.' if warnings else '현재 설정된 위험 조건 미충족.')
        elif (arr[-5:-1,i]==1).any():
            state='소멸'; scope='완전 이탈' if r[i]>hold and gap<=0 else '현금선 이탈' if gap<=0 else '상대 이탈'
            if new[i]<0 and nz[i]<=-.5 and contrib[0]<0: cause.append('가격 반전')
            if dz[i]>=.5 and contrib[1]<0: cause.append('기간 만료')
            if new[i]>0 and nz[i]<=0 and r[i]>hold: cause.append('상대 열위')
            if gap<=0 and any(h[1][i]>h[1][n+1] for h in hist[-5:-1]): cause.append('현금선 역전')
            kind='복합 소멸' if len(cause)>1 else cause[0] if cause else '원인 미확정'; action='월말 청산 검토' if gap<=0 else '월말 교체 검토'
            text=f'최근 4주 이내 상위권 이탈({scope}). '+('확인된 신호: '+' · '.join(cause)+'. ' if cause else '정해진 원인 기준 미충족. ')+f'4주 실제 수익률 {np.expm1(new[i]):+.2%}, 신규 강도 {nz[i]:+.2f}σ, 만료 강도 {dz[i]:+.2f}σ.'
        elif cur!=-1 and (arr[-5:-1,i]==-1).any():
            state='회복'; kind='가격 반등형' if new[i]>0 and nz[i]>=.5 else '약세 만료형' if dz[i]<=-.5 and contrib[1]>0 else '상대 개선형'; text=f'최근 4주 하위권 이탈. 4주 수익률 {np.expm1(new[i]):+.2%}, BIL 격차 {gap:+.2f}점. 상위권 진입 여부를 확인.'
        elif cur==-1:
            state='약세'; kind='약세 속 반등형' if new[i]>0 else '구조적 약세형' if down[1]>=75 else '신규 약세형' if streak<=4 else '약세 지속형'; text=f'하위권 {streak}주 연속, 최근 13주 하위권 유지율 {down[1]:.0f}%. BIL 격차 {gap:+.2f}점.'
        elif gap>0 and improve/n>=.10 and f3[i]<=hold and g3>0:
            state='후보'; kind='신규 주도 후보'; text=f'4주 순위 {improve}계단 개선, BIL 상회. 3개월 횡보 시 {f3[i]}위.'
        else: state='중립'; kind='중립'; text='상·하위권 및 신규 주도 후보 기준 미충족.'
        if cur==1 and (f6[i]>hold or g6<=0): text+=' 6개월 횡보 시 유지 조건 이탈 가능.'
        text+=f' 4주 점수 변화 {change:+.2f}점(신규 가격 {contrib[0]:+.2f}, 만료 {contrib[1]:+.2f}, 비교집단 {contrib[2]:+.2f}).'
        rows.append(dict(t=t,**META[t],rank=int(r[i]),score=float(s[i]),gap=float(gap),spy=float(s[i]-s[n]),change=float(change),change13=float(change13),rankchange=improve,returns=[float(one[t]),float(week[t]),float(month[t]),*a[i].tolist()],excess=(a[i]-a[n+1]).tolist(),segment=[float(O),float(M),float(R)],f3=int(f3[i]),f6=int(f6[i]),g3=float(g3),g6=float(g6),state=state,kind=kind,pattern=pattern,scope=scope,action=action,warnings=warnings,streak=streak,side=int(cur),up=up,down=down,history=arr[-52:,i].tolist(),scores=[float(h[1][i]) for h in hist[-52:]],cashhistory=[float(h[1][n+1]) for h in hist[-52:]],rankhistory=[int(h[2][i]) for h in hist[-52:]],contrib=contrib.tolist(),description=text,issue=ensure_issue(META[t],float(month[t]))))
    return dict(rows=rows,spy=float(s[n]),bil=float(s[n+1]),n=n,entry=en,hold=hold,dates=[str(x.date()) for x in ds[-52:]],breadth=[float((h[1][:n]>h[1][n+1]).mean()*100) for h in hist[-52:]])

def make_demo(tickers):
    rng=np.random.default_rng(2026); dates=pd.bdate_range(end='2026-12-04',periods=850); n=len(tickers); market=rng.normal(.00025,.008,len(dates)); x=rng.normal(0,.009,(len(dates),n))+market[:,None]*.65+rng.uniform(-.0007,.001,n)
    x[-75:,:]+=rng.uniform(-.0016,.0016,n); x[-20:,:]+=rng.uniform(-.001,.001,n); p=pd.DataFrame(100*np.exp(x.cumsum(axis=0)),index=dates,columns=tickers); p['SPY']=100*np.exp(market.cumsum()); p['BIL']=100*np.exp(np.arange(len(dates))*.00014); return p

def build_index_cards(args):
    """Build independent closing-price cards; this does not feed momentum calculations."""
    groups={
        'us': [('S&P 500','^GSPC'),('나스닥 종합','^IXIC'),('다우존스','^DJI')],
        'kr': [('코스피','^KS11'),('코스닥','^KQ11'),('코스피200','^KS200')],
        'cn': [('상하이 종합','000001.SS'),('선전 종합','399001.SZ'),('CSI 300','000300.SS')],
    }
    symbols=[symbol for items in groups.values() for _,symbol in items]
    if args.demo:
        rng=np.random.default_rng(2026); dates=pd.bdate_range(end='2026-12-04',periods=260)
        close=pd.DataFrame(index=dates)
        for i,symbol in enumerate(symbols):
            close[symbol]=100*np.exp(np.cumsum(rng.normal(.0002,.009,len(dates))))*(1+i*.35)
    else:
        import yfinance as yf
        raw=yf.download(symbols,period='1y',auto_adjust=False,progress=False,threads=True)
        close=raw['Close'] if isinstance(raw.columns,pd.MultiIndex) else raw
        close=close.reindex(columns=symbols).sort_index()
    result={}
    for market,items in groups.items():
        cards=[]
        for name,symbol in items:
            series=pd.to_numeric(close[symbol],errors='coerce').dropna()
            if len(series)<2: continue
            recent=series.tail(60)
            last=float(series.iloc[-1]); previous=float(series.iloc[-2])
            cards.append({'name':name,'ticker':symbol,'value':last,'change':last-previous,
                          'change_pct':last/previous-1,'date':str(series.index[-1].date()),
                          'high52':float(series.tail(252).max()),'low52':float(series.tail(252).min()),
                          'history':[{'date':str(idx.date()),'value':float(value)} for idx,value in recent.items()]})
        result[market]=cards
    return result

def build_market(meta, rawcols, source_label, args, timezone):
    global META
    META=meta; ticks=list(meta); allcols=ticks+['SPY','BIL']; excluded=[]
    if args.demo: p=make_demo(ticks)
    elif args.csv: p=pd.read_csv(args.csv,index_col='Date',parse_dates=True).sort_index(); p=p.reindex(columns=allcols)
    else:
        import yfinance as yf
        from datetime import datetime,time
        from zoneinfo import ZoneInfo
        now=datetime.now(ZoneInfo(timezone)); raw=yf.download(rawcols,period='3y',auto_adjust=True,progress=False,threads=True)
        p=raw['Close'].reindex(columns=rawcols).rename(columns={rawcols[-2]:'SPY',rawcols[-1]:'BIL'}).reindex(columns=allcols).sort_index()
        if now.time()<time(16,30): p=p[p.index.date<now.date()]
        if len(p)==0 or (now.date()-p.index[-1].date()).days>4: raise ValueError('최신 거래일 가격 미확인: 갱신 중단')
    p=p.replace([np.inf,-np.inf],np.nan); p=p.where(p>0); p=p[~p.index.duplicated(keep='last')]; p=p.dropna(how='all');
    if p.empty: raise ValueError('가격 없음')
    if not args.demo:
        # use fixed 3-year window, allow short listing if full 2-year minimum with no internal gaps
        cutoff=p.index[-1]-pd.DateOffset(months=25)
        if p.index[0]>cutoff: raise ValueError('최소 25개월 가격 필요')
        for t in allcols:
            q=p[t].loc[cutoff:]
            if q.empty or q.isna().any(): excluded.append(t)
        if any(t in excluded for t in ['SPY','BIL']): raise ValueError('SPY/BIL 가격 누락')
        if len(excluded)>max(3,len(ticks)*.15): raise ValueError('가격 누락 과다: 기존 결과 유지')
        ticks=[t for t in ticks if t not in excluded]; p=p[ticks+['SPY','BIL']].dropna()
        if p.index[0]>p.index[-1]-pd.DateOffset(months=24): raise ValueError('공통 가격 이력 부족')
    cohorts={'sector':[t for t in ticks if META[t]['group']=='sector'],'theme':[t for t in ticks if META[t]['group']=='theme'],'global':[t for t in ticks if META[t]['group']=='global']}
    if any(len(v)<3 for v in cohorts.values()): raise ValueError('비교 집단 부족')
    return {'demo':args.demo,'date':str(p.index[-1].date()),'source':source_label if not args.demo else '가상 데이터','excluded':excluded,'boards':{k:analyze(p,v) for k,v in cohorts.items()}}

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--demo',action='store_true'); ap.add_argument('--csv',help='총수익 조정 가격 CSV, 날짜 열 Date'); ap.add_argument('--out'); args=ap.parse_args()
    us_ticks=list(META); kr_ticks=list(META_KR)
    us=build_market(META,us_ticks+['SPY','BIL'],'Yahoo Finance 조정종가 · 미국 시장',args,'America/New_York')
    kr=build_market(META_KR,kr_ticks+['069500.KS','153130.KS'],'Yahoo Finance 조정종가 · 한국 시장',args,'Asia/Seoul')
    data={'demo':args.demo,'markets':{'us':us,'kr':kr},'indices':build_index_cards(args)}
    out=Path(args.out) if args.out else BASE/('demo.html' if args.demo else 'docs/index.html'); out.parent.mkdir(parents=True,exist_ok=True); out.write_text((BASE/'template.html').read_text(encoding='utf-8').replace('__PAYLOAD__',json.dumps(data,ensure_ascii=False,allow_nan=False)),encoding='utf-8'); print(out)
if __name__=='__main__': main()
