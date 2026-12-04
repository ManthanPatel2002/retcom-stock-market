# News Impact Playbook — How Each News Type Moves Markets, and Trading Rules Around News

## Summary
News moves prices only by **changing expectations** about cash flows, discount rates or
risk. The size of the move depends on **surprise × relevance × positioning**. This playbook covers
twelve news types: what each changes, which sectors and stocks respond, how long the effect lasts,
and Indian examples. It then gives **trading rules around news**: pre-event volatility, gaps,
options **IV crush**, "buy the rumour, sell the news", **post-earnings drift**, and a **verification
procedure** against fake or rumour-based trades. Macro events and timing are in the
[economic calendar](economic-calendar.md). Sector sensitivities are in the
[macro-sector matrix](../13-economics-macro/macro-sector-impact-matrix.md). Global transmission is in
[global factors](../10-global-markets/global-factors-india.md). Examples are illustrative history,
not rules (as of 5 Dec 2026).

## Details

### 1. News types → impact map
| News type | What changes | First-order movers | Typical duration | Indian example |
|---|---|---|---|---|
| **Monetary policy** (RBI/Fed) | Discount rate, liquidity, FX | Banks, NBFCs, realty, autos, bonds, INR; IT via INR | Hours–weeks; trend if a cycle turns | RBI 4 May 2022 surprise hike: Sensex −2.3% |
| **Inflation data** | Rate expectations | Same as above; FMCG margins (input costs) | Days | US hot CPI Sep 2022 → global sell-off |
| **Jobs / growth data** | Growth and rate expectations | Cyclicals, IT (US demand) | Days | Aug 2024 weak US NFP + yen carry unwind → Nifty ≈ −2.7% (5 Aug 2024) |
| **Geopolitics / war** | Risk premium, oil, supply chains | Whole market ↓; defence ↑; oil-users ↓; upstream ↑; gold ↑ | Sharp shock; often recovers within weeks unless oil stays high | Russia invades Ukraine 24 Feb 2022: Nifty ≈ −4.8% in a day |
| **Elections** | Policy continuity | PSUs, infra, defence, capital goods | Day 1 shock; then policy-driven | 4 Jun 2024 results: Nifty −5.9%, PSU stocks −10–20%; recovered within weeks |
| **Government policy** (taxes, PLI, capex, bans, duties) | Sector profits | The targeted sector | Long (structural) | 20 Sep 2019 corporate-tax cut: Sensex +5.3% in a day |
| **Regulatory change** (SEBI, RBI, sector regulators) | Business model | Directly regulated firms | Long | SEBI F&O curbs (Oct 2024) → capital-market stocks fell; RBI restrictions on specific lenders (e.g. Paytm Payments Bank, Jan 2024 → stock −40% in days) |
| **Company results** | Earnings, guidance | The stock, peers | Day 1 + drift (PEAD) for weeks | Infosys FY24 guidance miss (Apr 2023): stock ≈ −9–10% on day 1 |
| **Management changes** | Execution and governance risk | The stock | Days–months | Infosys CEO Vishal Sikka resigns (18 Aug 2017): stock ≈ −9.6% |
| **M&A / demergers** | Value, synergy, dilution | Target ↑ usually; acquirer mixed | Days–months | HDFC–HDFC Bank merger announced 4 Apr 2022: both ≈ +9–10% on day 1 |
| **Credit rating changes** | Cost of capital, eligibility | Sovereign: whole market/INR/bonds; corporate: the issuer | Days | S&P upgrade of India to BBB (14 Aug 2025); corporate downgrades of distressed issuers (e.g. DHFL 2019) |
| **Order wins / contracts** | Revenue visibility | Capital goods, defence, EPC, IT | Day 1 pop; matters if order book/revenue ratio changes | Defence PSU rallies on large ministry orders (2023–25) |
| **Short-seller / governance reports** | Governance, solvency risk | Group stocks | Weeks–months | Hindenburg on Adani (24 Jan 2023): group lost > US$100 bn market value within weeks |

