"""Simulation core shared by the backtester, the replay runner and the live paper engine.

Pure and deterministic: no I/O, no wall clock. Callers pass quotes and times in. Money is
``Decimal`` (INR); times are timezone-aware UTC.
Design: backend/docs/paper-trading/ARCHITECTURE.md §5.

Paper only: nothing in this package can reach a broker.
"""
