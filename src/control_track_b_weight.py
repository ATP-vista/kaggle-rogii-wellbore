"""Fail-closed deployment-weight validation for the control/Track-B blend."""

from __future__ import annotations

import math
from typing import Any, Mapping


MAX_TRACK_B_WEIGHT = 0.20


def resolve_track_b_weight(metadata: Mapping[str, Any] | None) -> float:
    """Return a selected Track-B weight or raise before model inference."""
    if not isinstance(metadata, Mapping):
        raise RuntimeError("Track-B deployment metadata is missing")
    if metadata.get("selection_status") != "selected":
        raise RuntimeError(
            "Track-B deployment weight is pending; selection_status must be "
            "'selected'"
        )
    if metadata.get("TRACK_B_WEIGHT") is None:
        raise RuntimeError("TRACK_B_WEIGHT is missing from deployment metadata")
    try:
        weight = float(metadata["TRACK_B_WEIGHT"])
    except (TypeError, ValueError) as error:
        raise RuntimeError("TRACK_B_WEIGHT must be numeric") from error
    if not math.isfinite(weight):
        raise RuntimeError("TRACK_B_WEIGHT must be finite")
    if weight < 0.0:
        raise RuntimeError("TRACK_B_WEIGHT must be non-negative")
    if weight > MAX_TRACK_B_WEIGHT:
        raise RuntimeError(
            f"TRACK_B_WEIGHT={weight} exceeds safety cap "
            f"{MAX_TRACK_B_WEIGHT}"
        )
    return weight
