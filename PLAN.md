# PLAN — Financial Advisor agent system (APPROVED 2026-12-05: all defaults; built — status in NOTES.md)

Design: [ARCHITECTURE.md](ARCHITECTURE.md). The previous plan (news sync, done) is archived in `docs/plans/2026-12-05-news-sync-PLAN.md`.
Knowledge used: see ARCHITECTURE.md header. No `_inbox/chatgpt-architecture.md` exists. The ChatGPT share link
only showed the title "Create Stock Market Knowledge Base", with no readable content.

## Decisions I need from you (defaults are marked; reply "approve" to accept all defaults)
1. **Broker API for live prices + option chain**: (a) **Upstox (free API, default)**, (b) Angel SmartAPI (free), (c) Kite Connect ₹500/month, or (d) none for now. With (d), intraday and live options recs are disabled and only EOD swing/long-term run. The default needs your API key in `.env`.
2. **Paper capital and risk**: default **₹5,00,000 capital, 0.5% risk per trade, 5% total open risk, −2% daily stop** (all editable in `risk.toml`).
3. **Models / cost**: default orchestrator + performance-reviewer = Opus, specialists = Sonnet, **$ cap per run**: premarket 3, intraday 1, EOD 4, weekly 5 (about 15 intraday runs/day → please confirm the budget).
4. **Schedule method**: default **systemd user timers + `claude -p`** (durable, local DB access). Alternative: Claude Desktop scheduled tasks.
5. **Self-improvement**: default **auto-apply after the backtest + shadow paper check passes, notify you, rollback anytime**. Alternative: hold each change for your OK.
6. **Options**: default **defined-risk only** (buying and spreads), Nifty/Sensex weekly + liquid stock options.
7. **Universe**: default **Nifty 200** for swing/long-term, F&O stocks for intraday/options.

## Tasks (in order; each ends with tests + ruff + mypy strict)
**A. Claude Code layer (`Retcom/.claude/`)**
1. `agents/`: financial-advisor + 9 specialists (frontmatter: tools allowlist, model, skills, no Write/Edit for specialists).
2. `skills/`: news-check, global-cues, commodity-fx-check, flow-analysis, technical-scan, fundamental-scorecard,
   options-chain-analysis, risk-sizing, recommendation-report, regime-check, daily-review. Each cites its knowledge files.
3. Commands (skills, `disable-model-invocation: true`): /advisor-premarket, /advisor-intraday, /advisor-eod,
   /advisor-weekly, /advisor-review, /advisor-status.
4. Hooks + `settings.json`: block order calls and knowledge writes; validate AgentReport on SubagentStop; Bash allowlist.

**B. Python `src/retcom_market/advisor/` (reuse `news/http.py`, `news/query.py`, Yahoo provider, models)**
5. Rules table (dated charges, lot sizes, expiry days, holidays) per `rules-data-spec.md`.
6. Data connectors + validation + snapshots: global/macro (yfinance, FRED), broker API (prices, chain), NSE/BSE archive
   probes (bhavcopy, FII/DII, participant OI, deals), manual-import loader for `data/raw/inbox/`.
7. Indicators (SMA/EMA/RSI/MACD/ATR/VWAP/ADX, breadth), regime classifier, playbook scanners (intraday I1–I5,
   swing, long-term screen, options), fundamentals scorecard, options analytics (PCR, max pain, IV rank, build-up).
8. Risk engine (sizing, limits, veto reason codes) + cost model.
9. CLI `python -m retcom_market.advisor …` (JSON output for agents).

**C. Storage and tracking**
10. Schema `advisor` + migration 0002 (tables in ARCHITECTURE §8); rec submit/list; state machine.
11. Paper tracker + watcher service (fills, stops, square-off, charges, P&L, R, MAE/MFE).
12. Performance metrics, per-agent scoring, backtest harness (walk-forward), shadow versions, CHANGELOG + rollback.

**D. Run it**
13. systemd timers + watcher unit (`deploy/`), trading-day check, notifications, reports folder.
14. Dry run pre-market → intraday → EOD on live or latest data (paper only); show sample outputs.
15. NOTES.md, docs/DECISIONS.md, `docs/ADVISOR-HOW-TO.md`; final summary + security self-check.

## Known limits (honest)
- NSE/BSE sites blocked non-browser clients in the news-sync probe. If the archive probes also fail, FII/DII, OI, deals and filings need **manual import** (about 2 minutes each evening) or a paid vendor.
- yfinance is unofficial and delayed. It is fine for global cues, but not enough for intraday.
- There are no Indian backtest results yet (GAP-ANALYSIS F). Early confidence will be low, and many days may give "no recommendation".
- Paper fills are an approximation. Live slippage will be worse.
- SEBI RA/IA rules apply only if this is ever shown to others (personal use for now).

**Approved 2026-12-05 (all defaults).** Not yet built from this list: watcher service (task 11), SubagentStop hook (task 4), intraday I1–I5 scanner, NSE/BSE archive probes (task 6: replaced by manual import, NSE ToU).
