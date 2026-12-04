# Portfolio Allocation — Asset Allocation, Weighting, Diversification, Rebalancing

## Summary
**Asset allocation** (how much goes into equity, debt, gold and cash) explains most of the
variation in a diversified portfolio's returns over time. Stock picking matters less than
the mix. Inside equity, the **weighting method** (equal, market-cap, inverse-volatility,
conviction) and **concentration limits** decide how much one mistake can hurt. Portfolio
risk depends on **correlations**, not just on each holding's risk. **Rebalancing** brings
weights back to target and enforces "sell high, buy low". For a Retcom user, the engine must
separate **trading capital** from **long-term investment capital**, and size both within an
overall plan. **[Fact]** Not investment advice. Personalised allocation is "investment
advice" under SEBI IA rules ([compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md)).

## Detailed explanation

### 1. Portfolio return and risk
```
R_p = Σ w_i R_i
σ_p² = Σ_i Σ_j w_i w_j σ_i σ_j ρ_ij
diversification_ratio = Σ w_i σ_i / σ_p        (> 1 means diversification is working)
marginal risk contribution  MRC_i = w_i × (Σ_j w_j σ_i σ_j ρ_ij) / σ_p      ; Σ MRC_i = σ_p
```
**Computed example** (illustrative long-run inputs **[Opinion]**): 60% Indian equity (σ 16%),
30% debt (σ 4%), 10% gold (σ 14%); ρ(eq,debt) 0.1, ρ(eq,gold) −0.1, ρ(debt,gold) 0.2 →
**σ_p ≈ 9.8%**, against **12.2%** for the plain weighted sum of the parts (0.6×16 + 0.3×4 +
0.1×14). Low correlation removes about a fifth of the risk.

### 1b. Portfolio theory toolkit (MPT, CAPM, beta, alpha, Black-Litterman) **[Fact — definitions]**
**Modern Portfolio Theory (Markowitz 1952).** For a set of assets with expected returns μ and
covariance matrix Σ, the **efficient frontier** is the set of portfolios with the lowest σ for
each target return. Adding a risk-free asset gives the **capital market line**; the tangency
portfolio has the highest Sharpe ratio.
```
min_w  w'Σw   s.t.  w'μ = target, Σw = 1, (w ≥ 0 for long-only)   → one frontier point per target
sharpe(w) = (w'μ − Rf) / sqrt(w'Σw)
covariance  cov_ij = ρ_ij σ_i σ_j  ;  use ≥ 3 years of weekly or 5 years of monthly returns; shrink Σ (Ledoit-Wolf) for stability
```
**CAPM (Sharpe 1964).** `E[R_i] = Rf + β_i × (E[R_m] − Rf)` — expected return depends only on
market beta. Used for cost of equity in [valuation](../03-fundamental-analysis/valuation-methods.md).
```
beta_i      = cov(R_i, R_m) / var(R_m)              # regress stock vs Nifty 50 TRI; 2–5 yrs weekly; Rf = 91-day T-bill
alpha_i (Jensen) = R_i − [Rf + β_i (R_m − Rf)]      # per period, annualise
portfolio_beta  = Σ w_i β_i
treynor     = (R_p − Rf) / β_p
information_ratio = mean(R_p − R_b) / stdev(R_p − R_b)     # active return / tracking error
# edge cases: var(R_m) = 0 impossible in practice; < 52 weekly points → mark beta "low confidence"
```
**Black-Litterman (1992).** Starts from **market-implied returns** (reverse-optimised from
market-cap weights: `Π = λ Σ w_mkt`) and blends in the investor's **views** with a stated
confidence. Result: weights stay near the market portfolio unless views are strong — it fixes
mean-variance's habit of extreme weights.
```
μ_BL = [ (τΣ)^-1 + P'Ω^-1 P ]^-1 [ (τΣ)^-1 Π + P'Ω^-1 Q ]
P = view matrix, Q = view returns, Ω = view uncertainty, τ ≈ 0.025–0.05
```
**Risk parity / risk budgeting**: give each asset a target share of risk (see the weighting
table below; `MRC_i / σ_p = budget_i`).

