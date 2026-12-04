# Monetary Policy, Liquidity, the Yield Curve and Rate Transmission

## Summary
The RBI's **Monetary Policy Committee (MPC)** sets the **repo rate** to keep CPI inflation at
4% ± 2%. Policy works through **liquidity** (how much spare cash banks hold), the **overnight
rate** (the weighted average call rate, WACR, is the operating target), **bank lending and
deposit rates** (fast for repo-linked loans, slow for MCLR loans) and the **bond yield curve**.
These change company costs, consumer demand, the rupee and the discount rate on all assets.
Stocks usually react to the **surprise and the guidance** (stance, vote split, projections),
not to the move itself. Policy history and the data calendar are in
[RBI and macro](../02-official-sources/rbi-and-macro.md). As of **4 Dec 2026**: repo
**6.00%** (+50 bp, unanimous), stance "calibrated tightening"; 10-year G-sec traded around
**7.3–7.4%** in Oct 2026 (3-year high), easing to ~7.2–7.3% in mid-Nov 2026 as crude fell
**[Changes often — fetch live from CCIL/RBI]**.

## Detailed explanation

### 1. Toolkit **[Fact]**
| Tool | What it does | Market effect |
|---|---|---|
| **Repo rate** (policy rate) | Rate at which RBI lends to banks against G-secs | Anchor for all short rates |
| **SDF** (repo − 25 bp) | Floor: banks park surplus cash without collateral | Floor of overnight rates when liquidity is in surplus |
| **MSF** (repo + 25 bp) = Bank Rate | Ceiling: emergency borrowing | Ceiling when liquidity is short |
| **CRR** | % of deposits held as cash with RBI (no interest) | Cut → releases liquidity, helps bank NIM |
| **SLR** | % of deposits in G-secs/approved securities | Captive demand for G-secs |
| **OMO** (purchase/sale of G-secs) | Permanent liquidity injection/absorption | OMO buys → lower yields |
| **VRR / VRRR** auctions | Temporary liquidity injection/absorption | Fine-tunes WACR within the corridor |
| **FX swaps / forex intervention** | Rupee management; affects rupee liquidity | Selling dollars drains rupee liquidity |
| **Forward guidance (stance)** | accommodative / neutral / withdrawal of accommodation / tightening language | Moves the yield curve before rates change |

### 2. Liquidity
```
system_liquidity ≈ net LAF position (RBI absorption − injection), reported daily by RBI
surplus  → WACR trades near SDF (below repo) → easier conditions than repo suggests
deficit  → WACR near/above repo up to MSF → tighter than repo suggests
effective_policy_rate = WACR (watch it, not just the repo)
```
Drivers of liquidity: government cash balances (tax dates mid-quarter drain liquidity),
currency in circulation (festival season drains), RBI FX intervention, OMOs, CRR changes.

### 3. Transmission to banks and borrowers
| Channel | Speed | Detail |
|---|---|---|
| EBLR loans (external benchmark, mostly repo-linked) | Immediate to 3 months | Home, MSME, retail loans since Oct 2019 |
| MCLR loans | 6–12 months | Reset dates; based on cost of funds |
| Deposit rates | 3–12 months | Fixed deposits reprice at maturity |
| Bond yields / CP / CD rates | Immediate | Corporate borrowing costs, NBFC funding |
**Bank NIM effect [Fact + Opinion]**: in a hiking cycle, banks with a high EBLR share of loans
and a high CASA share (cheap deposits) see NIMs **rise first** (assets reprice before
deposits). In a cutting cycle, NIMs compress first. NBFCs with fixed-rate loans and
market borrowing gain from cuts and suffer from hikes.

### 4. The yield curve
```
term_spread  = 10Y G-sec − 91-day T-bill (or − repo)
inverted if term_spread < 0      ; steep if > ~150 bp
corporate_spread = AAA corporate yield (same tenor) − G-sec yield   (credit stress gauge)
```
| Shape | Usual meaning |
|---|---|
| Steepening (long rates up faster) | Inflation or fiscal worries, heavy borrowing supply |
| Flattening due to short rates rising | Tight policy; growth slowdown later |
| Inversion | Market expects cuts and a slowdown (more reliable in the US than India) |
| Corporate spreads widening | Credit stress (2018 IL&FS: AAA–G-sec and NBFC spreads widened sharply) |

