# Trend Followers: Livermore, Dennis & the Turtles, Seykota, Paul Tudor Jones

## Summary
These traders made money by **riding big trends and cutting losers fast**. **Jesse Livermore**
(1877–1940) wrote the first trend-trading rules (pivotal points, pyramiding, "the line of least
resistance") but went broke several times because he broke them. **Richard Dennis** proved in
1983 that trend-following could be **taught as exact rules** to novices — the **Turtles**
(20/55-day breakouts, ATR-based "N" sizing). **Ed Seykota** pioneered **computerised trend
following** in the 1970s. **Paul Tudor Jones** (b. 1954) is a discretionary macro trader famous
for **defence first**, the **200-day moving average** rule and his 1987 crash call.
Common ground: **small risk per trade, let winners run, no averaging down, and process over
prediction**. Claimed returns are often unaudited and marked **[Uncertain]**.

## Detailed explanation

### Jesse Livermore
**Biography**
- **[Fact]** Started at 14 as a quote-board boy in Boston (1891); made money in **bucket
  shops** (betting on price moves) until banned; moved to New York stock and commodity trading.
- **[Fact]** Profited from shorting in the **1907 panic** (~$3m) and the **1929 crash**
  (net worth reported ~$100m afterwards; he built short positions through 100+ brokers and was
  at one point ~$6m down on paper) — amounts are biographical estimates **[Uncertain — exact]**.
- **[Fact]** Bankrupt in 1915 (some say ~1912 debts) and again in **1934** (assets $84,000, debts
  $2.5m; suspended from the Chicago Board of Trade 7 Mar 1934); cause of the second loss never
  disclosed. Died by suicide in 1940.
- **[Fact]** *Reminiscences of a Stock Operator* (Edwin Lefèvre, 1923) is a thinly fictionalised
  account of his life; Livermore's own *How to Trade in Stocks* (1940) has his rules.
**Trading style**: discretionary trend/momentum trading of leading stocks and commodities,
using price and volume ("tape reading") and key levels.
**Rules (from his book, simplified into code-ready form)**
1. Trade in the direction of the **line of least resistance**: buy only when price breaks out
   to new highs above a **pivotal point** (prior major resistance or round number); short below support.
2. **Probe first**: initial position ~20% of intended size; add (pyramid) only when the
   earlier part shows a profit.
3. **Stop**: exit if a trade shows a loss of about **10%** (he wrote never to let a loss exceed 10% of capital).
4. **Never average down** a losing position.
5. Watch the **leaders** of the leading industry groups; trade "sister stocks" for confirmation.
6. **Patience**: "It never was my thinking that made the big money for me. It always was my sitting."
7. Take part of large profits out of the market as cash.
**Psychology**: fear and hope are the enemies — hope keeps you in losers, fear takes you out of winners.
**Mistakes**: over-leverage, following tips (the "cotton" episode in *Reminiscences*), breaking
his own rules, personal problems.

### Richard Dennis and the Turtle Traders
**Biography**
- **[Fact]** Chicago futures trader; reportedly turned ~$1,600 (some say $400) into ~$200m by the
  early 1980s **[Uncertain]**. In **1983** he and partner **William Eckhardt** bet on whether
  trading could be taught; they recruited novices (two classes, ~23 people in total by most
  accounts), trained them for two weeks and gave them accounts.
- **[Fact]** Several Turtles became successful fund managers (e.g., Jerry Parker — Chesapeake Capital).
  Dennis himself suffered big losses in 1987–88 and stopped managing public money.
**Exact rules** (Curtis Faith's *Way of the Turtle* and the "Original Turtle Trading Rules")
```
TR  = max(high − low, high − prev_close, prev_close − low)
N   = (19 × prev_N + TR) / 20            # 20-day Wilder-style ATR
dollar_volatility = N × point_value
unit_size = (0.01 × account_equity) / dollar_volatility     # 1 unit = 1% equity move per 1 N

System 1 (S1): entry = price exceeds 20-day high (long) / 20-day low (short)
               skip signal if the previous S1 breakout trade was a winner
               (but always take a 55-day breakout as failsafe)
               exit  = 10-day low (long) / 10-day high (short)
System 2 (S2): entry = 55-day breakout (all signals taken)
               exit  = 20-day low/high
Stops:      initial stop = entry − 2N (long); when adding units, raise all stops to 2N below latest add
Pyramiding: add 1 unit every +½N from last entry; max 4 units per market
Limits:     ≤ 6 units closely correlated markets; ≤ 10 loosely correlated; ≤ 12 per direction
Drawdown:   for every 10% drawdown, reduce the notional account used for sizing by 20%
```
**Psychology**: the rules were public, but most people fail because they cannot accept long
strings of small losses (win rate ~30–40%) waiting for the few big trends.
**Track record**: **[Uncertain]** Turtles reportedly earned ~$175m for Dennis over 4–5 years (Faith).

### Ed Seykota
**Biography**
- **[Fact]** MIT graduate; in the early 1970s built one of the first **computerised
  trend-following** systems for commodity accounts at a brokerage. Profiled in Jack Schwager's
  *Market Wizards* (1989); runs the "Trading Tribe" (psychology-focused group).
- **[Fact — as reported in *Market Wizards*, 1989; not audited]** a customer "model account"
  starting with **$5,000 in 1972 gained >250,000%** by ~1988 (cash-on-cash; reported end value
  ~$12–15m depending on source and cut-off; adjusted for withdrawals the percentage would be far higher).
**Style**: long-term, systematic trend following with exponential moving averages and breakouts;
discretion only on risk control.
**Rules** (his widely quoted list)
1. Cut losses. 2. Ride winners. 3. Keep bets small. 4. Follow the rules without question.
5. Know when to break the rules.
- **Risk per trade**: he suggests ~1–5% of equity; "If you can't take a small loss, sooner or later you will take the mother of all losses."
- "Everybody gets what they want out of the market" — results reflect psychology.

### Paul Tudor Jones
**Biography**
- **[Fact]** Born 1954, Memphis; started as a clerk for cotton trader **Eli Tullis**; founded
  **Tudor Investment Corp.** (1980). Founded the Robin Hood Foundation (1988).
- **[Fact]** Predicted the **October 1987 crash** (analysts mapped 1987 against 1929); his main
  fund returned **~126% after fees in 1987** (some sources say ~200% for Tudor Futures Fund).
**Style**: discretionary global macro (futures, FX, bonds, equities), heavy use of
price action, Elliott Wave and sentiment; trades around **catalysts**.
**Rules**
1. **Defence first**: "The most important rule of trading is to play great defence, not great offence."
2. **200-day MA rule**: "My metric for everything I look at is the 200-day moving average of
   closing prices" — get out (or don't own) when price is below it.
3. **5:1 reward-to-risk**: aim for trades where potential gain ≥ 5× risk → can be right only 20% of the time and still profit.
4. **Never average losers**: "Losers average losers."
5. **Reduce size when trading badly**; trade smaller and smaller until you start winning.
6. Price is the final arbiter — stop out if the market proves you wrong, regardless of the story.
**Mistakes (his account)**: early cotton trade loss of most of his capital (1979) that made him
adopt strict risk control.

## Formulas / examples (INR)
Turtle sizing for **Nifty futures** (lot 65; illustrative):
```
N (20-day ATR) = 300 points; point_value per lot = ₹65
dollar_volatility = 300 × 65 = ₹19,500 per lot
account = ₹20,00,000 → 1% = ₹20,000 → unit = 20,000 / 19,500 = 1.03 → 1 lot
entry 24,500 (20-day high) → stop 24,500 − 2×300 = 23,900 (risk ₹39,000 = 1.95%)
add 1 lot at 24,650, 24,800, 24,950 (each +½N), max 4 lots
```
PTJ 5:1 math: risk ₹5,000 for target ₹25,000; with 25% win rate:
E = 0.25 × 25,000 − 0.75 × 5,000 = **+₹2,500 per trade** (before costs).

## How to use it in trading/investing
- **[Strategy]** Turtle and Livermore rules translate directly into the Retcom positional
  engine: Donchian breakout + ATR stop + pyramiding; test per
  [evidence-and-backtesting](../05-technical-analysis/evidence-and-backtesting.md).
- **[Strategy]** PTJ's 200-DMA filter as a regime switch for all long ideas.
- **[Opinion]** Trend following worked best in diversified futures portfolios; in single Indian
  stocks costs, gaps and circuit limits reduce results — measure before trusting.

## Common mistakes
- Taking the Turtle entry but skipping the exits/sizing.
- Abandoning a system after 5–10 losses (normal for 35% win-rate systems).
- Copying Livermore's pyramids without his 10% loss rule.

## Sources
- Lefèvre, E. *Reminiscences of a Stock Operator* (1923)
- Livermore, J. *How to Trade in Stocks* (1940)
- Faith, C. *Way of the Turtle* (2007); The Original Turtle Trading Rules: https://www.turtletrader.com/rules
- Covel, M. *The Complete TurtleTrader* (2007)
- Schwager, J. *Market Wizards* (1989) — interviews with Seykota, Paul Tudor Jones, Richard Dennis
- Wikipedia — Paul Tudor Jones: https://en.wikipedia.org/wiki/Paul_Tudor_Jones
- Wikipedia — Tudor Investment Corporation: https://en.wikipedia.org/wiki/Tudor_Investment_Corporation
- IG — Turtle trading: what is it and what are the rules: https://www.ig.com/en/trading-strategies/turtle-trading--what-is-it-and-what-are-the-rules--180904
- Wikipedia — Jesse Livermore: https://en.wikipedia.org/wiki/Jesse_Livermore
- TIME (1934 archive) — "Business: Fourth Down" (Livermore bankruptcy): https://time.com/archive/6894439/business-fourth-down/
- TurtleTrader — Ed Seykota profile: https://www.turtletrader.com/trader-seykota
- Seykota, E. — Trading Tribe FAQ: https://www.seykota.com/tribe/
