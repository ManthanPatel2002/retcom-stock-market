# Short-Term and Quantitative Traders: Larry Williams, Jim Simons (Renaissance)

## Summary
**Larry Williams** (b. 1942) is a short-term futures trader and indicator inventor (Williams
%R, Ultimate Oscillator, volatility breakout) who turned **$10,000 into ~$1.1m (11,376%)** in
the 1987 Robbins World Cup — a real-money contest record. **Jim Simons** (1938–2024), a
mathematician, founded **Renaissance Technologies**, whose **Medallion Fund** is the most
successful fund known: about **66% a year before fees and ~39% after fees, 1988–2018**
(Zuckerman). Williams shows what disciplined short-term patterns plus leverage can do (and how
fast drawdowns come); Simons shows the scientific, data-driven route — thousands of small,
statistically tested edges. Both are important for Retcom: our engine is closer to Simons's
method (test everything) than to chart folklore.

## Detailed explanation

### Larry Williams
**Biography**
- **[Fact]** Started trading in the 1960s; created **Williams %R** (1966/1973) and the
  **Ultimate Oscillator** (1985). Won the **1987 Robbins World Cup Championship of Futures Trading**
  with **11,376%** in 12 months; his daughter, actress Michelle Williams, won the 1997 contest
  (~1,000%). Books: *Long-Term Secrets to Short-Term Trading* (1999).
- **[Uncertain]** After the contest his account had large drawdowns; exact figures vary.
**Style**: short-term (1–5 days) futures trading using volatility breakouts, day-of-week and
seasonal tendencies, COT (Commitments of Traders) data and market-structure swing points.
**Rules (from his books, code-ready)**
```
Volatility breakout (long): buy stop at open_t + k × (high_{t−1} − low_{t−1}),  k ≈ 0.5–0.7
                     (short): sell stop at open_t − k × range_{t−1}
Exit: first profitable open ("bailout exit") or after N days; money stop fixed in currency
Williams %R(14) = (HH14 − close) / (HH14 − LL14) × −100     # −80 to −100 oversold
Filter: trade only in direction of trend / favourable day-of-week / COT commercials positioning
Position size: contracts = (equity × risk_pct) / largest_historical_loss_per_contract
```
**Psychology**: "Losses are part of the game"; strict money management because leverage cuts
both ways.

### Jim Simons and Renaissance Technologies
**Biography**
- **[Fact]** MIT/Berkeley PhD mathematician; codebreaker at IDA (NSA work); chaired Stony Brook's
  maths department; Chern–Simons theory (1974). Founded **Monemetrics (1978)** → **Renaissance
  Technologies (1982)**. Medallion launched **1988**, closed to outsiders by 2005 (employees only).
  Retired as CEO 2010; died May 2024.
- **[Fact — reported]** Medallion: **66.1% a year before fees, 39.1% after fees, 1988–2018**
  (Zuckerman's appendix, *The Man Who Solved the Market*, 2019; WSJ excerpt 2 Nov 2019); fees 5%
  management + up to 44% performance. Medallion gained strongly in 2008 when markets crashed.
- **[Uncertain — disputed]** Academics question the compounding: Bradford Cornell calculated that the reported
  yearly gross returns would turn $100 (start of 1988) into ~$399m by end-2018; an arXiv paper (2024) argues compounded
  gross return was probably below 35% (the 66% is likely an average of yearly returns with
  capital regularly paid out). Medallion's figures are not public/audited.
**Method** **[Fact — from Zuckerman and interviews; details are secret]**
- Hire mathematicians, physicists, computer scientists — not finance people.
- Collect and **clean huge datasets** (historical prices back decades, plus other data).
- Look for **small, persistent, non-random patterns** (e.g., short-term reversion, intraday
  seasonality, cross-asset relationships), test statistically, combine thousands of signals in
  **one model**.
- Very **short holding periods** (from seconds to days), very many trades; **leverage** (reported
  ~12–20×); right only slightly more than half the time — "we're right 50.75% of the time"
  (Robert Mercer).
- Never override the model; model **execution costs** carefully; limit capacity (Medallion
  kept small, ~$10bn, returning profits to investors).
**Risk management**: diversification across thousands of positions, market-neutral exposure,
strict capacity limits; still suffered the **August 2007 quant crisis** losses (recovered).

## Formulas / examples (INR)
**Williams volatility breakout on Bank Nifty futures** (lot 30; illustrative):
```
yesterday high 52,400, low 51,800 → range 600; today open 52,000; k = 0.6
buy stop = 52,000 + 0.6 × 600 = 52,360 ; sell stop = 52,000 − 360 = 51,640
money stop ₹9,000 per lot (= 300 points × 30); exit at first profitable open
```
**Why a 50.75% edge works (law of large numbers)**: each trade wins or loses equal amount
`a`; expectancy = (0.5075 − 0.4925) × a = **0.015a**. Over n independent trades,
mean = 0.015·a·n, s.d. = a·√n → Sharpe-like ratio = 0.015√n:
- n = 100 → 0.15 (noise); n = 10,000 → 1.5; n = 100,000 → **4.7** — the edge appears only at
  very high trade counts with tiny costs.

## How to use it in trading/investing
- **[Strategy]** Williams's breakout and %R are simple, testable short-term rules — include
  them in the backtest library with full Indian costs (STT, stamp, slippage).
- **[Opinion]** Retail cannot copy Renaissance (data, execution, leverage, costs), but its
  **process** — hypothesis → clean data → out-of-sample tests → many small uncorrelated edges →
  cost-aware execution — is the right model for Retcom's engine (see
  [evidence and backtesting](../05-technical-analysis/evidence-and-backtesting.md)).
- Small edges die after costs: in India, intraday STT + charges ~0.03–0.05% per round trip
  must be beaten by the average trade.

## Common mistakes
- Treating contest returns (1 year, high leverage) as sustainable.
- Believing "quant" = a single magic indicator; Renaissance's edge is thousands of tested signals.
- Ignoring costs and capacity.

## Sources
- Williams, L. *Long-Term Secrets to Short-Term Trading* (1999; 2nd ed. 2011)
- Complete Trader's Edge — Larry Williams 11,376% record: https://completetradersedge.com/larry-williams-11376-percent-trading-record/
- Complete Trader's Edge — World Cup Trading Championships: https://completetradersedge.com/world-cup-trading-championships/
- Zuckerman, G. *The Man Who Solved the Market: How Jim Simons Launched the Quant Revolution* (2019)
- Wealth Management — Jim Simons built the best hedge fund ever: https://www.wealthmanagement.com/alternative-investments/jim-simons-built-the-best-hedge-fund-ever
- arXiv (2024) — analysis of Medallion's reported returns: https://arxiv.org/pdf/2405.10917v2
- Wikipedia — Jim Simons: https://en.wikipedia.org/wiki/Jim_Simons
- Wikipedia — Renaissance Technologies: https://en.wikipedia.org/wiki/Renaissance_Technologies
- Simons Foundation — About (founded by Jim and Marilyn Simons): https://www.simonsfoundation.org/about/
