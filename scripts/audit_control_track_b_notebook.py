"""Static audit of the D-final A-v2 control plus fixed Track-B notebook."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "arnavsalkade__rogii-public-6-451-base"
    / "rogii-public-6-451-base.ipynb"
)
DERIVED = (
    ROOT
    / "notebooks"
    / "control_a_v2_plus_track_b_d_final_20260726.ipynb"
)
MANIFEST = (
    ROOT
    / "notebooks"
    / "control_a_v2_plus_track_b_d_final_20260726.manifest.json"
)
DERIVATION = (
    ROOT
    / "data"
    / "processed"
    / "control_track_b_lb_weight_observed_20260726.json"
)
VALIDATOR = ROOT / "src" / "control_track_b_weight.py"
RETIRED_WEIGHT_LITERAL = "0.4404573672039607"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    derived = json.loads(DERIVED.read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    derivation = json.loads(DERIVATION.read_text(encoding="utf-8"))
    original_count = len(source["cells"])
    appended_cell = derived["cells"][-1]
    appended = appended_cell["source"]
    compile(appended, str(DERIVED), "exec")
    notebook_metadata = derived["metadata"]["track_b_deployment"][
        "deployment_metadata"
    ]
    cell_metadata = appended_cell["metadata"]["track_b_deployment"]
    selected = derivation["minimax_demo"]["selected_demo_candidate"]

    checks = {
        "original_cells": original_count,
        "derived_cells": len(derived["cells"]),
        "appended_cells": len(derived["cells"]) - original_count,
        "original_cells_raw_json_equal": (
            source["cells"] == derived["cells"][:original_count]
        ),
        "manifest_notebook_sha_matches": (
            manifest["output_notebook_sha256"] == _sha256(DERIVED)
        ),
        "derivation_report_sha_matches": (
            manifest["weight_derivation_report_sha256"]
            == _sha256(DERIVATION)
        ),
        "validator_source_sha_matches": (
            manifest["weight_validator_source_sha256"]
            == _sha256(VALIDATOR)
        ),
        "metadata_sources_equal": notebook_metadata == cell_metadata,
        "selection_status_selected": (
            notebook_metadata["selection_status"] == "selected"
        ),
        "track_b_weight_fixed_0_12": (
            notebook_metadata["TRACK_B_WEIGHT"] == 0.12
            and manifest["TRACK_B_WEIGHT"] == 0.12
            and manifest["CONTROL_WEIGHT"] == 0.88
        ),
        "safety_cap_0_20": notebook_metadata["max_track_b_weight"] == 0.20,
        "current_control_source_exact": (
            notebook_metadata["control_lb_source"]
            == "[自测·本账号 LB 实测]"
            and derivation["source_labels"]["control_lb_rmse"]
            == "[自测·本账号 LB 实测]"
        ),
        "selection_authority_is_user_directive": (
            notebook_metadata["selection_authority"]
            == "user_directive_2026-07-26"
        ),
        "appended_code_compiles": True,
        "appended_pickle_or_joblib_reference": any(
            token in appended.lower() for token in ("pickle", "joblib")
        ),
        "appended_kaggle_push_or_submit_call": any(
            token in appended.lower()
            for token in (
                "kaggle kernels push",
                "kaggle competitions submit",
                "kernels.push",
                "competitions.submit",
            )
        ),
        "track_b_fail_closed": (
            "Track-B failed closed for well" in appended
            and "unchanged control" not in appended
        ),
        "hard_row_count_matches_sample": (
            "len(_ctb_control) != len(_ctb_sample)" in appended
            and "len(_ctb_final) != len(_ctb_sample)" in appended
            and "!= 14151" not in appended
        ),
        "hard_exact_sample_id_order": (
            'ID order differs from sample_submission' in appended
        ),
        "hard_nonfinite_track_b": (
            "Track-B sample-aligned predictions contain non-finite rows"
            in appended
        ),
        "hard_track_b_coverage": (
            "Track-B prediction coverage is incomplete" in appended
        ),
        "hard_failed_wells_zero": (
            "Track-B failed-well count must be zero" in appended
        ),
        "hard_written_output_checks": all(
            token in appended
            for token in (
                "written submission row count differs from sample",
                "written submission ID order differs from sample",
                "written submission has duplicate IDs",
                "written submission has NaN TVT",
            )
        ),
        "delta_summary_printed": (
            "CONTROL_TO_BLEND_DELTA_SUMMARY:" in appended
            and '"mean": _ctb_delta_mean' in appended
            and '"std": _ctb_delta_std' in appended
            and '"min": _ctb_delta_min' in appended
            and '"max": _ctb_delta_max' in appended
        ),
        "delta_std_fail_closed_at_2ft": (
            "_CTB_MAX_DELTA_STD_FT = 2.0" in appended
            and "_ctb_delta_std > _CTB_MAX_DELTA_STD_FT" in appended
        ),
        "fixed_global_u_params_present": all(
            token in appended
            for token in (
                '"half_span": 60.0',
                '"grid_res": 0.5',
                '"knot_spacing": 20.0',
                '"velocity_max": 0.12',
                '"velocity_step": 0.015',
                '"acceleration_sigma": 0.010',
                '"initial_velocity_sigma": 0.030',
                '"point_beta": 0.10',
                '"robust_clip": 5.0',
                '"posterior_temperature": 0.20',
            )
        ),
        "weight_resolved_before_global_u_exec": (
            appended.index("TRACK_B_WEIGHT = resolve_track_b_weight")
            < appended.index("_TRACK_B_GLOBAL_U_SOURCE =")
        ),
        "minimax_current_sigma1_6_566": (
            derivation["inputs"]["sigma1_control_lb_rmse"] == 6.566
            and derivation["inputs"]["is_current_a_v2_lb_result"] is True
        ),
        "minimax_choice_0_12": (
            selected["track_b_weight"] == 0.12
            and selected["worst_case_scenario"]
            == "track_b_dev_rmse_unscaled"
            and abs(
                selected["worst_case_expected_rmse"] - 6.4363765269645
            )
            < 1e-12
        ),
        "retired_weight_literal_absent": (
            RETIRED_WEIGHT_LITERAL not in DERIVED.read_text(encoding="utf-8")
            and RETIRED_WEIGHT_LITERAL
            not in MANIFEST.read_text(encoding="utf-8")
        ),
        "guarded_override_print_preserved": (
            "GUARDED override done" in json.dumps(source)
            and "GUARDED override done" in json.dumps(derived)
        ),
        "sealed_lockbox_manifest_opened_or_parsed": manifest[
            "c_lockbox_manifest_opened_or_parsed"
        ],
        "sealed_lockbox_wells_or_rows_loaded_scored": manifest[
            "c_lockbox_wells_or_rows_loaded_scored"
        ],
        "authoritative_a_v2_output_rowwise_audit_complete": False,
    }
    required_true = (
        "original_cells_raw_json_equal",
        "manifest_notebook_sha_matches",
        "derivation_report_sha_matches",
        "validator_source_sha_matches",
        "metadata_sources_equal",
        "selection_status_selected",
        "track_b_weight_fixed_0_12",
        "safety_cap_0_20",
        "current_control_source_exact",
        "selection_authority_is_user_directive",
        "appended_code_compiles",
        "track_b_fail_closed",
        "hard_row_count_matches_sample",
        "hard_exact_sample_id_order",
        "hard_nonfinite_track_b",
        "hard_track_b_coverage",
        "hard_failed_wells_zero",
        "hard_written_output_checks",
        "delta_summary_printed",
        "delta_std_fail_closed_at_2ft",
        "fixed_global_u_params_present",
        "weight_resolved_before_global_u_exec",
        "minimax_current_sigma1_6_566",
        "minimax_choice_0_12",
        "retired_weight_literal_absent",
        "guarded_override_print_preserved",
    )
    if (
        not all(checks[key] for key in required_true)
        or checks["original_cells"] != 58
        or checks["derived_cells"] != 60
        or checks["appended_cells"] != 2
        or checks["appended_pickle_or_joblib_reference"]
        or checks["appended_kaggle_push_or_submit_call"]
        or checks["sealed_lockbox_manifest_opened_or_parsed"]
        or checks["sealed_lockbox_wells_or_rows_loaded_scored"] != 0
    ):
        raise RuntimeError(json.dumps(checks, indent=2, sort_keys=True))

    report = {
        "source_label": "[自测][静态审计]",
        "status": "pass_d_final_static_ready_for_private_kernel",
        "source_notebook_sha256": _sha256(SOURCE),
        "derived_notebook_sha256": _sha256(DERIVED),
        "manifest_sha256": _sha256(MANIFEST),
        "derivation_report_sha256": _sha256(DERIVATION),
        "validator_source_sha256": _sha256(VALIDATOR),
        "checks": checks,
    }
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
