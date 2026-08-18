"""Unit tests for the fail-closed Track-B deployment-weight boundary."""

from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from src.control_track_b_weight import resolve_track_b_weight


def _must_raise(metadata: object, expected_text: str) -> str:
    try:
        resolve_track_b_weight(metadata)
    except RuntimeError as error:
        message = str(error)
        if expected_text not in message:
            raise AssertionError(
                f"expected {expected_text!r} in {message!r}"
            ) from error
        return message
    raise AssertionError("expected fail-closed RuntimeError")


def main() -> None:
    missing = _must_raise(
        {"selection_status": "selected"},
        "TRACK_B_WEIGHT is missing",
    )
    pending = _must_raise(
        {"selection_status": "pending", "TRACK_B_WEIGHT": None},
        "deployment weight is pending",
    )
    over_cap = _must_raise(
        {"selection_status": "selected", "TRACK_B_WEIGHT": 0.2000000001},
        "exceeds safety cap",
    )
    legal = resolve_track_b_weight(
        {"selection_status": "selected", "TRACK_B_WEIGHT": 0.12}
    )
    if legal != 0.12:
        raise AssertionError("legal example did not round-trip")
    print(
        json.dumps(
            {
                "source_label": "[自测]",
                "status": "pass",
                "missing_weight_raises": missing,
                "pending_status_raises": pending,
                "weight_over_0_20_raises": over_cap,
                "legal_example_weight": legal,
                "sealed_lockbox_manifest_opened_or_parsed": False,
                "sealed_lockbox_wells_or_rows_loaded_scored": 0,
                "full_control_notebook_executed": False,
                "third_party_pickle_loaded": False,
            },
            indent=2,
            sort_keys=True,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
