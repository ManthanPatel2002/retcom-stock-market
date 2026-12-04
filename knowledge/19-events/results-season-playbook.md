# Results Season Playbook — Surprises, Reactions, Drift, Options Around Results

## Summary
Quarterly results are the most important scheduled stock-specific events. The price reacts
to **results versus expectations** (consensus and the "whisper"), the **quality** of the
beat (revenue- and margin-led beats beat tax- and other-income-led ones) and the **guidance
or commentary**. Not to the absolute numbers. Three tradable effects are documented in many
markets: the **announcement-day gap**, **post-earnings announcement drift (PEAD)** (stocks
keep moving in the direction of the surprise for weeks) and **IV crush** in options. How to
read results is covered in [quarterly results](../03-fundamental-analysis/quarterly-results.md),
and PEAD's rank in the [strategy comparison](../05-technical-analysis/strategy-comparison.md).
This file gives the code-ready playbook.

## Detailed explanation

### 1. Timeline per company
```
T−10..T−2 : board-meeting intimation (LODR Reg. 29) → event table
T−5..T−1  : pre-results drift; options IV rises (term structure kinks)
T (after market or intraday) : results filed on exchange; press release, investor presentation
T+1       : gap; earnings call (same day or next) — commentary moves the stock again
T+1..T+60 : drift period; analysts revise estimates (revisions themselves move prices)
```

### 2. Surprise measures (code-ready)
```
surprise_pct(metric)  = (actual − consensus) / |consensus| × 100     # metric ∈ {revenue, EBITDA, PAT}
SUE (no consensus)    = (EPS_q − EPS_{q−4}) / stdev(EPS_q − EPS_{q−4}, last 8 quarters)
margin_surprise_bps   = (EBITDA_margin_actual − EBITDA_margin_consensus) × 10,000
quality_flags: beat driven by other income / lower tax / one-off gain → downgrade quality
revenue_led_beat = revenue_surprise > 0 and margin_surprise ≥ 0
EAR (earnings announcement return) = cumulative abnormal return T to T+1 (market-adjusted)
```
**[Fact]** Consensus estimates are commercial data (Bloomberg, LSEG, FactSet; Trendlyne and
others in India). Without them, use SUE plus the reaction itself (EAR) as the surprise proxy.
PEAD studies show EAR captures the information well.

### 3. Reaction scoring **[Strategy — to backtest]**
| Pattern on T+1 | Reading | Action |
|---|---|---|
| Gap up > 1.5× average results-day move, closes in top 25% of range, volume > 3× avg | Strong positive surprise accepted | PEAD long candidate (enter T+1 close or T+2 above T+1 high) |
| Gap up, closes in bottom 25% of range | "Sell the news"; expectations were higher | No long; watch for failure |
| Gap down on a "beat" | Guidance/commentary or quality problem | Avoid long for 10 sessions |
| Gap down > 1.5× avg, closes near low, volume > 3× | Negative surprise | Avoid/short candidate (F&O stocks only) |
| Small move (< 0.5× avg) | In line | No event edge |
Historical results-day move per stock: `avg_abs_move = mean(|EAR|, last 8 results)`.

### 4. PEAD rule set (one version to test)
```
universe: Nifty 500, liquid
signal  : EAR(T..T+1) in top decile of all reporting stocks this season AND revenue_led_beat (if data)
entry   : T+2 open (avoid day-1 noise) ; or on break of T+1 high within 5 sessions
stop    : below T+1 low (the "results-day low"); size from this stop
exit    : 40–60 trading days, or close below 50-DMA, or the next results date (whichever first)
evidence: US PEAD weaker after 2000s; Indian evidence exists but magnitude varies by study [Uncertain]
```

### 5. Options around results
- **[Fact]** Implied event move ≈ ATM straddle (first expiry after results) × 0.8 / price
  ([IV file](../14-derivatives/implied-volatility.md)).
- Compare it with `avg_abs_move`: if implied > 1.3× historical, selling defined-risk premium
  (iron condor/fly) has historically had positive expectancy in many markets **[Opinion]**. If
  implied < 0.8× historical, buying the straddle is the candidate.
- Directional option buys into results suffer IV crush. Prefer debit spreads (crush affects
  both legs).

### 6. Management commentary scoring (manual or NLP later)
Score −2..+2 on: demand outlook, margin guidance, order book/pipeline, capex and capital
allocation, balance-sheet comments, tone vs last quarter. Change vs the previous quarter
matters more than level. Red flags: dropping guidance, changing KPIs reported, vague answers
on receivables or related parties.

### 7. Season-level signals
- Share of companies beating vs missing, and estimate revisions for Nifty EPS (FY+1). Upgrades >
  downgrades for 2 seasons = earnings upcycle → supports positional longs.
- Sector read-through: early reporters (IT services, banks) set expectations for peers.

## Formulas / examples (INR)
Stock ₹1,200; consensus PAT ₹410 crore, actual ₹455 crore (+11%); revenue +4% vs consensus;
EBITDA margin +120 bps → revenue-led, margin-led beat. T+1: opens ₹1,272 (+6%), closes ₹1,290,
day range ₹1,262–₹1,295 → close in top 15% of range; volume 4.2× → PEAD candidate. Its 8-quarter
average absolute results move is 3.5% → 7.5% move ≈ 2.1× average ✔. Entry T+2 above ₹1,295 at ₹1,297;
stop below T+1 low ₹1,262 → 1R = ₹35; position from risk budget; time exit 50 sessions.

## How to use it in trading/investing
- Results calendar → event table → swing/option strategies apply their event policy.
- Store EAR, surprises and later 20/60-day returns for every result, to build the
  Indian PEAD evidence base ([results registry](../05-technical-analysis/evidence-and-backtesting.md)).
- Long-term holders: re-score the thesis after each result (KPIs vs thesis), not the price move.

## Common mistakes
- Comparing results with last year only (the market compares with expectations).
- Buying calls into results and losing to IV crush despite a correct direction.
- Ignoring the earnings call: the stock often reverses the T+1 move on commentary.
- Using restated or later-revised numbers in backtests (use as-reported).

## Sources
- Ball, R. & Brown, P. (1968), "An Empirical Evaluation of Accounting Income Numbers", *Journal of Accounting Research* 6(2).
- Bernard, V. & Thomas, J. (1989), "Post-Earnings-Announcement Drift: Delayed Price Response or Risk Premium?", *Journal of Accounting Research* 27.
- Chan, L., Jegadeesh, N., Lakonishok, J. (1996), "Momentum Strategies", *Journal of Finance* 51(5) — earnings momentum.
- Brandt, M. et al. (2008), "Earnings announcements are full of surprises" (EAR-based drift), working paper/SSRN.
- SEBI LODR Regulation 33 — financial results: https://www.sebi.gov.in/legal/regulations/
- NSE — Corporate announcements and financial results: https://www.nseindia.com/companies-listing/corporate-filings-financial-results
