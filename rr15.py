"""1.5 : 1 reward/risk versions of the fair-price challenge model (user, Dec 8).  Exits: R:1.5 fixed target, or 'fair' with the
fair price >= 1.5R away.  Stops: buffer 0.25 / 0.1 ATR beyond the extreme, optional cap on risk (<= 1 ATR)."""
import itertools, os, pandas as pd
import fair_price_challenge as C
tag = os.environ['TAG']; months = ('06', '07', '08', '09', '10') if tag == 'tune' else ('11', '12')
W = C.FP.windows(); res = []
SES = {'TK+NY+news': ('TOKYO', 'NY', 'NEWS_INLINE'), 'TK+news': ('TOKYO', 'NEWS_INLINE'), 'all4': ('TOKYO', 'LONDON', 'NY', 'NEWS_INLINE')}
for (sn, ss), fair, K, entry, ex, buf, cap in itertools.product(SES.items(), ('open', 'pre60'), (1.0, 1.5, 2.0), ('turn', 'div'), ('R:1.5', 'fair'), (.25, .1), (None, 1.0)):
    t = C.run([w for w in W if w[0] in ss], fair, K, ex, 1, entry, buf, 1.5, cap)
    r = dict(sessions=sn, fair=fair, K=K, entry=entry, exit=ex, buf=buf, cap=cap); r.update(C.stats(t, months)); res.append(r)
R = pd.DataFrame(res); R.to_csv(f'results/fair_price/challenge/rr15_{tag}.csv', index=False)
