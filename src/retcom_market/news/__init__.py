"""Near-real-time market news sync: connectors, tagging, storage, queries.

Public query API for other code (backend, future advisor agent): see ``retcom_market.news.query``.
"""

from retcom_market.news.models import Impact, Region

__all__ = ["Impact", "Region"]