### 2. Size of the reaction (heuristic, code-ready) **[Strategy — calibrate on data]**
```
expected_move_pct ≈ k × z_surprise × relevance × (1 + crowding)
  z_surprise : (actual − consensus) / stdev(historical surprises)   (results: EPS/revenue vs consensus)
  relevance  : 1.0 direct (own results, own sector rule), 0.5 sector, 0.2 macro-indirect
  crowding   : 0..1 (high when the stock is near highs with high delivery/OI build-up, or heavily shorted)
  k          : calibrated from past events of the same type
also: compare with the options-implied move (straddle ≈ 0.8 × σ_implied × √t) before the event
```

### 3. Trading rules around news **[Strategy unless marked]**
| Situation | Rule |
|---|---|
| **Before a high-impact event** | No new leveraged positions within the event window ([event calendar](../19-events/event-calendar.md) rules); cut size or hedge open swing positions; widen stops only by cutting size (same ₹ risk) |
| **Overnight gaps** | A gap can jump straight past the stop. Size so that a gap equal to 2× the stock's typical gap is survivable. Never assume the stop fills at its price |
| **Opening after big news** | Avoid market orders in the first 5–15 minutes; wait for the opening range ([intraday playbook](../20-recommendation-playbooks/intraday-playbook.md)) |
| **IV crush** | Implied volatility rises into scheduled events and collapses right after. Long options bought before results often lose even when the direction is right **[Fact]** ([implied volatility](../14-derivatives/implied-volatility.md)) |
| **Buy the rumour, sell the news** | When a widely expected positive event (rate cut, index inclusion, budget scheme) arrives, prices often fall because it was priced in. Measure the pre-event run-up: > 2× normal drift into the event → no new longs on the news day |
| **Post-earnings drift (PEAD)** | Big positive surprises tend to keep drifting for weeks, more in mid/small caps **[Fact — documented globally; India evidence mixed, test it]** ([results-season playbook](../19-events/results-season-playbook.md)) |
| **News in a down-trend** | Good news that cannot lift a stock above resistance is a warning; bad news that fails to break support can mark a low **[Opinion]** |
| **Second-order effects** | Trade the clearest beneficiary or loser only (e.g. oil spike → OMCs), not every link in the chain |

### 4. Market-hours vs after-hours news
- **During 09:15–15:30**: price adjusts in minutes. Most retail entries after a headline are late.
  Prefer to plan around the next session.
- **After 15:30 / overnight (US data, results after close)**: the reaction is in the next opening gap.
  GIFT Nifty and ADRs (Infosys, Wipro, HDFC Bank) give an early read. Closing auction and post-close
  rules: [auctions](../18-market-microstructure/auctions-sessions-closing-price.md).
- **Price bands/circuits** can stop a stock's adjustment for days (small caps). Liquidity vanishes.

### 5. Event-driven option structures
Defined-risk only for retail. Long straddles/strangles only when the implied move is cheap vs history.
Iron condors/flies when it is rich ([options playbook](../20-recommendation-playbooks/options-playbook.md)).

### 6. Verifying news
```
1. Source tier: official filing / regulator / ministry (tier 1) or wire (tier 2)? If neither → do not act.
2. Find the primary document: NSE/BSE announcement, SEBI/RBI/PIB release ([primary sources](primary-sources.md)).
3. Check the timestamp: is this new, or an old story recirculated? (old PDFs and screenshots spread on social media)
4. Check the numbers: consolidated vs standalone, YoY vs QoQ, one-offs, base year.
5. Rumours about listed companies: look for the company's clarification under LODR Reg 30(11)
   (top 100/250 companies must confirm or deny market-moving rumours within 24 hours).
6. Social/Telegram "tips", fake screenshots of "SEBI orders" or "big orders": ignore. SEBI has repeatedly acted
   against pump-and-dump networks using such channels.
7. If unverified but already moving the price → treat it as volatility, not information: reduce size, no new entry.
```