**[Opinion]** For retail portfolios, simple rules (strategic allocation + caps + rebalancing
bands) beat optimisers in practice because μ estimates are noisy. Use the optimiser output as a
check, not as the allocation.

### 1c. Investment Policy Statement (IPS) — what to store per user
Goal and horizon; required return; risk tolerance (questionnaire score and max drawdown the
user accepts); liquidity needs (emergency fund months); tax status (resident, slab); constraints
(no F&O, ethical exclusions, max single-stock weight); target allocation with bands; rebalancing
rule; review date. **[Strategy]** Every suggestion is checked against the IPS before it is shown
(see [SEBI compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md) on suitability).

### 1d. Performance attribution (Brinson-Fachler) **[Fact]**
Splits active return vs the benchmark into **allocation** (sector weights) and **selection**
(stock choice inside each sector).
```
allocation_s  = (w_p,s − w_b,s) × (R_b,s − R_b)
selection_s   = w_b,s × (R_p,s − R_b,s)
interaction_s = (w_p,s − w_b,s) × (R_p,s − R_b,s)
Σ_s (allocation + selection + interaction) = R_p − R_b
```
Example: benchmark IT weight 13%, portfolio 20%; IT returned 4% vs benchmark total 10% →
allocation = 0.07 × (4 − 10) = **−0.42 %** (overweighting a lagging sector cost 42 bps).

### 2. Strategic asset allocation (long term) **[Strategy / Opinion]**
| Investor profile | Equity | Debt | Gold | Cash/liquid |
|---|---|---|---|---|
| Conservative / near goal (< 3 years) | 20–35% | 50–70% | 5–10% | 5–10% |
| Moderate (3–7 years) | 50–65% | 25–40% | 5–10% | 5% |
| Aggressive (> 7 years, stable income) | 70–85% | 10–20% | 5–10% | 0–5% |
Before any of this: an **emergency fund** of 6 months' expenses in liquid instruments, and
insurance. Equity money needed within ~3 years should not be in equity **[Opinion]**.
Rules like "equity % = 100 − age" are rough heuristics, not facts.

### 3. Tactical tilts (bounded)
Allow ±10 percentage points around the strategic weight based on valuation and regime, for
example: Nifty P/E percentile > 80 and earnings-yield gap negative → equity −5 to −10 pts.
Inputs: [macro](../13-economics-macro/cycles-and-external-sector.md) and the valuation
regime in the [long-term playbook](../20-recommendation-playbooks/long-term-investing-playbook.md).

### 4. Equity weighting methods
| Method | Formula | Use |
|---|---|---|
| Equal weight | `w_i = 1/N` | Simple; small-cap tilt; needs rebalancing |
| Market-cap | `w_i = mcap_i / Σ mcap` | Index-like, low turnover |
| Inverse volatility | `w_i = (1/σ_i) / Σ(1/σ_j)` | Equalises standalone risk |
| Risk parity (equal risk contribution) | solve `MRC_i = σ_p / N` | Multi-asset; needs leverage for equity-like return |
| Conviction-tiered | tier A 8–10%, B 4–6%, C 2–3% | Concentrated stock portfolios |
| Mean-variance (Markowitz) | maximise `w'μ − (λ/2) w'Σw` | Unstable with estimated μ; use with constraints only |
Inverse-vol example (σ 16% / 4% / 14%): weights **16% / 65% / 19%** — far more bonds than most
investors want. That is why pure risk parity needs leverage.

### 5. Diversification and limits (stocks) **[Strategy]**
- Most stock-specific risk is diversified away with **~15–25 stocks** from different sectors
  (classic Evans & Archer 1968 found ~10; later studies with higher idiosyncratic risk suggest
  more, e.g. Campbell et al. 2001).
