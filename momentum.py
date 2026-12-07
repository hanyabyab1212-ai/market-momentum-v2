import argparse, itertools, json, math, os
from pathlib import Path
import numpy as np
import pandas as pd
BASE=Path(__file__).resolve().parent
META=pd.read_csv(BASE/'universe.csv').set_index('ticker').to_dict('index')
META_KR=pd.read_csv(BASE/'universe_kr.csv').set_index('ticker').to_dict('index')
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
        rows.append(dict(t=t,**META[t],rank=int(r[i]),score=float(s[i]),gap=float(gap),spy=float(s[i]-s[n]),change=float(change),change13=float(change13),rankchange=improve,returns=[float(one[t]),float(week[t]),float(month[t]),*a[i].tolist()],excess=(a[i]-a[n+1]).tolist(),segment=[float(O),float(M),float(R)],f3=int(f3[i]),f6=int(f6[i]),g3=float(g3),g6=float(g6),state=state,kind=kind,pattern=pattern,scope=scope,action=action,warnings=warnings,streak=streak,side=int(cur),up=up,down=down,history=arr[-52:,i].tolist(),scores=[float(h[1][i]) for h in hist[-52:]],cashhistory=[float(h[1][n+1]) for h in hist[-52:]],rankhistory=[int(h[2][i]) for h in hist[-52:]],contrib=contrib.tolist(),description=text))
    return dict(rows=rows,spy=float(s[n]),bil=float(s[n+1]),n=n,entry=en,hold=hold,dates=[str(x.date()) for x in ds[-52:]],breadth=[float((h[1][:n]>h[1][n+1]).mean()*100) for h in hist[-52:]])

def make_demo(tickers):
    rng=np.random.default_rng(2026); dates=pd.bdate_range(end='2026-12-04',periods=850); n=len(tickers); market=rng.normal(.00025,.008,len(dates)); x=rng.normal(0,.009,(len(dates),n))+market[:,None]*.65+rng.uniform(-.0007,.001,n)
    x[-75:,:]+=rng.uniform(-.0016,.0016,n); x[-20:,:]+=rng.uniform(-.001,.001,n); p=pd.DataFrame(100*np.exp(x.cumsum(axis=0)),index=dates,columns=tickers); p['SPY']=100*np.exp(market.cumsum()); p['BIL']=100*np.exp(np.arange(len(dates))*.00014); return p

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
    data={'demo':args.demo,'markets':{'us':us,'kr':kr}}
    out=Path(args.out) if args.out else BASE/('demo.html' if args.demo else 'docs/index.html'); out.parent.mkdir(parents=True,exist_ok=True); out.write_text((BASE/'template.html').read_text(encoding='utf-8').replace('__PAYLOAD__',json.dumps(data,ensure_ascii=False,allow_nan=False)),encoding='utf-8'); print(out)
if __name__=='__main__': main()
