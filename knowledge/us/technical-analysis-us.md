# Technical Analysis in the US Context — Gaps, Volume, OPEX, Sector Rotation, Seasonality, and What Changes vs India

## Summary
Indicators and chart patterns use the same maths in the US as in India (see
[05-technical-analysis](../05-technical-analysis/)). What changes is the **market around them**:
(1) US stocks have **no daily price bands**, so earnings and news **gaps** of 10–30% happen often and
stops are gapped through; (2) **extended hours** (pre-market, after-hours, overnight from Dec 2026) add
bars that many indicators should exclude; (3) **liquidity** is far deeper in US large caps but
**volume is fragmented** across ~17 exchanges and off-exchange venues; (4) **options expiry, index
rebalances and dealer hedging** shape intraday and weekly behaviour; (5) **sector rotation** is easy
to measure with liquid sector ETFs. US data also has much more **published evidence** (most academic
tests of momentum, reversal and seasonality use US data), but our own tests are still required.

## Detailed explanation

### 1. Gaps: pre-market, earnings and overnight
- **[Fact]** Most US earnings are released outside regular hours, so the reaction appears as a
  **gap at the next open**. For large caps, earnings gaps of ±5–10% are common; for growth/small caps
  ±20%+ occur.
- **[Fact — study]** A large share of the US equity premium has historically been earned **overnight**
  (close → open), while intraday returns were close to zero over long periods (Cooper, Cliff & Gulen
  2008; Lou, Polk & Skouras 2019). Effect varies by period **[Uncertain — test]**.
- Gap types (same as [price action](../05-technical-analysis/price-action.md)): common, breakaway,
  continuation, exhaustion. **"Gap and go"** (continuation after a news gap with high relative volume)
  and **"gap fill"** (fade small, no-news gaps) are popular US intraday setups — evidence is mixed.
- India difference: Indian gaps are mostly driven by global cues (GIFT Nifty) and are capped by price
  bands on many stocks; Indian results are often released **during** market hours.

### 2. Volume and liquidity
- **[Fact]** US large caps trade billions of dollars a day with 1-cent spreads; NSE large caps trade
  far less in USD terms. Mid/small-cap and OTC names can be as illiquid as Indian small caps.
- **[Fact]** Total volume = exchanges + off-exchange (TRF). A data feed from one venue (e.g., IEX-only
  free feeds) shows a small fraction → wrong **relative volume** and wrong VWAP.
- Intraday volume is **U-shaped**; the **closing auction** alone is often ~8–10% of daily volume, much
  more on rebalance days → volume spikes at 16:00 ET that are mechanical, not "accumulation".
