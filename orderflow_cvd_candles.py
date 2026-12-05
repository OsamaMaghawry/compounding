"""Rebuild the owner's Oct 1 chart: 5-min NQ candles + 5-min cumulative-delta candles,
Globex session from 18:00 ET (CVD reset at 18:00), 3-bar zigzag swings labeled on both."""
import sys
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from orderflow_structure import structure

TF = int(sys.argv[1]) if len(sys.argv) > 1 else 5
END = sys.argv[2] if len(sys.argv) > 2 else '10:15'
SESSION = sys.argv[3] if len(sys.argv) > 3 else '2026-10-01'     # session date (Globex opens 18:00 the day before)
df = pd.read_csv('results/orderflow/nq_flow_1m_4days.csv')
df['ts'] = pd.to_datetime(df.time, unit='s', utc=True).dt.tz_convert('America/New_York')
start = (pd.Timestamp(SESSION) - pd.Timedelta(days=1)).strftime('%Y-%m-%d')
s = df[(df.ts >= f'{start} 18:00-04:00') & (df.ts < f'{SESSION} {END}-04:00')].sort_values('time').reset_index(drop=True)
s['d'] = s.buy - s.sell
s['cvd'] = s.d.cumsum(); s['cvd_o'] = s.cvd - s.d
s['cvd_h'] = s.cvd_o + s.hi.fillna(s.d.clip(lower=0)); s['cvd_l'] = s.cvd_o + s.lo.fillna(s.d.clip(upper=0))
s['cvd_h'] = s[['cvd_h', 'cvd', 'cvd_o']].max(axis=1); s['cvd_l'] = s[['cvd_l', 'cvd', 'cvd_o']].min(axis=1)
s['g'] = s.time // (60 * TF)
b = s.groupby('g').agg(ts=('ts', 'first'), o=('o', 'first'), h=('h', 'max'), l=('l', 'min'), c=('c', 'last'),
                       co=('cvd_o', 'first'), ch=('cvd_h', 'max'), cl=('cvd_l', 'min'), cc=('cvd', 'last')).reset_index(drop=True)
b.to_csv(f'results/orderflow/session_{SESSION}_{TF}m_bars.csv', index=False)
P = structure(b.h.values, b.l.values, b.c.values, b.o.values)
C = structure(b.ch.values, b.cl.values, b.cc.values, b.co.values)
print('Price swings:', [(str(b.ts[q[0]].strftime('%H:%M')), lb) for q, lb in zip(P[0], P[1])])

fig, ax = plt.subplots(2, 1, figsize=(18, 10), sharex=True, gridspec_kw=dict(height_ratios=[1, 1]))
x = np.arange(len(b))
for a, (o, h, l, c), (sw, lab, tr), name in [(ax[0], (b.o, b.h, b.l, b.c), P, 'NQ price'),
                                              (ax[1], (b.co, b.ch, b.cl, b.cc), C, 'Cumulative delta (reset 18:00)')]:
    up = c.values >= o.values
    col = np.where(up, '#26a69a', '#ef5350')
    a.vlines(x, l, h, color=col, lw=0.8)
    a.bar(x, np.abs(c - o).clip(lower=1e-9 + (h - l).max() * 0.002), bottom=np.minimum(o, c), color=col, width=0.7)
    e = c.ewm(span=21, adjust=False).mean(); a.plot(x, e, color='#e08a1e', lw=1.2, label='EMA 21')
    a.plot([q[0] for q in sw], [q[2] for q in sw], color='#1f6fd1', lw=1.0, alpha=0.8)
    for q, lb in zip(sw, lab):
        cl_ = '#138a36' if lb in ('HH', 'HL') else '#c0392b' if lb in ('LH', 'LL') else '#555'
        a.annotate(lb, (q[0], q[2]), textcoords='offset points', xytext=(0, 8 if q[3] == 'H' else -14),
                   ha='center', fontsize=8, color=cl_, weight='bold',
                   bbox=dict(boxstyle='square,pad=0.15', fc='white', ec=cl_, lw=0.6))
    # change in trend: where an uptrend/downtrend ends (break of the last HL / LH)
    lastlab = -99
    for t in range(1, len(tr)):
        if tr[t - 1] != 0 and tr[t] != tr[t - 1]:
            a.axvline(t, color='#1f3fa0', lw=0.9, ls='--')
            if t - lastlab < 12: continue
            lastlab = t
            a.annotate('trend change', (t, 1), xycoords=('data', 'axes fraction'), xytext=(3, -12),
                       textcoords='offset points', fontsize=7.5, color='#1f3fa0')
    for v, cc in ((1, '#2ecc71'), (-1, '#e74c3c')):
        a.fill_between(x, 0, 1, where=tr == v, transform=a.get_xaxis_transform(), color=cc, alpha=0.10, lw=0)
    a.set_title(f'{name} - Globex session {SESSION}, {TF}-min candles, 3-bar zigzag (green = uptrend, red = downtrend)',
                fontsize=10, loc='left'); a.grid(alpha=0.2)
hm = b.ts.dt.hour * 60 + b.ts.dt.minute
ticks = [i for i in x if hm[i] % 60 == 0]
ax[1].set_xticks(ticks); ax[1].set_xticklabels([f'{hm[i]//60}:00' for i in ticks])
fig.tight_layout(); out = f'results/orderflow/session_{SESSION}_{TF}m_to{END.replace(":", "")}.png'
fig.savefig(out, dpi=105); print(out, len(b), 'bars')
print('CVD swings:', [(str(b.ts[q[0]].strftime('%H:%M')), lb) for q, lb in zip(C[0], C[1])])
