# Market Efficiency, Anomalies, Price Discovery and Smart Beta

## Summary
The **Efficient Market Hypothesis (EMH)** says prices already reflect available information, so
beating the market after costs and risk is hard. It has three forms: **weak** (past prices do not
help predict returns), **semi-strong** (public information is priced in quickly), **strong** (even
private information is priced in — rejected by insider-trading evidence). Real markets are "mostly"
efficient with **anomalies** (momentum, value, low volatility, post-earnings drift, calendar effects)
that persist partly because of risk, behavioural biases and **limits to arbitrage** (costs, short-sale
limits, capital constraints). **Smart beta** turns robust anomalies into rules-based, transparent
index products (factor indices and ETFs). The practical lesson for Retcom: claim an edge only where
evidence exists after costs, prefer slower, robust effects, and default to low-cost index exposure
for the core. **Adaptive Markets** (Lo) says edges appear and decay as participants change.

## Detailed explanation

### 1. EMH forms and tests **[Fact — definitions]**
| Form | Information set | Typical test | Evidence summary |
|---|---|---|---|
| Weak | Past prices, volumes | Autocorrelation, technical-rule backtests | Short-horizon returns nearly unpredictable; momentum (3–12 months) is the big exception |
| Semi-strong | All public info | Event studies (price reaction to announcements) | Most news priced within minutes to days; post-earnings drift is an exception |
| Strong | All info incl. private | Insider trades | Insiders earn abnormal returns → strong form rejected (and insider trading is illegal under SEBI PIT) |

**[Fact]** **Grossman–Stiglitz paradox**: if prices were perfectly efficient, nobody would pay to
gather information, so markets must be slightly inefficient to reward research.

### 2. Anomalies and why they persist
| Anomaly | Explanation offered | Where in this KB |
|---|---|---|
| Momentum | Under-reaction, herding | [Factors](../17-quant/factor-investing-india.md) |
| Value | Risk (distress) or over-extrapolation | Same |
| Low volatility / low beta | Leverage constraints, lottery preference | Same |
| Post-earnings drift | Slow information processing | [Quarterly results](../03-fundamental-analysis/quarterly-results.md) |
| Calendar effects | Flows, settlement, sentiment | [Calendar anomalies](../17-quant/calendar-anomalies-india.md) |
| IPO long-run underperformance | Optimism at listing | [IPO analysis](../07-other-instruments/ipo-analysis.md) |
**[Fact]** McLean & Pontiff (2016): published anomalies lose roughly a third or more of their returns
after publication — edges decay once known.

**Limits to arbitrage**: transaction costs, short-selling restrictions (India: no naked shorting, SLBM
liquidity thin — see [order types](../01-history-and-basics/order-types.md)), noise-trader risk, capital
limits. Small and illiquid Indian stocks are less efficient but also costlier to trade.

### 3. Price discovery, market microstructure and auction theory (brief)
- **Price discovery**: the process by which trading moves prices to reflect new information. In India,
  index futures and options often lead the cash market intraday; GIFT Nifty leads before the open
  ([global factors](../10-global-markets/global-factors-india.md)).
- **Adverse selection**: market makers lose to better-informed traders, so they widen spreads when
  information risk is high (results days, news) — spreads are part of the cost of trading informed periods.
- **Auctions**: call auctions (pre-open, closing auction) aggregate orders to find one price with
  maximum volume ([auctions](../18-market-microstructure/auctions-sessions-closing-price.md)).
- **Dark pools** (off-exchange anonymous venues common in the US/Europe) **do not exist for Indian
  equities**; large trades use the **block-deal windows** on the exchange ([block and bulk](../18-market-microstructure/block-bulk-and-special-windows.md)) **[Fact]**.
- **Institutional order flow** is visible only indirectly: bulk/block deals, delivery %, FII/DII daily
  data, participant-wise OI.

### 4. Smart beta
- **[Fact]** Smart-beta (strategic-beta) indices weight stocks by rules other than market cap:
  equal weight, low volatility, momentum, quality, value, dividend, multi-factor. In India: NSE factor
  indices (e.g. Nifty200 Momentum 30, Nifty100 Low Volatility 30, Nifty200 Quality 30, Nifty50 Value 20,
  Nifty Alpha 50) with index funds/ETFs tracking several of them **[Changes often — product list]**.
- Costs: higher turnover than cap-weighted indices (momentum indices rebalance semi-annually with
  high churn), higher TER than plain index funds, tracking error vs Nifty, long periods of underperformance.

## Formulas / examples (INR)
```
abnormal_return_t = R_stock,t − (α + β R_market,t)          # market model, estimated before the event window
CAR(t1,t2)        = Σ_{t=t1..t2} abnormal_return_t           # cumulative abnormal return — event-study tool
```
Example: results day: stock +6.0 %, Nifty +1.0 %, β 1.2, α ≈ 0 → abnormal return = 6.0 − 1.2 = **+4.8 %**.

## How to use it in trading/investing
- **[Strategy]** Core = cheap cap-weighted or smart-beta index funds; satellite = ideas with documented,
  after-cost evidence (momentum, quality, value, PEAD) — see [investment styles](../21-investing/investment-styles-and-strategies.md).
- Use event studies (CAR) to test whether a news type actually moves prices before building rules on it.
- Expect any edge to decay; monitor live performance vs backtest.

## Common mistakes
- "Markets are efficient so nothing works" or "markets are inefficient so my pattern works" — both lazy.
- Treating a smart-beta index backtest (before launch date) as live performance.
- Ignoring that many anomalies are concentrated in illiquid small caps.

## Sources
- Fama, E. (1970), "Efficient Capital Markets: A Review of Theory and Empirical Work", *Journal of Finance* 25(2).
- Grossman, S. & Stiglitz, J. (1980), "On the Impossibility of Informationally Efficient Markets", *American Economic Review* 70(3).
- Shleifer, A. & Vishny, R. (1997), "The Limits of Arbitrage", *Journal of Finance* 52(1).
- Lo, A. (2004), "The Adaptive Markets Hypothesis", *J. Portfolio Management* 30(5).
- McLean, R. D. & Pontiff, J. (2016), *Journal of Finance* 71(1).
- MacKinlay, A. C. (1997), "Event Studies in Economics and Finance", *Journal of Economic Literature* 35(1).
- NSE Indices — Strategy and factor indices: https://www.niftyindices.com/
