"""Manual research sessions: one "Start Researching" press = one persistent session whose steps
run on the existing job queue (workspace docs/implementation/manual-research-architecture.md).

- ``config``: limits and the trigger mode. ``phase``: which market phase it is now.
- ``session``: create, advance, cancel and retry a session. ``stages``: what each step does.
- ``evidence``: the data an agent sees. ``agents``: prompts, strict outputs, their checks.
- ``view``: the JSON the API returns.

Paper only: a session can propose, test and file paper recommendations through the existing risk
engine. It never touches open positions, approvals or a broker.
"""
