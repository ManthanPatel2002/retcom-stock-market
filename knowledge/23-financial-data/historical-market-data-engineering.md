---
id: market.financial-data.historical-market-data-engineering
title: Historical Market-Data Engineering — Immutable Snapshots, Revisions, Refetch Windows, Derived Datasets
domain: market-data
subdomain: financial-data
topics: [dataset-versioning, snapshots, content-hashing, revisions, data-quality, reproducibility]
markets: [india, global]
asset_classes: [equity, derivatives]
tech_stack: [python, polars, parquet]
doc_type: how-to
sources: []
created: 2026-12-12
last_verified: 2026-12-12
review_by: 2027-12-12
version: 1.0.0
license: internal
reliability: high
status: draft
agents: [coding-agents]
related: [data-engineering.md, point-in-time-data.md, data-freshness-methodology.md, ../19-events/adjustment-status-verification.md]
tags: [immutable, sha256, manifest, preserve-before-overwrite, unfinished-bar, validated-derivative]
---
# Historical Market-Data Engineering — Immutable Snapshots, Revisions, Refetch Windows, Derived Datasets

## Summary
A backtest is reproducible only if the exact bars it read can be read again. File hashes
*detect* a change; only a preserved copy can *undo* it. So: snapshot the store (manifest of
per-file and per-row hashes), keep every replaced file before it is overwritten, never store a
bar that is still forming, re-fetch a short window to pick up late vendor corrections, and put
cleaned data in a separate derived dataset that names its parent. **[Strategy]** (engineering
practice; aligns with [data engineering](data-engineering.md) §5 **[Fact]**: corrections append a
vintage).

## Detailed explanation
1. **Snapshot = manifest.** For each file: path, byte sha256, row count, first/last timestamp
   and a *row* digest (independent of Parquet encoding). The snapshot id is the hash of the
   manifest body, so the same data always gives the same id.
2. **Preserve before overwrite.** When a writer replaces a file whose existing rows changed
   or disappeared, it first copies the old file to a content-addressed store and logs the
   change (append vs revision, rows added/changed/removed). Pure appends need no copy: the old
   rows are a prefix of the new file.
3. **Unfinished bars.** A daily bar fetched during market hours is the session *so far*.
   Do not store it (platform rule: daily bars only after 16:00 IST; the minute bar still forming
   is dropped). Real incident: a 13:00 IST run stored part-day bars for 21 of 51 checked
   symbols on 2026-12-07 (close and volume differ from the final bar).
4. **Refetch window.** Resume a few days *before* the last stored bar (platform: 5 days for
   daily bars) so a late correction is caught; the registry preserves what it replaces.
5. **Derived datasets.** Validation (drop invalid OHLC, duplicates) writes a new dataset with a
   manifest naming the parent snapshot, the transform and its version, and what was dropped.
   The raw store is never repaired in place.
6. **Checkout.** Rebuild a snapshot into an empty folder: unchanged files are hard-linked,
   extended files are cut back to the snapshot's last bar, revised files come from the
   preserved copies; if a file was rewritten without preservation, say so (not recoverable).

## Formulas / examples
- `row_digest = sha256(csv(ts_epoch_us, open, high, low, close, volume) sorted by ts)`.
- Snapshot of the local store on 2026-12-12: 5,046 files, 65.8 million rows, 338 series,
  42 s to create, 5 s to verify.

## How to use it
- `python -m retcom_market.md dataset snapshot|verify|list|log|checkout|derive-validated`.
- Backtests: `strategies backtest --snapshot <id>`; the manifest records the snapshot id and is
  incomplete without one.

## Common mistakes
- Treating hashes as versioning (they tell you the data changed, not what it was).
- "Fixing" bad bars in the raw store.
- Resuming exactly at the last stored bar (a part-day or corrected bar is never re-fetched).

## Sources
- Internal: Milestone E `md/registry.py`, `md/bulk.py`; docs/DATA_VERSIONING.md.
