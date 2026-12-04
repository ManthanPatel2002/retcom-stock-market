# Adding and Withdrawing Money — Ledger ("Wallet"), Segregation, Upfront Margin, Settlement, Payouts

## Summary
The broker "wallet" is not a wallet in the payments sense. It is the client's **ledger
balance** in the broker's back office: money the client has paid in, plus credits from sales,
minus debits for purchases, charges and losses. The cash itself sits in the broker's
**segregated client bank accounts** and, at end of day, is mostly **upstreamed to the clearing
corporation** (as cash, lien on FDs, or pledge of MF overnight-scheme units). Brokers may not
use it for their own purposes or for other clients, and may not create bank guarantees from it
(since 2023). Money comes in by **UPI**, **net banking** (via payment gateways) or bank transfer
(**NEFT/RTGS/IMPS** to a client-specific virtual account), always **from the client's own linked
bank account**. Withdrawals are paid out to a linked bank account, normally **by the next
working day**. Balances not withdrawn are returned under **running-account settlement**
(monthly or quarterly, per the client's choice). From Feb 2025, **qualified stock brokers**
must also offer either **UPI block** trading (money stays blocked in the bank like IPO ASBA) or
a **3-in-1 account** (as of Dec 2026).

## Details

### 1. Ledger structure (back office) **[typical industry practice]**
```
ledger_balance       = Σ pay-ins − Σ payouts + Σ sale proceeds − Σ purchase cost − charges ± realised F&O P&L / MTM
available_margin     = ledger_balance (cash) + collateral value after haircut (pledged shares, ≤ 50% non-cash for F&O)
                       − margin used (SPAN + exposure + cash-segment VaR/ELM + premium paid)
                       + unrealised intraday credit (brokers differ; often only after settlement)
withdrawable         = min(ledger_balance − unsettled sale credit − margin blocked − debits pending, cash part)
```
- **Sale proceeds** are usable for new buys the same day (brokers typically give 80–100% "credit"
  for delivery sales via the early pay-in mechanism) but are **withdrawable only after T+1 settlement**.
- **Pledge collateral** gives margin for F&O/intraday but is **never withdrawable** as cash.
- **Negative ledger** (debit balance) triggers interest/penalty (often 0.05%/day **[typical
  practice]**) and square-off of positions.

### 2. Adding money (pay-in)
| Method | How it works | Speed | Charge to client (typical, as of Dec 2026) |
|---|---|---|---|
| UPI (collect/intent) | App generates UPI intent; client approves in UPI app; broker's PG/bank confirms; ledger credited | Seconds | Free at most brokers |
| Net banking via payment gateway | Redirect to bank through a PG (e.g. Razorpay, Atom, BillDesk) | Seconds–minutes | Some brokers charge ~₹9 + GST |
| NEFT/RTGS/IMPS | Transfer to the broker's client-specific virtual account (unique per client) | Minutes–hours | Free |
| UPI block (QSB facility) | Amount blocked in the client's bank via UPI mandate; debited only for settlement obligations | Block at order time | Free; per-block limits apply **[Changes often]** |
| 3-in-1 account | Bank + trading + demat at one group (e.g. bank-owned brokers); funds stay in the bank and are blocked/debited as needed | — | — |
**[Fact]** Third-party payments are not allowed. The source account must be one of the
client's linked bank accounts. Brokers verify the payer account (UPI VPA / bank reference) and
refund mismatches.

### 3. Client-fund protection rules **[Fact, as of Dec 2026]**
- **Segregation**: client funds are kept in designated client bank accounts, separate from the
  broker's own funds. The Stock Brokers Regulations 2026 put this in the regulations themselves.
- **Upstreaming**: by end of day, client funds go to the CC (cash, FD lien, or MF overnight-fund
  pledge). This lets the CC see and protect them (SEBI Dec 2023 circular).
- **No bank guarantees** on client funds (from 1 May 2023; existing ones wound down by Sept 2023).
- **Daily reporting**: brokers report client-wise balances to exchanges. Exchanges cross-check them
  against bank balances and **CC data** (monitoring of client funds).
- **Investor-level visibility**: clients get daily/monthly SMS/email of fund and securities
  balances from exchanges/depositories, a statement of account, and the depository **CAS**.

### 4. Upfront margin and peak-margin effect on the ledger
- **[Fact]** All margins (VaR + ELM in cash, SPAN + exposure in F&O, full premium for option buys)
  must be collected **before** the trade. Shortfalls attract penalties, which are passed to the
  client ([margin rules](../02-official-sources/margin-rules.md)).
- **[Fact]** Intraday P&L credit cannot be used beyond what the rules permit, and losses
  are debited the same day (MTM).

### 5. Withdrawals (payout)
```
request (app) → broker checks withdrawable (after margins, unsettled credits, pending charges)
→ batch payout file to bank (NEFT/IMPS) → credit to the linked bank account
cut-offs: requests before a broker cut-off (often ~17:00–19:00 IST on trading days) → paid by next working day
          ([typical practice]; some brokers offer instant payout up to a limit via IMPS)
regulation: funds must be paid within 1 working day of pay-out unless the client has authorised a running account
```

### 6. Running-account settlement (RAS) **[Fact, SEBI Dec 2023 circular]**
- The client chooses **monthly** or **quarterly** settlement. The broker transfers the client's
  free balance to the bank on the **first Friday or Saturday** of the month/quarter, per the
  exchange calendar.
- Retention allowed at settlement: margin needed for open positions, plus a buffer (e.g. up to 125%
  of margin requirement in derivatives, or a day's turnover in cash) **[Uncertain — check the current SEBI stock-broker master circular]**.
- Accounts with **no trades for 30 days** are settled within the next 3 working days.
- Securities and funds statements are sent with the settlement.

## Flows / rules / examples (INR)
**Ledger walk-through (illustrative)**:
| Day | Event | Ledger | Withdrawable |
|---|---|---|---|
| Mon | Add ₹50,000 by UPI | 50,000 | 50,000 |
| Mon | Buy 20 shares @ ₹1,500 (delivery) + ₹16 charges | 19,984 | 19,984 |
| Tue | Sell 20 @ ₹1,600 (proceeds ₹32,000 − ₹40 charges incl. DP) | 51,944 | 19,984 (sale credit unsettled) |
| Wed | Sale settles (T+1) | 51,944 | 51,944 |
| Wed | Withdraw ₹51,944 before cut-off | 0 | 0 → bank credit Thu |

**Quarterly RAS**: client with ₹12,000 idle and no positions → transferred to the bank on the
quarter's first Friday/Saturday, even without a request.

## Relevance for Retcom
- Show users that "funds added to broker" are protected, but are not a bank deposit, and that
  sale proceeds are withdrawable only after T+1.
- For position sizing, use **available margin** (not ledger balance) from the broker API.
- Retcom must not collect client trading money unless it is a registered broker.

## Sources
- SEBI — Settlement of running account (Dec 2023 circular, Friday/Saturday option): https://taxmann.com/post/blog/sebi-allows-tms-to-settle-client-accounts-on-fridays-and-or-saturdays-offering-flexibility-easing-operations
- NSE — Members' FAQs on actual settlement of funds and securities: https://www.nseindia.com/static/trade/members-faqs-actual-settlement-of-funds-and-securities
- BSE — FAQs on settlement of running account: https://www.bseindia.com/downloads1/FAQs_on_Settlement_of_Running_Account.pdf
- Business Standard — SEBI bars bank guarantees on client funds (Apr 2023): https://www.business-standard.com/markets/news/sebi-bars-brokers-from-creating-bank-guarantees-using-client-funds-123042500894_1.html
- Business Standard — upstreaming of client funds (Jun 2023): https://www.business-standard.com/markets/news/sebi-makes-rule-for-upstreaming-of-client-funds-by-brokers-to-clear-corps-123060801106_1.html
- Business Standard — QSBs to offer UPI block or 3-in-1 from 1 Feb 2025: https://business-standard.com/markets/news/stock-brokers-to-offer-upi-based-fund-blocking-or-3-in-1-account-from-feb-1-124100200562_1.html
- NSE circular on UPI block mechanism (secondary market): https://nsearchives.nseindia.com/content/circulars/INSP65041.pdf