- **No delivery-percentage data** in the US (India's delivery % has no US equivalent). Use **short
  interest**, **days to cover**, options OI and dark-pool prints instead.
- **Relative volume (RVOL)** is the standard US scanner filter: today's volume vs the average for the
  same time of day.

### 3. OPEX, quad witching and index events
- Monthly OPEX (third Friday) and quad witching (Mar/Jun/Sep/Dec): volume spikes; large-strike
  **pinning** in single stocks; index volatility can rise after OPEX as hedges roll off. See
  [futures-flow-and-gamma](futures-flow-and-gamma.md).
- S&P 500 additions, Nasdaq-100 December recon, Russell recon (June and December): forced buying/selling
  at the close; pre-announcement run-ups are commonly traded **[Uncertain — shrinking effect]**.
- Treat these days as special in backtests: flag them; do not let their volume set "average volume".

### 4. Sector rotation and intermarket analysis
- **Business-cycle rotation model [Opinion — loose regularity, not a law]**:

| Cycle phase | Sectors that often lead |
|---|---|
| Early recovery (rates falling, growth bottoming) | Consumer discretionary, financials, industrials, small caps, real estate |
| Mid cycle | Technology, communication services, industrials |
| Late cycle (inflation, tight Fed) | Energy, materials |
| Recession | Consumer staples, utilities, health care |

- Ratios used as regime gauges: **XLY/XLP** (discretionary vs staples = risk appetite), **IWM/SPY**
  (small vs large), **RSP/SPY** (equal vs cap weight = breadth), **SMH/SPY** (semis), **XLF** and **KRE**
  vs SPY (credit), **copper/gold** ratio vs US 10Y yield, **HYG/IEF** (credit risk appetite).
- Relative-strength ranking of the 11 sector SPDRs over 1–12 months (momentum) is a well-studied
  rotation rule (sector momentum, Moskowitz & Grinblatt 1999) **[Fact — study]**; returns after costs
  vary by period.
- India link: US sector moves map to Indian sectors (US semis → Indian EMS/semis; US banks → global
  risk; US energy → ONGC/Reliance via crude). See [macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md).

### 5. Breadth (US-specific data)
- NYSE and Nasdaq **advance/decline line**, **new 52-week highs − lows**, **% of S&P 500 stocks above
  their 50/200-day averages**, **McClellan Oscillator**, **TRIN (Arms index)**, **equal- vs cap-weight**.
- 2023–2026 example: narrow leadership (a handful of mega-caps) while the equal-weight index lagged
  → weak breadth warned of fragility before the Nov 2026 AI sell-off **[Opinion]**.
- Formulas: see [breadth and relative strength](../05-technical-analysis/breadth-and-relative-strength.md).

### 6. Seasonality and calendar effects (US) **[Uncertain — all weak and unstable; test before use]**
| Effect | What is claimed | Evidence status |
|---|---|---|
| Turn-of-the-month | Returns concentrated in the last day and first 3 days of the month | Long US history (Ariel 1987; Lakonishok & Smidt 1988); still visible in some periods |
| Pre-holiday | Positive average return the day before US holidays | Documented; small |
| Santa Claus rally | Last 5 trading days of Dec + first 2 of Jan positive | Folklore with some data support |
| January effect | Small caps outperform in early January (tax-loss selling reversal) | Much weaker since the 1990s |
| "Sell in May" / Halloween | Nov–Apr stronger than May–Oct | Documented internationally (Bouman & Jacobsen 2002); not reliable year to year |
| September | Weakest month on average | Small sample; not tradeable alone |
| Presidential cycle | Year 3 strongest | Very few observations |
| FOMC drift | Positive returns in the 24 h before FOMC announcements (Lucca & Moench 2015) | Weakened after publication |
Compare: [calendar anomalies India](../17-quant/calendar-anomalies-india.md).

### 7. How indicators and strategies behave differently vs India
| Topic | US | India | What our engine must do |
|---|---|---|---|
| Session bars | Pre/after-hours and overnight bars exist | Single session + pre-open/closing auction | Compute indicators on **regular-session bars only** by default; keep extended bars separate |
| Price limits | None (LULD pauses) | Price bands 2–20% on many stocks | Allow larger gap risk in stop/size logic for US |
| Stop placement | Gaps through stops on earnings | Upper/lower circuit locks can trap you | US: avoid holding swing trades through earnings unless intended |
| Momentum (3–12 m) | Strong long-run evidence (Jegadeesh & Titman 1993) but crashes in rebounds (2009) | Works in Indian studies too | Same factor logic; separate parameters per market |
| Short-term reversal (1 week–1 month) | Documented in US large caps | Mixed | Test separately |
| Breakouts | Crowded; high false-breakout rate in mega-caps | Retail-driven follow-through in small caps | Require RVOL confirmation; backtest per market |
| Intraday | Opening range (first 5/15/30 min), VWAP reclaim; heavy HFT; 0DTE flows near close | ORB, VWAP; F&O expiry flows (Tue/Thu) | US intraday rules must be built from US data |
| Volume signals | Off-exchange share large; no delivery % | Delivery % available | Use consolidated volume only |
| Dividend adjustment | Quarterly dividends → adjust prices for total-return indicators | Fewer, larger dividends | Use split- and dividend-adjusted series for long lookbacks |
| Corporate actions | Splits common in mega-caps (Nvidia 10:1 2024) | Bonus/splits | Adjust history (see [CA adjustments](../19-events/corporate-action-adjustments.md)) |

## Formulas / examples (USD)
```
gap_pct          = (open_t − close_{t−1}) / close_{t−1}
overnight_return = open_t / close_{t−1} − 1 ;  intraday_return = close_t / open_t − 1
RVOL(t, minute)  = cum_volume_today(until minute) / mean over 20 days of cum_volume(until same minute)
RS_ratio         = (sector_ETF / SPY) ; RS_momentum = RS_ratio / SMA(RS_ratio, n) − 1
pct_above_200dma = count(close_i > SMA200_i) / N
days_to_cover    = short_interest / ADV
```
Worked example (earnings gap): a stock closes $120.00; after-hours earnings beat; opens $134.40 →
gap **+12.0%**. First 30 minutes volume 4.2 m vs 20-day average 1.4 m for the same window → RVOL
**3.0**. A "gap-and-go" rule might buy a break of the opening-range high ($136) with a stop below the
opening-range low ($131.50): risk $4.50 per share; with $500 risk per trade → 111 shares.

Worked example (sector RS): XLE/SPY ratio 0.1300 today vs 50-day average 0.1235 → RS momentum
**+5.3%** → energy leads; check crude and the late-cycle story before acting.

## How to use it in trading/investing
- **[Strategy]** Build US scanners with: regular-session bars, consolidated volume, RVOL, gap %, earnings
  date filter, sector-ETF relative strength, SSR flag, OPEX/rebalance flags.
- **[Strategy]** Reuse the Indian playbooks' **risk rules** (risk per trade, stops, position limits)
  but re-fit **entry parameters** on US data; do not port Indian parameters blindly.
- **[Strategy]** Use US breadth and sector rotation as inputs to the Indian regime filter (risk-on/off),
  not as direct Indian trade signals.

## Limitations and common mistakes
- Mixing extended-hours bars into daily ATR/VWAP calculations by accident.
- Using single-venue volume from free APIs.
- Trusting published anomaly returns without costs, out-of-sample tests and post-publication decay
  (see [evidence and backtesting](../05-technical-analysis/evidence-and-backtesting.md)).
- Ignoring earnings dates in swing backtests (huge gap outliers dominate results).

## Sources
- Cooper, Cliff & Gulen (2008), "Return differences between trading and non-trading hours": https://doi.org/10.2469/faj.v64.n3.6
- Lou, Polk & Skouras (2019), "A tug of war: overnight versus intraday expected returns", JFE: https://doi.org/10.1016/j.jfineco.2019.03.011
- Jegadeesh & Titman (1993), "Returns to buying winners and selling losers": https://doi.org/10.1111/j.1540-6261.1993.tb04702.x
- Moskowitz & Grinblatt (1999), "Do industries explain momentum?": https://doi.org/10.1111/0022-1082.00146
- Bouman & Jacobsen (2002), "The Halloween indicator": https://doi.org/10.1257/000282802762024683
- Lakonishok & Smidt (1988), "Are seasonal anomalies real? A ninety-year perspective": https://doi.org/10.1093/rfs/1.4.403
- Lucca & Moench (2015), "The pre-FOMC announcement drift": https://doi.org/10.1111/jofi.12196
- Fidelity — Business cycle approach to sector investing: https://institutional.fidelity.com/app/item/RD_9879897.html
- Cboe — US equities market volume summary: https://www.cboe.com/us/equities/market_statistics/
- FINRA — Equity short interest data: https://www.finra.org/finra-data/browse-catalog/equity-short-interest
