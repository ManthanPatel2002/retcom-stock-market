#!/usr/bin/env bash
# Scheduled Financial Advisor run (called by systemd timers; safe to run by hand).
# Usage: deploy/advisor-run.sh premarket|intraday|eod|expiry|weekly|review [--event <news_id>]
# Paper trading only: the agents can run only the advisor/news CLIs (allowlist + guard hook).
set -euo pipefail
TYPE="${1:?run type}"; shift || true
ARGS="$*"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"          # Retcom workspace
SM="$ROOT/stock-market"
LOGDIR="$SM/reports/logs"; mkdir -p "$LOGDIR"
STAMP="$(TZ=Asia/Kolkata date +%Y%m%d-%H%M)"
LOG="$LOGDIR/$STAMP-$TYPE.log"
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/retcom-advisor.lock"
if ! flock -w 600 9; then echo "another advisor run is still active; skipping" >>"$LOG"; exit 0; fi

cd "$SM"
# Manual mode (default): full research starts only from Start Researching in the app.
if [[ "$("$SM/.venv/bin/python" -m retcom_market.research mode)" != scheduled ]]; then
  echo "skip: RESEARCH_TRIGGER_MODE is manual" >>"$LOG"; exit 0
fi
# Trading-day gate (weekly/review run on Saturdays). Expiry runs only the evening before weekly expiry.
GATE="$("$SM/.venv/bin/python" - "$TYPE" <<'PY'
import sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from retcom_market.advisor.rules import default_rules
t, r = sys.argv[1], default_rules()
today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
if t in ("weekly", "review"):
    print("run")
elif t == "expiry":
    nxt = r.weekly_expiry("NIFTY", today + timedelta(days=1))
    print("run" if r.previous_trading_day(nxt) == today else "skip:not_eve_of_expiry")
else:
    print("run" if r.is_trading_day(today) else "skip:not_trading_day")
PY
)"
if [[ "$GATE" != run ]]; then echo "$GATE" >>"$LOG"; exit 0; fi

# Deterministic steps first (cheap): paper positions from real prices.
"$SM/bin/advisor" paper update >>"$LOG" 2>&1 || echo "paper update failed (continuing)" >>"$LOG"

if [[ "$TYPE" == intraday && -z "$ARGS" ]]; then
  if ! "$SM/bin/advisor" status | grep -q '"broker_token": true'; then
    echo "skip: no Angel One keys -> intraday scans disabled; not spending on an empty LLM run" >>"$LOG"; exit 0
  fi
  if "$SM/bin/advisor" scan --style intraday | grep -q '"disabled"'; then
    echo "skip: intraday scanner not built yet -> not spending on an empty LLM run" >>"$LOG"; exit 0
  fi
fi

case "$TYPE" in
  premarket) BUDGET=3 ;; intraday) BUDGET=1 ;; eod) BUDGET=4 ;; *) BUDGET=5 ;;
esac
cd "$ROOT"
timeout 25m claude -p "/advisor-$TYPE $ARGS" \
  --agent financial-advisor \
  --permission-mode dontAsk --permission-prompts none \
  --allowedTools "Bash(stock-market/bin/advisor *)" "Bash(stock-market/bin/news *)" Read Grep Glob Agent \
  --max-budget-usd "$BUDGET" --output-format json >>"$LOG" 2>&1 || echo "claude run exited non-zero: $?" >>"$LOG"

LATEST="$(ls -t "$SM"/reports/*/*.md 2>/dev/null | head -1 || true)"
if command -v notify-send >/dev/null && [[ -n "$LATEST" ]]; then
  notify-send "Retcom advisor: $TYPE done" "Report: $LATEST (paper trading only)" || true
fi
