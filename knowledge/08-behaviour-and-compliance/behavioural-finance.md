# Behavioural Finance

## Summary
Behavioural finance studies how real investors deviate from "rational" behaviour because of
**cognitive biases** (errors in thinking) and **emotions**. Key ideas: **prospect theory**
(Kahneman & Tversky 1979: losses hurt about twice as much as equal gains please), the
**disposition effect** (selling winners too early, holding losers too long), **overconfidence**
(trading too much), **herding**, **anchoring** and **recency**. These biases are measurable
in Indian retail data (SEBI's F&O and intraday studies) and explain why most retail traders
lose. For Retcom, behaviour matters twice: it creates some market patterns (momentum,
over-reaction) and it determines whether users actually follow good rules.

## Detailed explanation
| Bias | What it is | Typical market effect | Label |
|---|---|---|---|
| Loss aversion | Losses weigh ~2–2.5× gains (Tversky & Kahneman 1992: λ ≈ 2.25) | Refusing to book losses; over-insuring | **[Fact]** experimental finding |
| Disposition effect | Sell winners, keep losers (Shefrin & Statman 1985; Odean 1998) | Winners sold early lose future gains | **[Fact]** documented in many markets incl. India |
| Overconfidence | Over-estimating own skill/information | Excess trading; Barber & Odean (2000): most active traders earned ~6.5 pp/year less | **[Fact]** US data |
| Herding | Following the crowd | Bubbles (2000 tech, Ketan Parekh 2001, 2021 small caps); tips-driven buying | **[Fact]** episodes; **[Opinion]** causal weight |
| Anchoring | Fixating on a reference (buy price, 52-week high) | "Wait to get back to cost" | **[Fact]** |
| Recency | Over-weighting recent events | Extrapolating last year's returns | **[Fact]** |
| Confirmation bias | Seeking only agreeing information | Ignoring red flags (Satyam, IL&FS) | **[Fact]** |
| Mental accounting | Treating money differently by source | Risking "profit money" or bonuses carelessly | **[Fact]** |
| Gambler's fallacy / hot hand | Seeing patterns in randomness | Martingale averaging, revenge trading | **[Fact]** |
| Availability / media | Judging by vivid stories | IPO and finfluencer hype | **[Fact]** |
| Regret / FOMO | Fear of missing out | Chasing breakouts late, F&O lottery buying | **[Opinion]** common observation |
| Sunk cost | Continuing because of past investment | Averaging down a broken thesis | **[Fact]** |

### Indian evidence
- **[Fact]** SEBI study (FY22–FY24): ~93% of individual F&O traders lost money; aggregate
  losses ~₹1.8 lakh crore over 3 years; loss-makers kept trading. FY25 update: ~91% lost.
- **[Fact]** SEBI intraday study (FY23): ~71% of individual intraday traders made net losses;
  frequent traders (>500 trades/year) did worse; younger traders' share rising.
- **[Uncertain]** Indian academic studies find disposition effect and herding in NSE retail
  data; magnitudes differ by study.

## Formulas / examples (INR)
**Prospect theory value function** (Tversky & Kahneman 1992):
```
v(x) = x^α               if x ≥ 0      α ≈ 0.88
v(x) = −λ × (−x)^β       if x < 0      β ≈ 0.88, λ ≈ 2.25
```
Example: gain ₹10,000 → v = 10,000^0.88 ≈ 3,311; loss ₹10,000 → v ≈ −7,450 — the loss feels
**2.25×** worse, so a 50/50 bet of +₹10,000/−₹10,000 is rejected.

**Disposition effect measure** (Odean 1998), computed from a user's trade log:
```
PGR = realized_gains / (realized_gains + paper_gains)     # counted on each sell day
PLR = realized_losses / (realized_losses + paper_losses)
disposition = PGR − PLR        # > 0 means bias present
```
Example: over a year, 40 realised gains vs 60 paper gains (PGR 0.40); 10 realised losses vs
90 paper losses (PLR 0.10) → disposition = **0.30** (strong).

**Overtrading cost**: 400 round-trip intraday trades of ₹1 lakh with ₹60 costs each = **₹24,000**/year
before any slippage — a hurdle most small accounts never clear.

## How to use it in trading/investing
- **[Strategy]** Pre-commit rules: entry, stop, target and size written before the trade
  (Retcom shows them with each suggestion).
- **[Strategy]** Product nudges: show expected loss in ₹ before order, daily loss limit,
  cooling-off after 3 losing trades, trade journal with PGR/PLR, no streak/gamification
  rewards for trading frequency **[Opinion]**.
- Use bias-driven anomalies cautiously: momentum and post-earnings drift are partly behavioural (see [evidence](../05-technical-analysis/evidence-and-backtesting.md)).

## Common mistakes
- Believing knowledge of biases removes them — needs process, not willpower.
- Revenge trading after a loss; doubling size to "recover".
- Treating a lucky streak as skill.

## Sources
- Kahneman, D. & Tversky, A. (1979), "Prospect Theory: An Analysis of Decision under Risk", *Econometrica* 47(2)
- Tversky, A. & Kahneman, D. (1992), "Advances in Prospect Theory", *Journal of Risk and Uncertainty* 5(4)
- Shefrin, H. & Statman, M. (1985), "The Disposition to Sell Winners Too Early and Ride Losers Too Long", *Journal of Finance* 40(3)
- Odean, T. (1998), "Are Investors Reluctant to Realize Their Losses?", *Journal of Finance* 53(5)
- Barber, B. & Odean, T. (2000), "Trading Is Hazardous to Your Wealth", *Journal of Finance* 55(2)
- SEBI — Study on F&O traders (Sept 2024): https://www.sebi.gov.in/reports-and-statistics/research.html (listing; study of Sept 2024)
- SEBI — Analysis of intraday trading by individuals (July 2024): https://www.sebi.gov.in/sebi_data/attachdocs/jul-2024/1721818140715.pdf
- Kahneman, D. *Thinking, Fast and Slow* (2011)