- Limits: single stock ≤ 10% at cost (≤ 15% after drift), small caps ≤ 5% each, sector ≤ 25–30%,
  top-5 holdings ≤ 50%, group/promoter-family exposure ≤ 15%.
- Correlated holdings (ρ > 0.7 on 1-year weekly returns) count as one position for limits.

### 6. Rebalancing
```
calendar : every 6 or 12 months
band     : rebalance asset class if |w_actual − w_target| > 5 pts (or 25% relative)
cash-flow: direct new SIP money to the underweight asset first (no sale → no tax)
```
**Tax-aware [Fact + Strategy]**: LTCG on listed equity up to **₹1.25 lakh per year is
tax-free** (12.5% above). Harvest gains up to the exemption each year by selling and
re-buying. STCG is taxed at 20%, so prefer rebalancing with lots held more than 12 months
([taxes](../01-history-and-basics/taxes-and-costs.md)).

### 7. SIP vs lump sum
**[Fact]** In rising markets, lump sum usually beats a SIP because of more time invested. A SIP
reduces **regret and timing risk**, not expected return. **[Strategy]** For large sums in
an expensive market (high valuation percentile), use a 6–12 month STP from a liquid fund.

### 8. Trading vs investing capital
```
trading_capital ≤ 10–25% of investable assets (beginners ≤ 10%)   [Strategy]
F&O capital ≤ 50% of trading capital; options-buying risk budget per month ≤ 2–3% of trading capital
losses in trading capital are NOT refilled from the long-term portfolio
```

## Formulas / examples (INR)
Portfolio ₹20,00,000; target 60/30/10 (equity/debt/gold). After a rally: equity ₹14,40,000
(68%), debt ₹4,40,000 (22%), gold ₹1,20,000 (6%) — total ₹20,00,000. The equity band breach is
8 pts > 5 → sell ₹2,40,000 equity, buy ₹1,60,000 debt + ₹80,000 gold. Pick lots with LTCG first.
If LTCG realised this FY stays within ₹1.25 lakh, tax = **₹0**.

## How to use it in trading/investing
- Long-term suggestions must state a target weight and a maximum weight, not only "buy".
- The engine checks the user's declared allocation before suggesting more equity or F&O.
- Show portfolio-level numbers: σ_p, top risk contributors, sector weights.

## Common mistakes
- Diversifying across many stocks of the same sector or theme (false diversification).
- Never rebalancing (risk drifts up in bull markets just before falls).
- Using recent returns as expected returns in mean-variance (it overloads the last winner).
- Mixing emergency money with equity.

## Sources
- Brinson, G., Hood, L., Beebower, G. (1986), "Determinants of Portfolio Performance", *Financial Analysts Journal* 42(4).
- Markowitz, H. (1952), "Portfolio Selection", *Journal of Finance* 7(1).
- Sharpe, W. (1964), "Capital Asset Prices", *Journal of Finance* 19(3) — CAPM.
- Black, F. & Litterman, R. (1992), "Global Portfolio Optimization", *Financial Analysts Journal* 48(5).
- Brinson, G. & Fachler, N. (1985), "Measuring Non-US Equity Portfolio Performance", *J. Portfolio Management* 11(3).
- Ledoit, O. & Wolf, M. (2004), "Honey, I Shrunk the Sample Covariance Matrix", *J. Portfolio Management* 30(4).
- CFA Institute — Elements of an Investment Policy Statement: https://www.cfainstitute.org/
- Evans, J. & Archer, S. (1968), *Journal of Finance* 23(5); Campbell, J. et al. (2001), *Journal of Finance* 56(1).
- Maillard, Roncalli, Teïletche (2010), "The Properties of Equally Weighted Risk Contribution Portfolios", *J. Portfolio Management* 36(4).
- SEBI Investor education — asset allocation: https://investor.sebi.gov.in/
- Income Tax Department — capital gains (Sec 112A): https://incometaxindia.gov.in/
- Example numbers computed in Python (2026-12-04), illustrative inputs.
