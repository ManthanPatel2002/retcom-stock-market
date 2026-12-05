"""Source connectors. Every connector turns fetched bytes into validated ``RawEntry`` objects."""

from retcom_market.news.connectors.base import Connector, ParseResult, RawEntry
from retcom_market.news.connectors.rss import RssConnector

__all__ = ["Connector", "ParseResult", "RawEntry", "RssConnector", "connector_for"]


def connector_for(kind: str) -> Connector:
    if kind == "rss":
        return RssConnector()
    raise ValueError(f"unknown connector kind: {kind}")
