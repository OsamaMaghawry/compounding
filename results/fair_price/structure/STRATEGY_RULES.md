# Fair-price structure fade - current rules (agreed Dec 8 2026)
Sessions (first 90 min): Tokyo 20:00 ET summer / 19:00 winter, London 03:00 ET (half risk), New York 09:30. In-line news: 60 min after release (rare).
1. Fair price = VWAP of the 60 minutes before the open.
2. Stretch: price moves > 2 ATR (14 x 15-min bars) away from fair.
3. Price structure: after the push extreme, a lower high (short) / higher low (long) confirmed by 2 one-minute candles each side,
   then a 1-min candle CLOSES through the swing low/high between the extreme and that lower high/higher low.
4. Cumulative delta (since the open) has also made its own lower high and broken its own swing low (mirror for longs).
5. Entry: next 1-min open.  Stop: beyond the lower high / higher low + 0.1 ATR (= 1R).  Skip if fair is < 1.5R away.
6. Target: 1.5R.  Management: when price reaches +1R, move the stop to HALFWAY (0.5R from entry).  Time exit 60 min after the window.
7. One trade per window.  Risk: $500 (London $250) for the MFFU 100K Pro evaluation.
Backtest Jun 1 - Dec 4 2026, 85 trades, at $250: 54% win, +$8,014, max DD $1,156; challenge sim at $500: 95% pass, ~9 weeks.
