# What the user agreed / told me (NQ 5-second market structure) — never drop any item

Every new comment from the user is ADDED here. Nothing is removed or replaced without the user's explicit OK.
No rule change is made in code without the user's OK.

## 1. Swings (APPROVED: "Perfect. Now you start to understand.")
- 5-second chart only. Price, VWAP, delta only.
- Every turning point is marked: low, high, low, high, each labelled HH / LH / HL / LL.
- Ranked Dow-theory style: minor (every turning point), intermediate, major. Code: `structure_levels.py`.
- Delta has its own turning points, ranked the same way.
- Charts always show every high and low.

## 2. Strategy as the user gave it
- Buy only above VWAP, sell only below VWAP.
- Enter when the structure turns: double top or lower high / lower low (mirror for buys), with delta confirming.
- Risk $100-150 per trade. Stop beyond the swing. 2 contracts if the stop is small, 1 if large.
- Contract 1 exits at 1R. Contract 2 exits at 1.5R, or when the intermediate structure breaks.
- The user trades by hand, about 6-7 trades a day, and is profitable.

## 3. The user's marked entries ("this is the area we should act on; you start very far, very late")
- June 1, sell about 10:24-10:25: break of the 30,410 shelf right after top 30,421.75, delta breaking about -1,000. Later entry crossed out.
- June 1, buy about 13:36-13:37: the base break after bottom 30,569 (13:34). Later entry "NOT".

## 4. The user's own trades (DeltaMint replay, June 1; read-only)
- 9:53 short +$261, 10:49 long +$148, 12:54 long +$99, 13:41 long +$112, 14:51 short -$13, 15:50 short +$21
  (plus overnight trades). File: `results/structure_5s/hand/`.

## 5. When NOT to enter (user's reasons)
- The bigger structure has not changed yet (still an uptrend with no LH / LL).
- Sideways; no clear HH / HL or LL / LH; no clear penetration of the range.
- Wide, choppy, extended, no clean pattern.

## 6. VWAP
- Best trades are prepared near VWAP.
- A trade far from VWAP must be really clear, low risk, and a continuation of a clear trend.

## 7. Continuation
- Trend, then sideways accumulation, then it starts to continue: valid.
- Delta does not have to make the same formation as price; it must do the normal thing (HH / HL in an uptrend, LH / LL in a downtrend).

## 8. Managing the trade
- If the stop is large, the user keeps it but watches the structure. If the structure changes before the stop hits,
  the user flattens manually: closes on the very first candle that closes below the new structure's low
  (when price and delta start turning the other way). About 50% of the time the stop is not hit when the entry was correct.
- The user trades the move; the entries are not supposed to split one move into several trades.

## 9. One rule
- It is ONE rule: higher highs and higher lows (and the opposite) on the 5-second market structure.
- It comes with many variations; items 3-8 are variations to understand, not separate strategies.
- The words "black line" / "grey line" are mine (my chart drawing), not the user's instructions.

## 10. When to act (user, on the Jun 1 10:12:15 test trade)
- Sell: high, then a normal correction low (the FIRST low), then a high lower than the previous high.
  Act once a candle CLOSES below that first low. Buy is the mirror.
- The test acted much later (on the next low after the third high): "this is too late".

## 11. Delta at the entry (user, Dec 8, on the 9:47-9:52 sell)
- Delta is read the same way as price: top, first low, lower high, then delta breaks its first low. That is the confirmation.
- On June 1 delta did exactly that with price: top 1,724 (9:47:40), first low 1,208 (9:49:55), lower high 1,401 (9:50:35),
  broke 1,208 on the same candle as price (9:51:30). The test missed it (it compared older delta highs) -> fixed.

## 12. No broadening delta (user, Dec 8, on the 10:19:50 short)
- Delta went from a higher high straight down to a lower low: that is a broadening pattern, not a turn. We don't take it.
- Delta must show: high, first low, a real lower high, then break the first low. Only then execute (price the same).
- How the test measures "real lower high" (my number, user can change it): the delta bounce is at least 1/3 of its
  drop from the top to the first low. 9:52 short: 193 of 516 (37%) -> real. 10:19:50 short: 78 of 489 (16%) -> not real.

## 13. Enter on the candle, not after the points are "confirmed" (user, Dec 8, on the 12:26 buy)
- Buy: low, then high, then higher low, then the candle CLOSES above the first high -> buy right there. Sell mirrors.
- The test was minutes late because it waited until its major points were confirmed (30,483.50 / 30,471.25 were
  only recognised at 12:26:15; the close above 30,483.50 was at 12:23:25). Now read live: `structure_live.py`.

## 14. Delta must confirm on the breakout candle (user, Dec 8)
- If delta is not confirming at the candle that breaks the first high, skip the trade and wait for another breakout
  of a new high (sell mirrors).

## 15. Major-sized points (user OK, Dec 8, on the 10:10:35 short)
- After the major top, the first low (and the lower high) must be real major moves, not 10-second wiggles:
  the first low takes back >= 1/3 of the leg into the top; same for delta on its own line. (1/3 is my number.)

## 16. Stop away from wicks (user, Dec 8)
- Put the stop where reaching it most probably means a NEW structure (so we exit earlier on better terms via item 8),
  never right above a small swing where a wick takes it. Test: stop 1 pt beyond the major top (sell) / bottom (buy).

## 17. Overfitting (user, Dec 8)
- Rules must be general, not fitted to June 1. Judge SETUPS (not P&L) on days we have not looked at.

## Parked
- Big-trade bubbles ("forget about the bubble for now").

## Standing
- Report results as "our test", never "the strategy". 5-second candles only. Show all turning points.

## Classic test (Dec 8, "one last time")
- Built `structure_classic.py`: one HH/HL rule, swings sized by 1 x 1-minute ATR, delta HH/HL + above its last high,
  stop a quarter swing beyond the higher low, 1R / 1.5R / structure exit. Settings fixed BEFORE results, never tuned.
- 18 days: 138 trades, 38% win, -$1,086 (without top 3: -$1,713), 7 of 18 days green. Results: `results/structure_5s/classic/`.
