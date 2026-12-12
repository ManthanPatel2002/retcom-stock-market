"""Test-session setup shared by every test module.

PostgreSQL tests (news, md, hist, migrations) need a *disposable* database. When
TEST_DATABASE_URL is set, this creates a fresh throwaway database on the same server for the
whole session, points TEST_DATABASE_URL at it before any test module is imported, and drops it at
the end. Tests never depend on the state of an older shared test database (``retcom_test``).
"""

from __future__ import annotations

import os
import secrets

import pytest
from sqlalchemy import create_engine, make_url, text

_BASE = os.environ.get("TEST_DATABASE_URL")
_NAME = f"retcom_t_{secrets.token_hex(6)}"  # generated hex name: safe to quote into DDL


def pytest_configure(config: pytest.Config) -> None:
    if not _BASE:
        return
    admin = create_engine(_BASE, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{_NAME}"'))
    admin.dispose()
    url = make_url(_BASE).set(database=_NAME).render_as_string(hide_password=False)
    os.environ["TEST_DATABASE_URL"] = url


def pytest_unconfigure(config: pytest.Config) -> None:
    if not _BASE:
        return
    os.environ["TEST_DATABASE_URL"] = _BASE
    admin = create_engine(_BASE, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{_NAME}" WITH (FORCE)'))
    admin.dispose()
