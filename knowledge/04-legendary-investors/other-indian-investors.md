# Other Notable Indian Investors

## Summary
Beyond the five profiled separately, several Indian investors have influential, well-
documented methods: **Raamdeo Agrawal** (QGLP framework, annual Wealth Creation Study),
**Ashish Kacholia** (small/mid-cap growth), **Dolly Khanna** (portfolio managed by
Rajiv Khanna; cyclical and niche small caps), **Sanjay Bakshi** (value investing teacher),
**Mohnish Pabrai** (Dhandho — low risk, high uncertainty) and **Saurabh Mukherjea**
(Coffee Can investing). Their methods are **[Opinion]** — useful templates, not rules.

## Detailed explanation and formulas (INR examples inline)

### Raamdeo Agrawal — QGLP
- **[Fact]** Co-founder of **Motilal Oswal Financial Services**; authored the annual
  **Motilal Oswal Wealth Creation Study** (since 1996), which ranks India's biggest wealth
  creators over 5-year periods. Famous early holding: Hero Honda (1990s).
- **QGLP**: **Q**uality (business & management), **G**rowth (earnings growth), **L**ongevity
  (of quality and growth — moat), **P**rice (favourable valuation).
- Studies find most wealth creators share high ROE, earnings growth, and a favourable P/E
  at purchase **[Fact — as reported in the studies]**.
```
QGLP_score = w_q*quality(ROE, governance) + w_g*growth(EPS CAGR) + w_l*longevity(moat, years of high ROE)
             + w_p*price(PEG or P/E vs history)
```

### Ashish Kacholia — "Big Whale"
- **[Fact]** Mumbai investor; engineering degree (Mumbai University) and MMS from Jamnalal
  Bajaj Institute (per Ashoka University profile). Began in **1993 at Prime Securities**
  (proprietary trading, later head of research), brief stint at Edelweiss, then founded
  **Lucky Securities** (1995 per most profiles; one says 2003 **[Uncertain]**), now Lucky
  Investment Managers. **Co-founded Hungama Digital with Rakesh Jhunjhunwala (1999)**.
  Avoids media; known for diversified small/mid-cap portfolios disclosed in quarterly
  shareholding (≥1% holdings).
- **[Opinion]** Style: scalable, growing small companies with good management, often in
  niche manufacturing/consumer; diversifies across many names.

### Dolly Khanna
- **[Fact]** Chennai-based; portfolio reportedly managed by husband **Rajiv Khanna**
  (founder of Kwality Milk Foods). Holdings disclosed via shareholding patterns.
- **[Opinion]** Style: small caps in cyclical/unglamorous sectors (sugar, chemicals, textiles,
  paper) bought at low valuations, often sold within 1–3 years after re-rating.

### Sanjay Bakshi
- **[Fact]** Professor (MDI Gurgaon, behavioural finance & business valuation), co-founder of
  ValueQuest; blog "Fundoo Professor".
- **[Opinion]** Teaches moats, mental models (Munger), "clone investing", special situations,
  and behavioural biases.

### Mohnish Pabrai
- **[Fact]** Indian-American fund manager (Pabrai Investment Funds), author of
  *The Dhandho Investor* (2007); invests in India too.
- **Dhandho**: "Heads I win, tails I don't lose much" — low downside, high upside bets;
  invest in simple businesses, distressed industries, with a moat, few bets, big bets,
  infrequent bets; copy great investors' ideas ("cloning").

### Saurabh Mukherjea — Coffee Can
- **[Fact]** Founder of Marcellus Investment Managers; author of *Coffee Can Investing* (2018).
- **Coffee Can filter** (as published): revenue growth ≥ 10% **every year** for 10 years and
  ROCE ≥ 15% every year for 10 years, then buy and hold for 10 years without churning.
```
coffee_can = all(rev_growth_y >= 10% for y in last_10y) and all(ROCE_y >= 15% for y in last_10y)
```

## How to use it in trading/investing
- These frameworks can be encoded as screens and compared in backtests (quality-growth vs
  deep value vs small-cap growth).
- Tracking "superinvestor" holdings is possible via quarterly shareholding (only ≥1% stakes
  are disclosed, with a lag) — useful as an idea source, not a signal.

## Common mistakes
- Blind cloning of holdings without knowing entry price or exit.
- Survivorship bias — famous investors are famous because they won; many similar investors failed.

## Sources
- Motilal Oswal — Wealth Creation Study: https://www.motilaloswal.com/
- Mukherjea, S. et al. *Coffee Can Investing: The Low Risk Road to Stupendous Wealth* (2018)
- Pabrai, M. *The Dhandho Investor* (2007)
- Sanjay Bakshi — Fundoo Professor blog: https://fundooprofessor.wordpress.com/
- Ashoka University — Ashish Kacholia profile: https://www.ashoka.edu.in/profile/ashish-kacholia/
- Trendlyne — Ashish Kacholia portfolio & profile: https://trendlyne.com/portfolio/superstar-shareholders/53746/latest/ashish-kacholia-portfolio
- Wikipedia — Raamdeo Agrawal: https://en.wikipedia.org/wiki/Raamdeo_Agrawal
- Trendlyne — Superstar investor portfolios (shareholding-based): https://trendlyne.com/portfolio/superstar-shareholders/index/
