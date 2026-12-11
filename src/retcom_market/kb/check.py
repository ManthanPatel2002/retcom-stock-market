"""Validate ``knowledge/ai/``: front matter, source ids, related paths and relative links.

Used by ``stock-market/bin/kb check``. Errors make the check fail; warnings (e.g. a past
``review_by`` date) do not. Files outside ``knowledge/ai/`` are not validated here (they are
older files without front matter; see the catalog for how they are described).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from retcom_market.kb.frontmatter import FMValue, FrontMatterError, parse

REQUIRED_KEYS = (
    "id",
    "title",
    "domain",
    "subdomain",
    "topics",
    "markets",
    "asset_classes",
    "tech_stack",
    "doc_type",
    "sources",
    "created",
    "last_verified",
    "review_by",
    "version",
    "license",
    "reliability",
    "status",
    "agents",
    "related",
    "tags",
)
LIST_KEYS = frozenset(
    {"topics", "markets", "asset_classes", "tech_stack", "sources", "agents", "related", "tags"}
)
DOMAINS = frozenset(
    {
        "financial-markets",
        "artificial-intelligence",
        "quantitative-finance",
        "ai-engineering",
        "trading-systems",
        "architecture",
        "governance",
        "meta",
    }
)
MARKETS = frozenset({"IN", "US", "global", "n/a"})
ASSET_CLASSES = frozenset(
    {
        "equity",
        "index",
        "futures",
        "options",
        "commodity",
        "currency",
        "bond",
        "mutual-fund",
        "multi",
        "n/a",
    }
)
DOC_TYPES = frozenset(
    {
        "concept",
        "how-to",
        "reference",
        "comparison",
        "architecture",
        "policy",
        "index",
        "instructions",
    }
)
RELIABILITY = frozenset({"high", "medium", "low"})
STATUSES = frozenset({"draft", "reviewed"})
AGENTS = frozenset(
    {
        "all",
        "coding-agents",
        "financial-advisor",
        "news-trader",
        "fundamental-trader",
        "technical-trader",
        "fundtech-trader",
        "option-trader",
        "global-markets",
        "commodity-fx",
        "money-flows",
        "risk-manager",
        "performance-reviewer",
    }
)
REGISTRY_KEYS = (
    "id",
    "title",
    "authors",
    "publisher",
    "url",
    "source_type",
    "peer_review",
    "published",
    "version",
    "retrieved",
    "verification",
    "license",
    "reliability",
    "topics",
)

_ID = re.compile(r"^ai\.[a-z0-9-]+\.[a-z0-9-]+$")
_KEBAB = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_TECH = re.compile(r"^[a-z0-9][a-z0-9._/-]*$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_CODE_PATH = re.compile(r"`(\.\.?/[^`\s]+?\.(?:md|json))(?:#[^`]*)?`")
_CITATION = re.compile(
    r"`(arxiv-\d{4}\.\d{4,5}|(?:paper|book|lib|doc|blog|reg|ex|std|law)-[A-Za-z0-9._-]+)`"
)
_FENCE = re.compile(r"^\s*```")


@dataclass(frozen=True)
class Issue:
    file: str
    message: str


@dataclass
class Report:
    files_checked: int = 0
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_json(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "files_checked": self.files_checked,
            "errors": [{"file": i.file, "message": i.message} for i in self.errors],
            "warnings": [{"file": i.file, "message": i.message} for i in self.warnings],
        }


def registry_path(knowledge_root: Path) -> Path:
    return knowledge_root / "ai" / "sources" / "source-registry.json"


def load_registry(path: Path, report: Report) -> set[str]:
    """Return the set of source ids; record registry problems as errors."""
    name = path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        report.errors.append(Issue(name, f"cannot read registry: {exc}"))
        return set()
    sources = data.get("sources") if isinstance(data, dict) else None
    if not isinstance(sources, list):
        report.errors.append(Issue(name, "registry must be an object with a 'sources' list"))
        return set()
    ids: set[str] = set()
    for n, rec in enumerate(sources):
        if not isinstance(rec, dict):
            report.errors.append(Issue(name, f"record {n} is not an object"))
            continue
        missing = [k for k in REGISTRY_KEYS if k not in rec]
        extra = sorted(set(rec) - set(REGISTRY_KEYS))
        sid = rec.get("id")
        label = sid if isinstance(sid, str) and sid else f"record {n}"
        if missing:
            report.errors.append(Issue(name, f"{label}: missing keys {missing}"))
        if extra:
            report.errors.append(Issue(name, f"{label}: unknown keys {extra}"))
        if not isinstance(sid, str) or not sid:
            report.errors.append(Issue(name, f"record {n}: empty id"))
            continue
        if sid in ids:
            report.errors.append(Issue(name, f"duplicate source id {sid}"))
        ids.add(sid)
        if not rec.get("title"):
            report.errors.append(Issue(name, f"{sid}: empty title"))
        if not _is_date(rec.get("retrieved")):
            report.errors.append(Issue(name, f"{sid}: 'retrieved' must be YYYY-MM-DD"))
    return ids


def check_tree(knowledge_root: Path, today: date) -> Report:
    report = Report()
    ai_root = knowledge_root / "ai"
    if not ai_root.is_dir():
        report.errors.append(Issue("ai", "knowledge/ai directory not found"))
        return report
    source_ids = load_registry(registry_path(knowledge_root), report)
    seen_ids: dict[str, str] = {}
    for path in sorted(ai_root.rglob("*.md")):
        rel = path.relative_to(knowledge_root).as_posix()
        report.files_checked += 1
        doc_id = check_doc(path, rel, ai_root, source_ids, today, report)
        if doc_id is None:
            continue
        if doc_id in seen_ids:
            report.errors.append(Issue(rel, f"duplicate id {doc_id} (also in {seen_ids[doc_id]})"))
        else:
            seen_ids[doc_id] = rel
    return report


def check_doc(
    path: Path, rel: str, ai_root: Path, source_ids: set[str], today: date, report: Report
) -> str | None:
    """Validate one document; return its id when the front matter parsed."""
    text = path.read_text(encoding="utf-8")
    try:
        parsed = parse(text)
    except FrontMatterError as exc:
        report.errors.append(Issue(rel, f"front matter: {exc}"))
        return None
    errors: list[str] = []
    warnings: list[str] = []
    meta = parsed.meta
    _check_keys(meta, errors)
    _check_values(meta, path, ai_root, source_ids, today, errors, warnings)
    _check_body(parsed.body, path, source_ids, errors)
    report.errors.extend(Issue(rel, m) for m in errors)
    report.warnings.extend(Issue(rel, m) for m in warnings)
    doc_id = meta.get("id")
    return doc_id if isinstance(doc_id, str) else None


def _check_keys(meta: dict[str, FMValue], errors: list[str]) -> None:
    missing = [k for k in REQUIRED_KEYS if k not in meta]
    unknown = sorted(set(meta) - set(REQUIRED_KEYS))
    if missing:
        errors.append(f"missing keys {missing}")
    if unknown:
        errors.append(f"unknown keys {unknown}")
    for key, value in meta.items():
        if key in LIST_KEYS and not isinstance(value, list):
            errors.append(f"{key} must be a list [a, b]")
        elif key in REQUIRED_KEYS and key not in LIST_KEYS and not isinstance(value, str):
            errors.append(f"{key} must be a single value, not a list")


def _check_values(
    meta: dict[str, FMValue],
    path: Path,
    ai_root: Path,
    source_ids: set[str],
    today: date,
    errors: list[str],
    warnings: list[str],
) -> None:
    def text(key: str) -> str | None:
        value = meta.get(key)
        return value if isinstance(value, str) else None

    def items(key: str) -> list[str]:
        value = meta.get(key)
        return value if isinstance(value, list) else []

    doc_id = text("id")
    if doc_id is not None and not _ID.match(doc_id):
        errors.append(f"id {doc_id!r} must look like ai.<subdomain>.<slug>")
    _enum(text("domain"), DOMAINS, "domain", errors)
    _enum(text("doc_type"), DOC_TYPES, "doc_type", errors)
    _enum(text("reliability"), RELIABILITY, "reliability", errors)
    _enum(text("status"), STATUSES, "status", errors)
    if text("license") not in (None, "internal"):
        errors.append("license must be 'internal' for our own text")
    version = text("version")
    if version is not None and not _SEMVER.match(version):
        errors.append(f"version {version!r} must be MAJOR.MINOR.PATCH")

    subdomain = text("subdomain")
    if subdomain is not None:
        if not _KEBAB.match(subdomain):
            errors.append(f"subdomain {subdomain!r} must be kebab-case")
        folder = path.parent.relative_to(ai_root).parts
        if folder and folder[0] != subdomain:
            errors.append(f"subdomain {subdomain!r} must equal its folder {folder[0]!r}")

    for key in ("topics",):
        if not items(key):
            errors.append(f"{key} must not be empty")
        errors.extend(f"{key}: {t!r} is not kebab-case" for t in items(key) if not _KEBAB.match(t))
    for key, allowed in (
        ("markets", MARKETS),
        ("asset_classes", ASSET_CLASSES),
        ("agents", AGENTS),
    ):
        if not items(key):
            errors.append(f"{key} must not be empty")
        errors.extend(f"{key}: unknown value {v!r}" for v in items(key) if v not in allowed)
    errors.extend(
        f"tech_stack: {t!r} must be lower case" for t in items("tech_stack") if not _TECH.match(t)
    )
    errors.extend(
        f"sources: unknown source id {s!r}" for s in items("sources") if s not in source_ids
    )
    for rel_path in items("related"):
        if not (path.parent / rel_path).is_file():
            errors.append(f"related: {rel_path!r} does not exist")

    dates: dict[str, date] = {}
    for key in ("created", "last_verified", "review_by"):
        raw = text(key)
        if raw is None:
            continue
        if not _is_date(raw):
            errors.append(f"{key} {raw!r} must be YYYY-MM-DD")
            continue
        dates[key] = date.fromisoformat(raw)
    for key in ("created", "last_verified"):
        if key in dates and dates[key] > today:
            errors.append(f"{key} is in the future")
    if (
        "created" in dates
        and "last_verified" in dates
        and dates["last_verified"] < dates["created"]
    ):
        errors.append("last_verified is before created")
    if "review_by" in dates:
        if "last_verified" in dates and dates["review_by"] <= dates["last_verified"]:
            errors.append("review_by must be after last_verified")
        if dates["review_by"] < today:
            warnings.append(f"review_by {dates['review_by'].isoformat()} has passed: re-verify")


def _check_body(body: str, path: Path, source_ids: set[str], errors: list[str]) -> None:
    in_code = False
    for line in body.split("\n"):
        if _FENCE.match(line):
            in_code = not in_code
            continue
        if in_code:
            continue
        for target in _LINK.findall(line):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            local = target.split("#", 1)[0]
            if local and not (path.parent / local).exists():
                errors.append(f"broken link {target!r}")
        for target in _CODE_PATH.findall(line):
            if not (path.parent / target).exists():
                errors.append(f"broken path reference `{target}`")
        for sid in _CITATION.findall(line):
            if sid not in source_ids:
                errors.append(f"cited source id `{sid}` is not in the registry")


def _enum(value: str | None, allowed: frozenset[str], key: str, errors: list[str]) -> None:
    if value is not None and value not in allowed:
        errors.append(f"{key}: {value!r} is not one of {sorted(allowed)}")


def _is_date(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return len(value) == 10
