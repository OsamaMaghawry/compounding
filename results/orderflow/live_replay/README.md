# Live replay check (Dec 2026)

**1. Data layer** (`live/flow_stream.py`): raw Databento NQ trades fed one at a time, as a live feed delivers them.
Aug 4 - Dec 4 2026, 104 days, ~55M trades.
- 121,738 one-minute flow bars (o h l c v buy sell hi lo): **0 differences** from `nq_flow_1m_ext2.csv.gz`
- 349,098 big-trade prints (>= 10 lots; 92,871 of >= 20 lots, the model's size): **0 differences** from `nq_big_trades_10plus.csv.gz`
- 0 trades arrived after their minute had closed.

**2. Decisions** (`live/replay_decisions.py`): at every 2-min bar close of 73 sessions, the model code runs on ONLY the data
known at that moment (1-min bars and prints up to the close + the next bar's opening price), and records what the bot does then.
Compared with the backtest of the recommended model (`struct_00_trades.csv`) by `live/replay_compare.py`:
- 162 / 162 trades identical: entry bar, price, stop, target, size, exit bar, exit reason, P&L ($11,692.98 both)
- 0 phantom trades (the bot would have taken but the backtest did not), 0 trades that needed future data
- One live fix: `flip_setup` scanned bars only up to n-3; on live (growing) data that sees a FLIP one bar late.
  The live engine scans to the newest closed bar (n-2). With the fix, the one FLIP (Dec 4 12:20) enters on time.
