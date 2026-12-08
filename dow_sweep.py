import pandas as pd, numpy as np, itertools, structure_turn as TU, structure_dow as SD
B=TU.load(); G=pd.read_csv('results/structure_5s/big_trades_30.csv.gz'); G['ts']=pd.to_datetime(G.ts,utc=True).dt.tz_convert('America/New_York')
B=B.merge(G,on='ts',how='left').fillna({'bigb':0,'bigs':0})
DAYS={d:B[B.gday==d].reset_index(drop=True) for d in ('2026-06-01','2026-06-02','2026-06-03')}
hand=[('09:53','short'),('10:49','long'),('12:54','long'),('13:41','long')]
rows=[]
for big,pen,bub in itertools.product([False,True],[0,0.5,1.0],[0,'H2',60]):
    r=dict(big=big,pen=pen,bub=bub); tot=0; allg=[]
    for d,D in DAYS.items():
        T=SD.run(D,big=big,pen=pen,bub=0 if bub==0 else 1,bub_from='H2' if bub=='H2' else 'win') if bub!=60 else SD.run(D,big=big,pen=pen,bub=60,bub_from='win')
        g=T.groupby('entry').usd.sum() if len(T) else pd.Series(dtype=float); allg+=list(g.values)
        r[d[5:]]=f"{len(g)}/{(g>0).mean() if len(g) else 0:.0%}/{g.sum():+.0f}"; tot+=g.sum()
        if d=='2026-06-01' and len(T):
            e=T.drop_duplicates('entry'); m=0
            for hh,sd in hand:
                ht=pd.Timestamp(f'2026-06-01 {hh}').tz_localize('America/New_York')
                m+=int(((e.side==sd)&((e.entry-ht).abs()<=pd.Timedelta(minutes=5))).any())
            r['hand4']=m
    r['total']=round(tot); r['n']=len(allg); a=sorted(allg,reverse=True); r['no_top3']=round(sum(a[3:]))
    rows.append(r)
R=pd.DataFrame(rows); R.to_csv("results/structure_5s/dow/filter_sweep.csv", index=False); print(R.to_string(index=False))
