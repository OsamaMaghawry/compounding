import sys, pandas as pd
import fair_price_challenge as C
W = [w for w in C.FP.windows() if w[0] in ('TOKYO', 'NEWS_INLINE')]
t = C.run(W, 'pre60', 2.0, 'R:1.5', 1, 'turn', .25, 1.5, None)
t.to_csv(sys.argv[1], index=False)
