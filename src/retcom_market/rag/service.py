"""One entry point for callers (backend tools, CLI): search and status of the knowledge index.

Connections and models are created lazily and reused. Every failure is reported as data (``ok:
false`` and a code), so a caller can degrade gracefully instead of crashing."""

from __future__ import annotations

import logging
import threading
from datetime import UTC, date, datetime
from typing import Any

from qdrant_client import QdrantClient
from sqlalchemy.exc import SQLAlchemyError

from retcom_market.rag.config import RagConfig, get_config, get_env
from retcom_market.rag.embed import Embedder, FastEmbedder
from retcom_market.rag.index import collection_name, connect
from retcom_market.rag.manifest import Manifest
from retcom_market.rag.models import SOURCE_KINDS, SearchQuery, SearchResult
from retcom_market.rag.search import search

log = logging.getLogger(__name__)


class KnowledgeSearch:
    def __init__(
        self,
        cfg: RagConfig | None = None,
        client: QdrantClient | None = None,
        embedder: Embedder | None = None,
    ) -> None:
        self.cfg = cfg or get_config()
        self._client = client
        self._embedder = embedder
        self._lock = threading.Lock()

    @property
    def client(self) -> QdrantClient:
        with self._lock:
            if self._client is None:
                self._client = connect(get_env(), self.cfg.search.timeout_s)
            return self._client

    @property
    def embedder(self) -> Embedder:
        with self._lock:
            if self._embedder is None:
                self._embedder = FastEmbedder(self.cfg.index)
            return self._embedder

    def search(self, q: SearchQuery, now: datetime | None = None) -> SearchResult:
        return search(q, client=self.client, embedder=self.embedder, cfg=self.cfg, now=now)

    def status(
        self, manifest: Manifest | None = None, now: datetime | None = None
    ) -> dict[str, Any]:
        """Collections, point counts, stale knowledge docs and the last runs. Never raises."""
        now = now or datetime.now(UTC)
        out: dict[str, Any] = {"ok": True, "mode": self.cfg.search.mode, "kinds": {}}
        try:
            for kind in SOURCE_KINDS:
                name = collection_name(self.cfg.index, kind)
                if self.client.collection_exists(name):
                    out["kinds"][kind] = {
                        "collection": name,
                        "points": self.client.count(name).count,
                    }
                else:
                    out["kinds"][kind] = {"collection": name, "points": 0, "missing": True}
        except Exception as e:  # reported, not raised: status is for monitoring
            log.warning("kb status: qdrant unreachable: %s", type(e).__name__)
            return {"ok": False, "error": "qdrant_unreachable"}
        if manifest is not None:
            try:
                out.update(self._manifest_status(manifest, now))
            except SQLAlchemyError as e:  # tables not migrated yet, or DB down
                log.warning("kb status: manifest unavailable: %s", type(e).__name__)
                out["manifest"] = "unavailable"
        return out

    @staticmethod
    def _manifest_status(manifest: Manifest, now: datetime) -> dict[str, Any]:
        out: dict[str, Any] = {}
        today: date = now.date()
        docs = manifest.docs_of_kind("knowledge")
        out["stale_knowledge_docs"] = sorted(
            d.source for d in docs.values() if d.review_by and d.review_by < today
        )[:50]
        out["docs_with_issues"] = sorted(
            f"{d.source}: {'; '.join(d.issues)}"
            for kind in SOURCE_KINDS
            for d in manifest.docs_of_kind(kind).values()
            if d.issues
        )[:50]
        out["last_runs"] = [
            {
                "id": r.id,
                "started_at": r.started_at.isoformat(),
                "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                "status": r.status,
                "kinds": r.kinds,
                "full": r.full,
            }
            for r in manifest.last_runs(5)
        ]
        return out
