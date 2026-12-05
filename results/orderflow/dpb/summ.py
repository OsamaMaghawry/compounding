import glob,os,sys,pandas as pd
def st(fs):
    fs=[f for f in fs if os.path.exists(f) and open(f).read().strip()]
    if not fs: return (0,0,0,0,'-',0)
    d=pd.concat([pd.read_csv(f) for f in fs]); g=d.groupby('session').pnl.sum()*2; c=g.cumsum()
    return len(d), round(2*d.pnl.sum()), round(g.min()), round((c.cummax().clip(lower=0)-c).max()), f'{(d.pnl>0).mean():.0%}', round(2*d.pnl.mean(),1)
rows=[]
for v in sys.argv[2:]:
  for w in ['2h','all']:
    a=st(glob.glob(f'results/orderflow/dpb/{v}__{w}__*_trades.csv')); u=st([f'results/orderflow/unseen_oct12_15/{v}__{w}_trades.csv'])
    rows.append(dict(variant=v,window=w,trades=a[0],win=a[4],usd34=a[1],per_trade=a[5],worst_day=a[2],maxdd=a[3],unseen_usd=u[1],unseen_worst=u[2],unseen_maxdd=u[3]))
r=pd.DataFrame(rows); r.to_csv(sys.argv[1],index=False); pd.set_option('display.width',250); print(r.to_string(index=False))
