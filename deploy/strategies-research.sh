#!/usr/bin/env bash
# Weekly research for the 5-style library: a full backtest, then a walk-forward test (the
# self-improvement step: new params are adopted live only if out-of-sample results are positive
# on >= 30 trades). One strategy at a time to keep memory low. Research only; paper only.
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
# Manual mode (default): full research starts only from Start Researching in the app.
if [[ "$($PY -m retcom_market.research mode)" != scheduled ]]; then
  echo "skip: RESEARCH_TRIGGER_MODE is manual"; exit 0
fi
for id in options_weekly swing_ft longterm_ft options_intraday intraday_news; do
  timeout 3h nice -n 15 $PY -m retcom_market.strategies backtest --id "$id" || echo "backtest $id failed"
  timeout 6h nice -n 15 $PY -m retcom_market.strategies backtest --id "$id" --walk-forward || echo "walk-forward $id failed"
done
