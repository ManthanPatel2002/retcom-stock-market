"""Job tests get their own throwaway database with the advisor tables (dropped afterwards)."""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, make_url, text

from retcom_market.advisor import db as adb


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    base = os.environ.get("TEST_DATABASE_URL")
    if not base:
        pytest.skip("TEST_DATABASE_URL not set")
    name = f"retcom_jobs_{secrets.token_hex(5)}"  # generated hex: safe to quote into DDL
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    eng = create_engine(make_url(base).set(database=name))
    with eng.begin() as c:
        c.execute(text("CREATE SCHEMA advisor"))
    adb.metadata.create_all(eng)
    yield eng
    eng.dispose()
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture
def clean(engine: Engine) -> Engine:
    with engine.begin() as c:
        c.execute(text("TRUNCATE advisor.jobs, advisor.job_workers RESTART IDENTITY"))
    return engine
