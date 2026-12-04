# Break-even Point and Operating Leverage

## Summary
The **break-even point (BEP)** is the sales level at which total revenue equals total cost
(profit = 0). It depends on **fixed costs** and **contribution margin** (price − variable
cost per unit). **Operating leverage** measures how much operating profit changes for a
given change in sales — high fixed-cost businesses (airlines, cement, telecom, hotels)
gain sharply above break-even and lose sharply below it. In trading, "break-even" also
means the price at which a trade or option position has zero P&L after costs.

## Detailed explanation
- **Fixed costs (F)**: do not change with volume in the short run — salaries, rent,
  depreciation, interest (for financial BEP).
- **Variable costs (v per unit)**: raw materials, power per unit, freight, commissions.
- **Contribution per unit** = price − variable cost.
- **Contribution margin ratio (CM%)** = contribution / price.
- **Margin of safety (business)** = how far current sales are above break-even.
- **Degree of Operating Leverage (DOL)** = % change in EBIT ÷ % change in sales.
- **Degree of Financial Leverage (DFL)** = % change in EPS ÷ % change in EBIT.
- **[Fact]** Companies rarely disclose unit costs; analysts estimate fixed vs variable
  split from multiple years of data (regression of costs on revenue) or industry notes.

## Formulas / examples (INR)
```
BEP_units   = F / (P − v)                         # requires P > v
BEP_revenue = F / CM_ratio ,  CM_ratio = (P − v) / P
target_units_for_profit = (F + target_profit) / (P − v)
margin_of_safety_pct = (actual_sales − BEP_sales) / actual_sales × 100
DOL = contribution / EBIT = (Q × (P − v)) / (Q × (P − v) − F)
DFL = EBIT / (EBIT − interest)
DTL (total) = DOL × DFL
cash_BEP = (F − non_cash_fixed_costs(depreciation)) / (P − v)
```
**Example — cement plant:** price ₹5,500/tonne, variable cost ₹3,800/t → contribution
₹1,700/t. Fixed costs ₹340 crore/yr → BEP = 340 cr / 1,700 = **20 lakh tonnes**.
Sales 25 lakh t → EBIT = 25L×1,700 − 340 cr = ₹85 cr; DOL = 425/85 = **5.0** → a 10% rise
in volume lifts EBIT ~50%. Margin of safety = (25 − 20)/25 = **20%**.

**Regression estimate of fixed/variable costs (code-ready)**
```
total_cost_t = F + c × revenue_t + ε      # OLS over 8–12 quarters; c = variable cost ratio
BEP_revenue  = F / (1 − c)
```

**Trading break-even**
```
long_trade_breakeven = entry_price × (1 + round_trip_cost_pct)
call_option_breakeven = strike + premium (+ costs per unit)
put_option_breakeven  = strike − premium (− costs per unit)
```

## How to use it in trading/investing
- **[Strategy]** In cyclical recoveries, high-DOL companies near break-even can show
  explosive earnings growth — markets often re-rate them early (e.g., hotels post-COVID,
  airlines on demand recovery) **[Opinion]**.
- **[Strategy]** New capacity (capex) raises fixed costs: watch utilisation; profits lag until
  utilisation crosses break-even.
- Startups/new-age companies: track **contribution margin** and path to EBITDA break-even.

## Common mistakes
- Treating all costs as variable (understates risk) or all as fixed.
- Ignoring that fixed costs step up with capacity (semi-fixed).
- Forgetting interest when estimating break-even for leveraged firms (financial BEP).

## Sources
- Investopedia — Break-even analysis: https://www.investopedia.com/terms/b/breakevenanalysis.asp
- Investopedia — Degree of operating leverage: https://www.investopedia.com/terms/d/degreeofoperatingleverage.asp
- ICAI — Cost and management accounting study material (CVP analysis): https://www.icai.org/
- CFA Institute — Corporate issuers: measures of leverage: https://www.cfainstitute.org/
