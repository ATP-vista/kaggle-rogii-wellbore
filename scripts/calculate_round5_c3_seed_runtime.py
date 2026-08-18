#!/usr/bin/env python3
"""Calculate Round-5 C3 from the two existing N=6 paired runtime audits.

Increasing PF seed groups repeats the selector and learned-likPF work.  With
Gold disabled, a 2x/3x seed-group candidate therefore has 2x/3x the measured
A1-noGold marginal loop cost.  The denominator is the matched control repeat.

This is a component-linear paired estimate from already completed private
measurements, not a new direct 2x/3x cloud execution and not deployment
authorization.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = (
    ROOT
    / "docs/control_runs/2026-07-28/v41_runtime_cut_round3/warmed-repeat"
)
OUT = (
    ROOT
    / "docs/control_runs/2026-07-29/round5_best_of_n_dev593"
    / "C3_SEED_ENSEMBLE_RUNTIME.json"
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report_path(variant: str, repeat: str) -> Path:
    return (
        SOURCE_ROOT
        / f"{variant}-{repeat}"
        / "kaggle_output_v1/round3_warmed_repeat_report.json"
    )


def main() -> None:
    pairs = []
    for repeat in ("r1", "r2"):
        control_path = report_path("control", repeat)
        nogold_path = report_path("a1-nogold", repeat)
        control = json.loads(control_path.read_text(encoding="utf-8"))
        nogold = json.loads(nogold_path.read_text(encoding="utf-8"))
        m_control = float(control["m_seconds_per_well"])
        m_nogold = float(nogold["m_seconds_per_well"])
        pairs.append(
            {
                "repeat": repeat,
                "control_report": str(control_path.relative_to(ROOT)),
                "control_report_sha256": sha256(control_path),
                "nogold_report": str(nogold_path.relative_to(ROOT)),
                "nogold_report_sha256": sha256(nogold_path),
                "control_pass_samples": {
                    key: value["pass_seconds"]
                    for key, value in control["loops"].items()
                },
                "nogold_pass_samples": {
                    key: value["pass_seconds"]
                    for key, value in nogold["loops"].items()
                },
                "m_control_seconds_per_well": m_control,
                "m_nogold_1x_seconds_per_well": m_nogold,
                "m_seed_2x_nogold_seconds_per_well": 2.0 * m_nogold,
                "ratio_seed_2x_nogold_to_control": 2.0 * m_nogold / m_control,
                "m_seed_3x_nogold_seconds_per_well": 3.0 * m_nogold,
                "ratio_seed_3x_nogold_to_control": 3.0 * m_nogold / m_control,
            }
        )

    result = {
        "method": (
            "component-linear paired estimate: seed groups duplicate selector "
            "and learned-likPF; Gold is absent; numerator is 2x/3x the measured "
            "A1-noGold marginal loop platform"
        ),
        "direct_2x_3x_cloud_execution": False,
        "source_measurement": (
            "two independent private N=6 hidden-path warmed-repeat pairs; "
            "pass 2..6 median platforms"
        ),
        "acceptance_reference": "ratio <= 1.0",
        "pairs": pairs,
        "competition_submission": "none",
        "c_lockbox_access": "none",
        "decision": "numbers only; no deployment decision",
        "confidence_and_falsification": {
            "confidence": (
                "high that serial seed-group work is approximately linear; "
                "not a direct grouped execution"
            ),
            "falsified_by": (
                "two direct matched 2x/3x no-Gold warmed-repeat runs producing "
                "materially non-linear marginal costs"
            ),
        },
    }
    OUT.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    for pair in pairs:
        print(
            pair["repeat"],
            "m_control",
            f'{pair["m_control_seconds_per_well"]:.9f}',
            "m_2x_noGold",
            f'{pair["m_seed_2x_nogold_seconds_per_well"]:.9f}',
            "ratio_2x",
            f'{pair["ratio_seed_2x_nogold_to_control"]:.9f}',
            "m_3x_noGold",
            f'{pair["m_seed_3x_nogold_seconds_per_well"]:.9f}',
            "ratio_3x",
            f'{pair["ratio_seed_3x_nogold_to_control"]:.9f}',
        )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
