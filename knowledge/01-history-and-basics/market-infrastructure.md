# Market Infrastructure: Exchanges, Brokers, Depositories, Clearing, Settlement

## Summary
A trade in India passes through five layers: **investor → broker (trading member) →
exchange (matching) → clearing corporation (guarantee, netting) → depository (shares)
and clearing banks (money)**. SEBI regulates all of them. These are called **Market
Infrastructure Institutions (MIIs)**: stock exchanges, clearing corporations and depositories.
Equity cash trades settle on **T+1** (optional T+0 for a limited list).

## Detailed explanation

### Participants

| Entity | Role | Indian examples |
|---|---|---|
| **Stock exchange** | Runs the order book, matches orders, lists securities, monitors trading | NSE, BSE, MSE (Metropolitan Stock Exchange) |
| **Clearing corporation (CC)** | Central counterparty (CCP): becomes buyer to every seller and seller to every buyer; computes obligations, collects margins, guarantees settlement | NSE Clearing Ltd (NCL), Indian Clearing Corporation Ltd (ICCL, BSE) |
| **Depository** | Holds securities electronically (demat) | NSDL, CDSL |
| **Depository Participant (DP)** | Agent through which an investor opens a demat account (often the broker or a bank) | Brokers, banks |
| **Stock broker / trading member** | Places orders on the exchange on behalf of clients; collects margins | Full-service and discount brokers |
| **Clearing member** | Settles trades with the CC (a broker may be a self-clearing member or use a professional clearing member) | |
| **Clearing bank** | Moves funds between members and the CC | Designated banks |
| **Registrar & Transfer Agent (RTA)** | Maintains company shareholder records, handles corporate actions | KFin Technologies, MUFG Intime (formerly Link Intime), CAMS (MFs) |
| **Custodian** | Holds assets for institutions (FPIs, MFs) | Large banks |
| **Merchant banker** (book-running lead manager) | Manages public issues: due diligence, drafting DRHP/RHP, pricing, marketing; SEBI-registered | Investment banks (Kotak, ICICI Securities, Axis Capital, etc.) |
| **Credit rating agency (CRA)** | Rates debt instruments and issuers; SEBI-registered (CRA Regulations 1999) | CRISIL, ICRA, CARE, India Ratings, Acuité, Brickwork, Infomerics |
| **Investment adviser / research analyst** | Advice for a fee / published research and recommendations; SEBI-registered | See [compliance](../08-behaviour-and-compliance/sebi-ra-ia-compliance.md) |
| **Other regulators** | RBI (banks, NBFCs, money/forex markets, G-secs), IRDAI (insurance), PFRDA (pensions/NPS), IFSCA (GIFT City) | |
| **SEBI** | Regulator | |

### Accounts an investor needs
1. **Trading account** with a broker (places orders).
2. **Demat account** with a DP (holds shares). Each demat account has a 16-character ID
   (NSDL starts with `IN` + 14 digits; CDSL is 16 digits).
3. **Bank account** linked for funds (UPI or net banking).
- **[Fact]** KYC is done once and stored with KYC Registration Agencies (KRAs); PAN is
  mandatory for securities market transactions. Nomination (or explicit opt-out) is required.

### Life of an equity delivery trade (T+1)
1. **T (trade day)**: client places order → broker's risk system checks margin (100%
   upfront for delivery buy; for sells, shares are blocked via **early pay-in** or
   eDIS/TPIN or DDPI authorisation) → order goes to exchange → matched by **price-time
   priority** → trade confirmation and **contract note** (must be sent within 24 hours).
2. **T (evening)**: CC computes net obligations per clearing member (multilateral netting:
   for each stock, buys and sells are netted).
3. **T+1 (morning)**: **pay-in** — sellers' shares and buyers' funds go to CC.
   **Pay-out** — CC delivers shares to buyers' demat and funds to sellers (same day).
4. **Short delivery** (seller fails to deliver): the CC conducts an **auction** (on T+1);
   the defaulting seller pays the auction price and penalty. If the auction also fails, the
   trade is **closed out** at a price set by the exchange's close-out rules.
   **[Changes often]** auction/close-out rules — check NSE Clearing.

**[Fact]** Since 2023 (SEBI "direct pay-out" framework), securities bought are credited
directly from the CC to the client's demat account, not via the broker's pool account.
Client funds are reported and checked daily; brokers must upstream clients' funds to the CC.

### Intraday trades
- An intraday buy and sell of the same stock on the same day by the same client are
  netted; no delivery happens; only the price difference is settled.

### Derivatives settlement
- **Futures**: **mark-to-market (MTM)** settled daily in cash (T+1) using the daily
  settlement price; final settlement at expiry.
- **Options**: premium settled T+1; on expiry, **stock F&O is physically settled**
  (in-the-money stock options and open stock futures result in delivery of shares) since
  2018–2019; **index F&O is cash settled**.

### Investor protection layers
- **[Fact]** **Settlement Guarantee Fund (SGF / Core SGF)** at each CC covers member defaults.
- **[Fact]** **Investor Protection Fund (IPF)** at each exchange compensates investors of a
  defaulting broker up to a limit **[Changes often]**.
- **[Fact]** Segregation: client securities must not be used by the broker; pledged
  collateral uses the **margin pledge/re-pledge** mechanism (since 2020).

## Formulas / examples (INR)

**Multilateral netting (per stock, per clearing member)**
```
net_qty  = sum(buy_qty) - sum(sell_qty)
net_cash = sum(sell_qty * sell_price) - sum(buy_qty * buy_price)
if net_qty > 0 → member receives net_qty shares; if < 0 → member delivers |net_qty|
if net_cash > 0 → member receives funds; else pays
```
Example: broker clients buy 500 RELIANCE @ ₹1,300 and sell 300 @ ₹1,302 →
net_qty = +200 (receive), net_cash = 300×1,302 − 500×1,300 = 3,90,600 − 6,50,000 = −₹2,59,400 (pay).

**Settlement date**
```
settlement_date = next_trading_day(trade_date, n=1)   # T+1; skip weekends & exchange settlement holidays
```
Note: exchange **trading holidays** and **settlement (clearing) holidays** can differ —
keep both calendars.

## How to use it in trading/investing
- Shares bought today are not in demat until T+1; selling them on T is a "BTST" (buy today
  sell tomorrow) — selling on T+1 before credit carries short-delivery risk if the buy
  side fails.
- Corporate-action eligibility depends on settlement: to get a dividend, you must hold the
  shares at the end of the **record date** → with T+1, buy at the latest on the
  trading day **before** the ex/record date (ex-date = record date under T+1).

## Common mistakes
- Treating trade date as settlement date in P&L or holdings code.
- Forgetting exchange settlement holidays when computing T+1.
- Assuming index options can be physically settled (they are cash settled; stock options are physical).

## Sources
- SEBI — Market Infrastructure Institutions: https://www.sebi.gov.in/
- NSE Clearing — Clearing & settlement (equity): https://www.nseindia.com/static/products-services/clearing-settlement-equity
- NSE Clearing Ltd: https://www.nscclindia.com/
- BSE ICCL: https://www.icclindia.com/
- NSDL: https://nsdl.co.in/
- CDSL: https://www.cdslindia.com/
- SEBI master circular chapter — Settlement (incl. direct pay-out of securities to client demat accounts): https://www.sebi.gov.in/sebi_data/commondocs/dec-2024/RE_Chapter%203%20-%20Settlement%20FINAL_p.pdf
- Zerodha Varsity — Clearing and settlement: https://zerodha.com/varsity/chapter/clearing-and-settlement-process/
