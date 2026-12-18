"""Gateway DB tests get their own throwaway database (created next to the session test DB and
dropped afterwards), so the tables they build never meet the Alembic-managed schemas other test
modules expect."""

from __future__ import annotations

import os
import secrets
from collections.abc import Callable, Iterator

import pytest
from sqlalchemy import Engine, MetaData, create_engine, make_url, text


@pytest.fixture(scope="module")
def make_db() -> Iterator[Callable[..., Engine]]:
    base = os.environ.get("TEST_DATABASE_URL")
    if not base:
        pytest.skip("TEST_DATABASE_URL not set")
    made: list[tuple[str, Engine]] = []

    def make(*metas: MetaData) -> Engine:
        name = f"retcom_gw_{secrets.token_hex(5)}"  # generated hex: safe to quote into DDL
        admin = create_engine(base, isolation_level="AUTOCOMMIT")
        with admin.connect() as c:
            c.execute(text(f'CREATE DATABASE "{name}"'))
        admin.dispose()
        eng = create_engine(make_url(base).set(database=name))
        with eng.begin() as c:
            for m in metas:
                c.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{m.schema}"'))
        for m in metas:
            m.create_all(eng)
        made.append((name, eng))
        return eng

    yield make
    admin = create_engine(base, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        for name, eng in made:
            eng.dispose()
            c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
    admin.dispose()
