"""The one fundamentals engine: metric definitions, versioned scoring profiles, red flags and
point-in-time selection (workspace docs/FUNDAMENTALS.md).

``factor_v1`` (0-100) is authoritative and point-in-time safe. ``scorecard_v1`` (0-25) is kept,
deprecated, for the ``advisor fundamentals`` CLI and the legacy long-term scan; it uses the
import row's own price and is never valid for historical simulation.
"""

from retcom_market.fundamentals.metrics import METRICS, Metric, Metrics, compute
from retcom_market.fundamentals.pit import as_of
from retcom_market.fundamentals.scoring import (
    FundamentalScore,
    FundamentalsError,
    Profile,
    input_status,
    profile,
    profiles,
    red_flags,
    score,
    total,
    usable,
)

__all__ = [
    "METRICS",
    "FundamentalScore",
    "FundamentalsError",
    "Metric",
    "Metrics",
    "Profile",
    "as_of",
    "compute",
    "input_status",
    "profile",
    "profiles",
    "red_flags",
    "score",
    "total",
    "usable",
]
