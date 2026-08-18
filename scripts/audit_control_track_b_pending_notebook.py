"""Static and fail-closed audit of the pending-weight Track-B notebook."""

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
    / "control_a_v2_plus_track_b_local_review_pending_weight_v3.ipynb"
)
MANIFEST = (
    ROOT
    / "notebooks"
    / "control_a_v2_plus_track_b_local_review_pending_weight_v3.manifest.json"
)
DERIVATION = (
    ROOT
    / "data"
    / "processed"
    / "control_track_b_lb_weight_pending_v3.json"
)
VALIDATOR = ROOT / "src" / "control_track_b_weight.py"
RETIRED_WEIGHT_LITERAL = "0.4404573672039607"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    derived_text = DERIVED.read_text(encoding="utf-8")
    derived = json.loads(derived_text)
    manifest_text = MANIFEST.read_text(encoding="utf-8")
    manifest = json.loads(manifest_text)
    derivation = json.loads(DERIVATION.read_text(encoding="utf-8"))
    original_count = len(source["cells"])
    appended_cell = derived["cells"][-1]
    appended = appended_cell["source"]
    compile(appended, str(DERIVED), "exec")

    pending_message = None
    namespace = {"__name__": "__main__"}
    try:
        exec(compile(appended, str(DERIVED), "exec"), namespace)
    except RuntimeError as error:
        pending_message = str(error)
    else:
        raise AssertionError("pending notebook did not fail closed")

    notebook_metadata = derived["metadata"]["track_b_local_review"][
        "deployment_metadata"
    ]
    cell_metadata = appended_cell["metadata"]["track_b_deployment"]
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
        "manifest_derivation_sha_matches": (
            manifest["weight_derivation_report_sha256"]
            == _sha256(DERIVATION)
        ),
        "manifest_validator_sha_matches": (
            manifest["weight_validator_source_sha256"]
            == _sha256(VALIDATOR)
        ),
        "metadata_sources_equal": notebook_metadata == cell_metadata,
        "notebook_metadata_track_b_weight_is_null": (
            notebook_metadata["TRACK_B_WEIGHT"] is None
        ),
        "cell_metadata_track_b_weight_is_null": (
            cell_metadata["TRACK_B_WEIGHT"] is None
        ),
        "selection_status_pending": (
            notebook_metadata["selection_status"] == "pending"
        ),
        "safety_cap_0_20": notebook_metadata["max_track_b_weight"] == 0.20,
        "retired_weight_literal_absent_from_notebook": (
            RETIRED_WEIGHT_LITERAL not in derived_text
        ),
        "retired_weight_literal_absent_from_manifest": (
            RETIRED_WEIGHT_LITERAL not in manifest_text
        ),
        "pending_execution_raises": (
            pending_message is not None
            and "deployment weight is pending" in pending_message
        ),
        "global_u_not_executed_before_pending_raise": (
            "predict_well_global_u" not in namespace
        ),
        "weight_resolved_before_global_u_exec": (
            appended.index(
                "TRACK_B_WEIGHT = resolve_track_b_weight"
            )
            < appended.index("_TRACK_B_GLOBAL_U_SOURCE =")
        ),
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
        "hard_expected_rows_14151_retained": "!= 14151" in appended,
        "hard_exact_sample_id_order_retained": (
            "ID order differs from sample_submission" in appended
        ),
        "hard_nonfinite_track_b_retained": (
            "Track-B sample-aligned predictions contain non-finite rows"
            in appended
        ),
        "hard_track_b_coverage_retained": (
            "Track-B prediction coverage is incomplete" in appended
        ),
        "hard_failed_wells_zero_retained": (
            "Track-B failed-well count must be zero" in appended
        ),
        "derivation_final_weight_is_null": (
            derivation["selection"]["TRACK_B_WEIGHT"] is None
        ),
        "derivation_status_pending": (
            derivation["selection"]["status"]
            == "undecided_pending_user_review"
        ),
        "sigma2_preferred_variant_is_population_scaled": (
            derivation["sigma2_transfer_choice"]["preferred_variant"]
            == "track_b_dev_rmse_scaled_by_population_factor"
        ),
        "three_sigma2_variants": len(derivation["variants"]) == 3,
        "neighbor_density_interpretation_only": (
            derivation["inputs"][
                "neighbor_library_density_decomposition"
            ]["role"]
            == "interpretation only; not transferred to Track B"
        ),
        "population_scale_user_fixed_0_8064": (
            derivation["inputs"]["track_b_population_scale"] == 0.8064
        ),
        "minimax_demo_selects_0_12": (
            derivation["minimax_demo"]["selected_demo_candidate"][
                "track_b_weight"
            ]
            == 0.12
        ),
        "minimax_demo_not_deployment_selection": (
            derivation["minimax_demo"]["status"]
            == "historical_sigma1_demo_not_deployment_selection"
        ),
        "user_worst_case_rows_all_match_within_0_001": all(
            row["matches_same_formula_within_0_001"]
            for row in derivation["minimax_demo"][
                "user_worst_case_comparison"
            ]["rows"]
        ),
        "current_a_v2_lb_is_not_claimed": (
            derivation["inputs"]["is_current_a_v2_lb_result"] is False
        ),
        "sealed_lockbox_manifest_opened_or_parsed": False,
        "sealed_lockbox_wells_or_rows_loaded_scored": 0,
        "authoritative_a_v2_output_rowwise_audit_complete": False,
    }
    required_true = (
        key
        for key in checks
        if key
        not in {
            "appended_pickle_or_joblib_reference",
            "appended_kaggle_push_or_submit_call",
            "sealed_lockbox_manifest_opened_or_parsed",
            "authoritative_a_v2_output_rowwise_audit_complete",
        }
        and not key.endswith("loaded_scored")
        and key not in {"original_cells", "derived_cells", "appended_cells"}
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
        "status": "pass_pending_current_a_v2_lb_and_user_review",
        "pending_fail_closed_message": pending_message,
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
