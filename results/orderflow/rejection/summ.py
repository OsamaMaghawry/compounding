import sys,os,glob,pandas as pd
R='results/orderflow/rejection'
def ld(f): return pd.read_csv(f) if os.path.exists(f) and open(f).read().strip() else pd.DataFrame(columns=['session','pnl','level'])
rows=[]
for v in sys.argv[2:]:
    d=ld(f'{R}/{v}_trades.csv'); u=ld(f'{R}/{v}_unseen_trades.csv')
    g=d.groupby('session').pnl.sum()*2; c=g.cumsum()
    rows.append(dict(version=v,trades=len(d),win=f'{(d.pnl>0).mean():.0%}' if len(d) else '',usd34=round(2*d.pnl.sum()),per_trade=round(2*d.pnl.mean(),1) if len(d) else 0,
      days_pos=f'{(g>0).sum()}/{len(g)}',worst_day=round(g.min()) if len(g) else 0,maxdd=round((c.cummax().clip(lower=0)-c).max()) if len(c) else 0,
      unseen=round(2*u.pnl.sum()),unseen_n=len(u)))
r=pd.DataFrame(rows); r.to_csv(f'{R}/{sys.argv[1]}',index=False); pd.set_option('display.width',250); print(r.to_string(index=False))
