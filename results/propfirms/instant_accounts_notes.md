# Instant-funded accounts: what we found (Dec 5–9, 2026)

## IQ Capital Instant (official figures from the user's screenshots, Dec 5)
- 50K: $2,000 drawdown; choose ONE mode: 0.5% per-trade loss cap ($250) OR $1,000 daily loss limit.
- 100K: $3,000 drawdown; $500 per-trade cap OR $1,500 daily limit.
- No profit target. 30% best-day consistency at payout. Payout every 10 days. 90% split.
- Fee $349 / $699; reset $299 / $599; up to 10 accounts. Position-loss mode only on dxFeed platforms.
- Drawdown type (end of day vs intraday) not shown on the page.
- User decision Dec 5: start with the 50K, lowest breach risk.

## Tradeify Lightning (review sites; Tradeify pages blocked from the cloud machine)
- 50K: $2,000 drawdown / $1,250 daily limit. 100K: $3,500 / $2,250 (accounts bought from Nov 23, 2026).
  150K: $5,000–5,250 / $3,000–3,750.
- End-of-day trailing drawdown. 20% best-day consistency at the first payout. 90% split.
- Bots only if you are the sole owner/developer; the same bot may not run at other firms.
- Copying your own trades between your own Tradeify accounts: allowed. Copying to OTHER firms: not addressed (ask in writing).

## Lucid LucidDirect (instant; not tested by us)
- Review sites: 20% consistency per payout cycle, payout caps about $1,000–3,500. Not confirmed on Lucid's own pages.

## Our test (locked order-flow model, 21 days, Dec 5)
- IQ 50K at $200–250 risk/trade: breach 1–4%. IQ 100K at $300: breach 1.5–3%, worst 10% of re-runs +$2,318.
- Tradeify 150K at $400: breach 0.2–0.6% (bigger drawdown).
- Consistency: best day was 32–36% of profit -> fails IQ's 30% (close) and Tradeify's 20% (far).
  Extra days needed before the first payout: about 25 on IQ vs about 40 on Tradeify.

## Dec 9: payout comparison, 50K, discretionary trading, all rules met (review sites, verify on dashboards)
| | Profit needed per payout | Cap per payout | You receive (90%) | Frequency |
|---|---|---|---|---|
| Tradeify Lightning | $3,000 first, then $2,000 (resets, no carry-over) | $2,000 (payouts 1-3), $2,500 (4+) | $1,800 then $2,250 | no minimum days (5-day cadence) |
| LucidDirect | $3,000 first, then $2,500 | $2,000 (1-3), $2,500 (4-5) | $1,800 then $2,250 | not confirmed |
| IQ Capital Instant | no goal; max 50% of profit | $1,500 | $1,350 (needs ~$3,000 profit) | every 10 active trading days |
Bottom line: Tradeify Lightning pays most per dollar earned and fastest; Lucid second; IQ last (lower cap, 10-day wait).
Copying: Tradeify help center (as quoted by third-party sites) allows copying between your own Tradeify accounts; copying from other firms is NOT addressed; bots across firms are banned. No Tradeify rules were pasted in this chat.

## Dec 10: copying between firms
- The screenshot the user remembered (Dec 6) is FundedNext's help page: FundedNext allows copying your own trades to/from other prop firms (same name, verified).
- Tradeify help "Group Trading / Copy Trading": only between accounts you own and manage; third-party copiers at your own risk. Funded Trader Agreement bans copying with any other person, allows your own accounts.
  Copying from another firm is not stated in what we could read; one search summary says a Tradeify blog post bans external copying (Tradeify site blocked from the cloud machine, not verified). Ask Tradeify chat.
- Copier setup: leader = smallest / most restricted account; bigger accounts follow at whole-number multipliers (e.g. Lightning 50K x1 leader, MFFU 100K x2).
- Dec 10 later search (official Tradeify text, as quoted by search results):
  - Help center: "Using a trade copier across your own accounts does not violate any Tradeify rules, provided every account trades in the same direction."
  - Funded Trader Agreement: "Holding a position in a Trader-Controlled Account opposite a position in an External Account constitutes hedging and is a breach" -> the agreement anticipates your own external accounts; only the opposite direction is banned.
  - Tradeify blog: "external copying" banned = signals / pass-your-challenge services.
  - Verdict: same-direction copying of your own manual trades from your own MFFU account looks allowed; never stated word for word.

## Dec 10 decision: copy setup
- Tradeify Lightning 50K switched to Tradovate by Tradeify support; Rithmic login still active too.
- MFFU DeepCharts (MFFU edition) only connects "dx feed prop" / demo feeds: no Tradovate or Rithmic, so Tradeify can't be traded there.
- Tradesyncer has no 0.5 multiplier.
- Decision: MFFU leads at 1:1 from DeepCharts; Tradeify follows through Rithmic (Tradesyncer tiles: DxFeed = MFFU leader, Rithmic = Tradeify follower), same direction.
- Later option: Tradeify leads (1 micro, Tradovate web DOM) and MFFU follows at 2x, with analysis in DeepCharts.

## Dec 10: Tradeify drawdown lock (verified)
- Tradeify help center, "Rules: Trailing Max Drawdowns" (https://help.tradeify.co/en/articles/10495897-rules-trailing-max-drawdowns), as quoted by search:
  on Sim Funded accounts the EOD trailing drawdown locks when the EOD balance exceeds the drawdown amount by $100, or immediately on a payout request, whichever comes first.
  Locked floor = starting balance + $100 (Lightning 50K: lock at EOD $52,100, floor $50,100). Never moves again.
- Payout requests can't be edited or cancelled; failing the account or dropping below payout thresholds before processing means the payout is denied.