**Bond price maths**: `ΔP/P ≈ −ModDuration × Δy`. A 10-year G-sec with modified duration ~7:
a +50 bp yield rise ≈ **−3.5%** price fall. For stocks, a lower discount rate raises the
present value of distant cash flows most, so long-duration growth stocks are most sensitive.

### 5. Policy-rate benchmarks (for judging stance)
```
real_policy_rate = repo − expected CPI (RBI 4-quarter-ahead projection)   # neutral real rate for India often put at ~1–1.5% [Opinion/Uncertain]
Taylor-type rule (illustrative): repo* = r_neutral + π_expected + 0.5 (π − 4) + 0.5 × output_gap
```
Example (Dec 2026): CPI ~6%, inflation expected near 5.5% next year, r_neutral 1.25%, output
gap +0.5 → repo* ≈ 1.25 + 5.5 + 0.5 × 2 + 0.25 = **8.0%** vs actual 6.00% → policy still easy by
this rule, so the market prices further hikes. **[Opinion]** These rules are illustrations,
not RBI's method.

### 6. Global link: the Fed and the rate differential
`differential = India 10Y − US 10Y`. A narrowing differential (Fed hikes, India cuts) tends to
reduce debt FPI inflows and weaken the rupee. Index inclusion of Indian G-secs (JP Morgan
GBI-EM from June 2024; Bloomberg EM index from 2025) added passive debt flows that make
yields more sensitive to global flows **[Fact; weights change — check]**.

### 7. Reading an MPC statement (checklist)
1. Rate decision vs consensus (surprise in bp). 2. Stance wording change. 3. Vote split (6–0 vs
4–2). 4. CPI and GDP projections vs the previous policy. 5. Liquidity measures (CRR, OMO,
VRRR). 6. Regulatory announcements (risk weights, LCR, gold loans) — these often move bank and
NBFC stocks more than the rate.

## Formulas / examples (INR)
**EBLR transmission**: ₹50 lakh home loan, 20 years, rate 8.50% → EMI ≈ ₹43,391. After +75 bp
(repo 5.25% → 6.00%) the rate is 9.25% → EMI ≈ ₹45,793 (+₹2,402/month, +5.5%), or the tenure
extends. This is why housing demand and real-estate stocks react to hiking cycles.
`EMI = P × i × (1+i)^n / ((1+i)^n − 1)`, i = annual_rate/12, n = months.

## How to use it in trading/investing
- **Macro regime**: tightening if repo was raised in the last 6 months or WACR > repo for 20+
  days. Easing if cut or WACR < repo − 15 bp persistently.
- Policy days: no new short-option positions on index/banks into the announcement (10:00 IST).
  Expect larger moves when the outcome differs from consensus.
- Bank stock selection in a hiking cycle: favour high EBLR share + high CASA. In a cutting cycle:
  favour NBFCs (falling funding costs) and banks with sticky deposits.

## Common mistakes
- Looking at repo alone and ignoring liquidity (WACR) and regulatory measures.
- Assuming all banks gain from hikes (deposit-heavy, fixed-rate lenders may not).
- Treating US-style yield-curve inversion as a reliable recession signal in India.

## Sources
- Trading Economics — India 10Y yield news (Nov 2026): https://tradingeconomics.com/india/government-bond-yield/news/601827
- RBI — Monetary Policy Statements and MPC resolutions: https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx
- RBI — Monetary Policy Report (half-yearly): https://www.rbi.org.in/Scripts/HalfYearlyPublications.aspx?head=Monetary%20Policy%20Report
- RBI — Money market operations (daily liquidity, WACR): https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx
- RBI circular — External benchmark based lending (Sept 2019): https://www.rbi.org.in/
- Business Standard — RBI MPC Dec 2026 (repo 6%): https://www.business-standard.com/finance/news/rbi-mpc-december-2026-repo-rate-hike-inflation-growth-gdp-sanjay-malhotra-126120400168_1.html
- Kotak Neo — 10-year yield 3-year high above 7.37% (Oct 2026): https://www.kotakneo.com/news/global-markets/india-10-year-bond-yield-hits-3-year-high-rbi-liquidity-measures/
- Taylor, J. B. (1993), "Discretion versus policy rules in practice", *Carnegie-Rochester Conference Series* 39.