## Flows / rules / examples (INR)
**Results trade with IV crush (illustrative)**: a stock at ₹1,000; the ATM straddle costs ₹60 (implied move
±6%; about 7 days to expiry, IV 55%). Results: the stock rises 4% and IV falls to 30% → the call is worth ~₹44, the put ~₹3
→ straddle ₹47 → **−₹13 per share (−22%)** despite a 4% move (Black–Scholes values, r = 6.5%). Direction was right, the structure was wrong.

**Rumour check**: a Telegram post claims "Company X wins ₹5,000 crore order". There is no NSE/BSE filing,
and the company website and PIB/ministry show nothing. Price is up 8% on high volume → no trade. The next day the
company files a clarification: "no such order". The stock gives back the gains.

### 7. Automated news scoring (for the future pipeline) **[Strategy — calibrate on data]**
```
relevance   = 1.0 if company named in a filing about itself; 0.6 if sector/peer news; 0.3 if macro only
freshness   = 0.5 ** (age_hours / half_life_hours)         # half_life: 6 h intraday, 48 h swing, 30 d long-term
credibility = {tier1: 1.0, tier2: 0.8, tier3: 0.5, tier4: 0.2, tier5: 0.0}    # tiers as in §6 and sources files
sentiment   ∈ [-1, +1]  (model or rule based; neutral = 0)
news_score  = relevance × freshness × credibility × sentiment
duplicate   : same story if (same company, same event_type, |Δt| < 24 h, text similarity ≥ 0.85) → keep earliest, highest-tier copy
```
- **Event-type classes** (store as a label): results, guidance, order win, M&A, rating change,
  management/auditor change, regulatory action, litigation, pledge, policy (RBI/SEBI/Budget),
  macro data, global. Impact maps per class are in §1.
- **Analyst rating changes** (broker upgrades/downgrades, target changes) are tier-3 opinion: they
  move prices for a day or two in large caps but have conflicts of interest; use them only as a
  sentiment input, never as the reason for a suggestion **[Opinion]**.
- **Social-media sentiment** (X, Telegram, forums) is noisy and manipulable; at most a contrarian
  "crowding" warning for small caps, never a buy trigger.
- **[Fact]** A language model's summary of news is not a source. Every stored item keeps the
  original URL, publisher, published time (UTC) and fetch time.

## Relevance for Retcom
- Every recommendation should list **the news items considered** (with source tier and timestamp) and the
  **scheduled events inside its holding period**, and adjust size/confidence by the rules above.
- Never generate an idea from tier-4/5 news alone.
- These rules are summarised as a checklist in [NEWS-CHECK-WORKFLOW](NEWS-CHECK-WORKFLOW.md).

## Sources
- Bernard, V. & Thomas, J. (1989), "Post-Earnings-Announcement Drift", *Journal of Accounting Research* 27.
- SEBI — LODR amendments (verification of market rumours, Reg 30(11)) and May 2024 industry-standards circular: https://www.sebi.gov.in/legal/circulars/
- Historical moves (as reported at the time): Russia–Ukraine 24 Feb 2022, Business Standard: https://www.business-standard.com/ ; 4 Jun 2024 election-day fall, Reuters: https://www.reuters.com/world/india/ ; Corporate-tax cut 20 Sep 2019, Economic Times: https://economictimes.indiatimes.com/ ; HDFC merger 4 Apr 2022, Mint: https://www.livemint.com/ ; Hindenburg–Adani, Reuters: https://www.reuters.com/business/ ; Infosys 17 Apr 2023, Moneycontrol: https://www.moneycontrol.com/
- S&P Global Ratings — India upgraded to BBB (14 Aug 2025): https://www.spglobal.com/ratings/
- Knowledge-base files linked above.
