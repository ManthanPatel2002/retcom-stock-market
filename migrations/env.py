"""Alembic environment for the ``news`` and ``advisor`` schemas (separate from the backend's).

Version table stays in ``news.alembic_version`` (one chain: news, advisor, md, hist).
"""

from alembic import context
from sqlalchemy import create_engine, text

from retcom_market.advisor.db import SCHEMA as ADVISOR_SCHEMA
from retcom_market.advisor.db import metadata as advisor_metadata
from retcom_market.hist.db import SCHEMA as HIST_SCHEMA
from retcom_market.hist.db import metadata as hist_metadata
from retcom_market.md.db import SCHEMA as MD_SCHEMA
from retcom_market.md.db import metadata as md_metadata
from retcom_market.news.db import SCHEMA, metadata
from retcom_market.news.settings import require_database_url

config = context.config
url = config.get_main_option("sqlalchemy.url") or require_database_url()


def _include_name(name: str | None, type_: str, parent_names: object) -> bool:
    if type_ == "schema":
        return name in (SCHEMA, ADVISOR_SCHEMA, MD_SCHEMA, HIST_SCHEMA)
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=url,
        target_metadata=[metadata, advisor_metadata, md_metadata, hist_metadata],
        version_table_schema=SCHEMA,
        include_schemas=True,
        include_name=_include_name,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(url)
    with engine.connect() as connection:
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        connection.commit()
        context.configure(
            connection=connection,
            target_metadata=[metadata, advisor_metadata, md_metadata, hist_metadata],
            version_table_schema=SCHEMA,
            include_schemas=True,
            include_name=_include_name,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
