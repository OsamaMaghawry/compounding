"""Contract sizing by drawdown: more MNQ when the equity curve is near its high, fewer in a drawdown.
Trades of the 34 days + unseen Oct 12-15 in time order; a trade's size uses only the trades closed before it.
Rules (micros = MNQ):
  fixed N      : always N
  dd_step      : base B; DD from the equity high < LOW -> B+1 (or up to MAX with each $STEP of profit cushion);
                 DD > HIGH -> 1
  cushion      : 1 + floor(profit above start / STEP), capped at MAX; DD > HIGH -> back to 1"""
import os, sys, numpy as np, pandas as pd
R = 'results/orderflow/rejection'


def load(v):
    d = pd.concat([pd.read_csv(f'{R}/{v}_trades.csv'), pd.read_csv(f'{R}/{v}_unseen_trades.csv')])
    d['t'] = pd.to_datetime(d.entry, utc=True); return d.sort_values('t').reset_index(drop=True)


def replay(d, rule):
    eq = peak = 0.0; sizes, pnl = [], []
    for p in d.pnl.values * 2:                       # $ per MNQ
        dd = peak - eq; kind = rule[0]
        if kind == 'fixed': m = rule[1]
        elif kind == 'dd_step':
            _, base, low, high, mx = rule
            m = 1 if dd > high else (min(mx, base + 1) if dd < low else base)
        else:                                        # cushion
            _, step, high, mx = rule
            m = 1 if dd > high else int(min(mx, 1 + max(eq, 0) // step))
        sizes.append(m); pnl.append(m * p); eq += m * p; peak = max(peak, eq)
    d = d.assign(m=sizes, usd=pnl); g = d.groupby('session').usd.sum(); c = g.cumsum()
    return d, dict(total=round(d.usd.sum()), avg_micros=round(np.mean(sizes), 2), max_micros=max(sizes),
                   worst_day=round(g.min()), max_dd=round((c.cummax().clip(lower=0) - c).max()),
                   max_dd_trades=round((np.maximum.accumulate(np.r_[0, np.cumsum(pnl)]) - np.r_[0, np.cumsum(pnl)]).max()),
                   ratio=round(d.usd.sum() / max(1, (c.cummax().clip(lower=0) - c).max()), 2))


RULES = {'fixed 1': ('fixed', 1), 'fixed 2': ('fixed', 2), 'fixed 3': ('fixed', 3),
         'base 2, +1 if DD<$100, 1 if DD>$250': ('dd_step', 2, 100, 250, 3),
         'base 2, +1 if DD<$150, 1 if DD>$300': ('dd_step', 2, 150, 300, 3),
         '1 + 1 per $300 profit (max 4), 1 if DD>$250': ('cushion', 300, 250, 4),
         '1 + 1 per $500 profit (max 5), 1 if DD>$300': ('cushion', 500, 300, 5),
         '1 + 1 per $250 profit (max 5), 1 if DD>$200': ('cushion', 250, 200, 5)}
if __name__ == '__main__':
    V = {'risk_c60_b10_1R': 'max risk 60 pts, stop +10, 1R', 'risk_c60_b10_1.5R': 'max risk 60 pts, stop +10, 1.5R',
         'risk_c50_b0_part': 'max risk 50 pts, half at 1R (previous best)'}
    rows = []
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    fig, axs = plt.subplots(1, len(V), figsize=(19, 5.5), sharey=True)
    for ax, (v, nm) in zip(axs, V.items()):
        d = load(v)
        for rn, rule in RULES.items():
            dd, s = replay(d, rule); rows.append(dict(model=nm, sizing=rn, trades=len(d), **s))
            if rn in ('fixed 1', 'fixed 2', 'base 2, +1 if DD<$150, 1 if DD>$300', '1 + 1 per $300 profit (max 4), 1 if DD>$250'):
                ax.plot(dd.t, dd.usd.cumsum(), lw=1.5, drawstyle='steps-post', label=rn)
        ax.set_title(nm, fontsize=10); ax.grid(alpha=.2); ax.axhline(0, color='#888', lw=.8)
    axs[0].set_ylabel('$ (MNQ contracts as sized)'); axs[0].legend(fontsize=8); fig.autofmt_xdate()
    fig.suptitle('Contract sizing by drawdown, 34 days + unseen Oct 12-15 in time order'); fig.tight_layout()
    fig.savefig(f'{R}/equity_dd_sizing.png', dpi=110)
    r = pd.DataFrame(rows); r.to_csv(f'{R}/summary_dd_sizing.csv', index=False)
    pd.set_option('display.width', 250); print(r.to_string(index=False))
