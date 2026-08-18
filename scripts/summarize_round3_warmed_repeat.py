#!/usr/bin/env python3
"""Summarize Round-3 warmed-repeat reports without hiding run-to-run spread."""

from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUN_ROOT = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_round3/warmed-repeat"


def report_path(variant: str, repeat: str) -> Path:
    return RUN_ROOT / f"{variant}-{repeat}" / "kaggle_output_v1/round3_warmed_repeat_report.json"


def load(variant: str, repeat: str) -> dict | None:
    path = report_path(variant, repeat)
    if not path.exists():
        return None
    report = json.loads(path.read_text())
    report["local_path"] = str(path.relative_to(ROOT))
    return report


def main() -> None:
    variants = ("control", "a1", "a1-nogold")
    repeats = ("r1", "r2")
    reports = {
        variant: {repeat: load(variant, repeat) for repeat in repeats}
        for variant in variants
    }
    paired = []
    for repeat in repeats:
        control = reports["control"][repeat]
        a1 = reports["a1"][repeat]
        nogold = reports["a1-nogold"][repeat]
        row = {"repeat": repeat, "complete": all((control, a1, nogold))}
        if row["complete"]:
            m_control = float(control["m_seconds_per_well"])
            m_a1 = float(a1["m_seconds_per_well"])
            m_nogold = float(nogold["m_seconds_per_well"])
            row.update(
                m_control=m_control,
                m_a1=m_a1,
                m_a1_nogold=m_nogold,
                ratio_a1_over_control=m_a1 / m_control,
                ratio_a1_nogold_over_control=m_nogold / m_control,
                a1_nogold_pass=m_nogold / m_control <= 1.0,
            )
        else:
            row["missing"] = [
                variant for variant in variants if reports[variant][repeat] is None
            ]
        paired.append(row)

    summary = {
        "samples": {
            variant: {
                repeat: (
                    None
                    if report is None
                    else {
                        "m_seconds_per_well": report["m_seconds_per_well"],
                        "plateau_total_seconds_per_three_wells": report[
                            "plateau_total_seconds_per_three_wells"
                        ],
                        "loops": report["loops"],
                        "local_path": report["local_path"],
                    }
                )
                for repeat, report in by_repeat.items()
            }
            for variant, by_repeat in reports.items()
        },
        "paired_ratios": paired,
        "acceptance_complete": all(row["complete"] for row in paired),
        "acceptance_pass": all(
            row.get("a1_nogold_pass", False) for row in paired
        ),
        "rule": "both independent paired repeats require m_a1_nogold/m_control <= 1.0",
    }
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
