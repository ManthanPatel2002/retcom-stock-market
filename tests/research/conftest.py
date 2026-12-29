"""A research session needs the queue, so these tests run on a throwaway PostgreSQL database with
the advisor, md and news tables. Market data, models and backtests are fakes."""

from __future__ import annotations

import os
import secrets
from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, make_url, text

from retcom_market.advisor import db as adb
from retcom_market.md import db as mdb
from retcom_market.news import db as ndb


@pytest.fixture(scope="module")
def pg() -> Iterator[Engine]:
    base = os.environ.get("TEST_DATABASE_URL")
    if not base:
        pytest.skip("TEST_DATABASE_URL not set")
    name = f"retcom_rs_{secrets.token_hex(5)}"  # generated hex: safe to quote into DDL
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    eng = create_engine(make_url(base).set(database=name))
    with eng.begin() as c:
        for schema in ("advisor", "md", "news"):
            c.execute(text(f"CREATE SCHEMA {schema}"))
    for m in (adb.metadata, mdb.metadata, ndb.metadata):
        m.create_all(eng)
    yield eng
    eng.dispose()
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()


@pytest.fixture
def engine(pg: Engine) -> Engine:
    names = ", ".join(f"advisor.{t.name}" for t in adb.metadata.sorted_tables)
    with pg.begin() as c:
        c.execute(text(f"TRUNCATE {names}, news.sources, news.items RESTART IDENTITY CASCADE"))
    return pg
