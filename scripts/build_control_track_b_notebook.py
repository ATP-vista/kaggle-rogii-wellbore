"""Append the selected Track-B layer to the untouched A-v2 notebook."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTROL_NOTEBOOK = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "arnavsalkade__rogii-public-6-451-base"
    / "rogii-public-6-451-base.ipynb"
)
GLOBAL_U_SOURCE = ROOT / "src" / "global_u_align.py"
WEIGHT_VALIDATOR_SOURCE = ROOT / "src" / "control_track_b_weight.py"
WEIGHT_DERIVATION_REPORT = (
    ROOT
    / "data"
    / "processed"
    / "control_track_b_lb_weight_observed_20260726.json"
)
DEFAULT_OUTPUT = (
    ROOT
    / "notebooks"
    / "control_a_v2_plus_track_b_d_final_20260726.ipynb"
)
DEFAULT_MANIFEST = (
    ROOT
    / "notebooks"
    / "control_a_v2_plus_track_b_d_final_20260726.manifest.json"
)
EXPECTED_CONTROL_SHA = (
    "d3f8258e24effe67d29c5ea79b97ef6a981fda04c2e67cd33fd711d06688cb90"
)
EXPECTED_GLOBAL_U_SHA = (
    "ade9624539535efbb5328c68fd447a2c6a45572e84d40d5d581f0a8a71ac8960"
)
EXPECTED_DEV_SHA = (
    "e7c6ed048b7f9e14f854c01bf978b8e7aee2bbc0673fbad448ac5e5d7d6463d0"
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cell_sha(cell: dict[str, object]) -> str:
    payload = json.dumps(cell, sort_keys=True, ensure_ascii=False).encode()
    return hashlib.sha256(payload).hexdigest()


def _appended_code(
    global_u_source: str,
    weight_validator_source: str,
    deployment_metadata: dict[str, object],
    derivation_report_sha256: str,
) -> str:
    return f'''# Selected Track-B augmentation. All A-v2 control cells above are untouched.
import hashlib as _ctb_hashlib
import json as _ctb_json
import shutil as _ctb_shutil
from pathlib import Path as _CTBPath

_TRACK_B_DEPLOYMENT_METADATA = {deployment_metadata!r}
TRACK_B_WEIGHT_DERIVATION_REPORT_SHA256 = {derivation_report_sha256!r}
TRACK_B_WEIGHT_VALIDATOR_SOURCE_SHA256 = {_sha256(WEIGHT_VALIDATOR_SOURCE)!r}
_TRACK_B_WEIGHT_VALIDATOR_SOURCE = {weight_validator_source!r}
if _ctb_hashlib.sha256(_TRACK_B_WEIGHT_VALIDATOR_SOURCE.encode()).hexdigest() != TRACK_B_WEIGHT_VALIDATOR_SOURCE_SHA256:
    raise RuntimeError("embedded Track-B weight validator SHA-256 mismatch")
exec(
    compile(
        _TRACK_B_WEIGHT_VALIDATOR_SOURCE,
        "<embedded control_track_b_weight.py>",
        "exec",
    ),
    globals(),
)
# Fail closed before Track-B source is executed or any test-well data is read.
TRACK_B_WEIGHT = resolve_track_b_weight(_TRACK_B_DEPLOYMENT_METADATA)
CONTROL_WEIGHT = 1.0 - TRACK_B_WEIGHT
TRACK_B_GLOBAL_U_SOURCE_SHA256 = {EXPECTED_GLOBAL_U_SHA!r}
TRACK_B_DEVELOPMENT_WELL_IDS_SHA256 = {EXPECTED_DEV_SHA!r}
TRACK_B_WEIGHT_DERIVATION = (
    "[自测·本账号 LB 实测] sigma1=6.566; closed-form unscaled "
    "sigma2=11.503475941844014 gives w*=0.11984588478935536; "
    "user-directed deployment rounding fixes TRACK_B_WEIGHT=0.12."
)
TRACK_B_FIXED_PARAMS = {{
    "half_span": 60.0,
    "grid_res": 0.5,
    "knot_spacing": 20.0,
    "velocity_max": 0.12,
    "velocity_step": 0.015,
    "acceleration_sigma": 0.010,
    "initial_velocity_sigma": 0.030,
    "point_beta": 0.10,
    "robust_clip": 5.0,
    "posterior_temperature": 0.20,
}}
if abs(TRACK_B_WEIGHT + CONTROL_WEIGHT - 1.0) > 1e-15:
    raise RuntimeError("deployment weights must sum to one")

_TRACK_B_GLOBAL_U_SOURCE = {global_u_source!r}
if _ctb_hashlib.sha256(_TRACK_B_GLOBAL_U_SOURCE.encode()).hexdigest() != TRACK_B_GLOBAL_U_SOURCE_SHA256:
    raise RuntimeError("embedded global_u_align.py SHA-256 mismatch")
exec(compile(_TRACK_B_GLOBAL_U_SOURCE, "<embedded global_u_align.py>", "exec"), globals())

_CTB_WORK = _CTBPath("/kaggle/working") if _CTBPath("/kaggle/working").exists() else _CTBPath(".")
_ctb_cfg = globals().get("CFG", None)
_CTB_DATA = _CTBPath(
    getattr(
        _ctb_cfg,
        "DATA",
        getattr(
            _ctb_cfg,
            "dataset_path",
            globals().get(
                "COMPETITION_DATA_ROOT",
                "/kaggle/input/competitions/rogii-wellbore-geology-prediction",
            ),
        ),
    )
)
_CTB_SUBMISSION_PATH = _CTB_WORK / "submission.csv"
_CTB_CONTROL_COPY_PATH = _CTB_WORK / "submission_control_a_v2_unchanged.csv"
_CTB_SAMPLE_PATH = _CTB_DATA / "sample_submission.csv"
if not _CTB_SUBMISSION_PATH.exists():
    raise FileNotFoundError(f"A-v2 control output is missing: {{_CTB_SUBMISSION_PATH}}")

def _ctb_file_sha256(path):
    _h = _ctb_hashlib.sha256()
    with open(path, "rb") as _handle:
        for _chunk in iter(lambda: _handle.read(1 << 20), b""):
            _h.update(_chunk)
    return _h.hexdigest()

_ctb_control_file_sha_before = _ctb_file_sha256(_CTB_SUBMISSION_PATH)
_ctb_shutil.copyfile(_CTB_SUBMISSION_PATH, _CTB_CONTROL_COPY_PATH)
if _ctb_file_sha256(_CTB_CONTROL_COPY_PATH) != _ctb_control_file_sha_before:
    raise RuntimeError("byte-exact A-v2 control copy mismatch")

_ctb_control = pd.read_csv(_CTB_SUBMISSION_PATH)
_ctb_control_unchanged = _ctb_control.copy(deep=True)
_ctb_sample = pd.read_csv(_CTB_SAMPLE_PATH)
if list(_ctb_control.columns) != ["id", "tvt"]:
    raise RuntimeError(f"unexpected A-v2 control columns: {{list(_ctb_control.columns)}}")
if list(_ctb_sample.columns) != ["id", "tvt"]:
    raise RuntimeError(f"unexpected sample columns: {{list(_ctb_sample.columns)}}")
if len(_ctb_control) == 0 or len(_ctb_control) != len(_ctb_sample):
    raise RuntimeError(
        f"hard row-count check failed: control={{len(_ctb_control)}} "
        f"sample={{len(_ctb_sample)}}"
    )
if not _ctb_control["id"].astype(str).equals(_ctb_sample["id"].astype(str)):
    raise RuntimeError("A-v2 control ID order differs from sample_submission")
if _ctb_control["id"].duplicated().any():
    raise RuntimeError("A-v2 control contains duplicate IDs")
if not np.isfinite(_ctb_control["tvt"].to_numpy(dtype=float)).all():
    raise RuntimeError("A-v2 control contains non-finite TVT")

_ctb_ids = _ctb_sample["id"].astype(str)
_ctb_wells = _ctb_ids.str.rsplit("_", n=1).str[0]
_ctb_row_ids = _ctb_ids.str.rsplit("_", n=1).str[1].astype(int)
_ctb_track_b = np.full(len(_ctb_sample), np.nan, dtype=float)
_ctb_fallback_wells = 0
_ctb_failed_wells = 0
_ctb_reports = []
for _ctb_position, _ctb_well in enumerate(sorted(_ctb_wells.unique()), start=1):
    _ctb_mask = _ctb_wells.eq(_ctb_well).to_numpy()
    _ctb_positions = np.flatnonzero(_ctb_mask)
    _ctb_requested_rows = _ctb_row_ids.iloc[_ctb_positions].to_numpy(dtype=int)
    _ctb_hw_path = _CTB_DATA / "test" / f"{{_ctb_well}}__horizontal_well.csv"
    _ctb_tw_path = _CTB_DATA / "test" / f"{{_ctb_well}}__typewell.csv"
    try:
        _ctb_hw = pd.read_csv(_ctb_hw_path)
        _ctb_tw = pd.read_csv(_ctb_tw_path)
        if (
            _ctb_requested_rows.min(initial=0) < 0
            or _ctb_requested_rows.max(initial=-1) >= len(_ctb_hw)
        ):
            raise RuntimeError("sample row index is outside horizontal-well rows")
        _ctb_result = predict_well_global_u(
            _ctb_hw.loc[:, list(HW_COLUMNS)].copy(),
            _ctb_tw,
            **TRACK_B_FIXED_PARAMS,
        )
        _ctb_prediction = np.asarray(_ctb_result.posterior_mean, dtype=float)
        if len(_ctb_prediction) != len(_ctb_hw) or not np.isfinite(_ctb_prediction).all():
            raise RuntimeError("Track-B returned invalid trajectory")
        _ctb_track_b[_ctb_positions] = _ctb_prediction[_ctb_requested_rows]
        _ctb_fallback_wells += int(_ctb_result.fallback_used)
        _ctb_reports.append({{
            "well": str(_ctb_well),
            "rows": int(len(_ctb_positions)),
            "fallback_used": bool(_ctb_result.fallback_used),
            "fallback_reason": _ctb_result.fallback_reason,
        }})
    except Exception as _ctb_error:
        # Fail closed: an inference or alignment error must never silently
        # degrade into a valid-looking unchanged-control submission.
        _ctb_failed_wells += 1
        raise RuntimeError(
            f"Track-B failed closed for well {{_ctb_well}}: "
            f"{{type(_ctb_error).__name__}}: {{_ctb_error}}"
        ) from _ctb_error
    print(
        f"Track-B {{_ctb_position}}/{{_ctb_wells.nunique()}} "
        f"well={{_ctb_well}} rows={{len(_ctb_positions)}}",
        flush=True,
    )

if not np.isfinite(_ctb_track_b).all():
    raise RuntimeError("Track-B sample-aligned predictions contain non-finite rows")
if int(np.count_nonzero(np.isfinite(_ctb_track_b))) != len(_ctb_sample):
    raise RuntimeError("Track-B prediction coverage is incomplete")
if _ctb_failed_wells != 0:
    raise RuntimeError("Track-B failed-well count must be zero")
if not _ctb_control.equals(_ctb_control_unchanged):
    raise RuntimeError("A-v2 control DataFrame was mutated")
if _ctb_file_sha256(_CTB_CONTROL_COPY_PATH) != _ctb_control_file_sha_before:
    raise RuntimeError("saved A-v2 control copy changed during Track-B inference")

_ctb_final = _ctb_control.copy(deep=True)
_ctb_final["tvt"] = (
    CONTROL_WEIGHT * _ctb_control["tvt"].to_numpy(dtype=float)
    + TRACK_B_WEIGHT * _ctb_track_b
)
if list(_ctb_final.columns) != ["id", "tvt"]:
    raise RuntimeError("final columns must be exactly id,tvt")
if len(_ctb_final) != len(_ctb_sample):
    raise RuntimeError(
        f"final row count is {{len(_ctb_final)}}; "
        f"sample has {{len(_ctb_sample)}}"
    )
if not _ctb_final["id"].astype(str).equals(_ctb_sample["id"].astype(str)):
    raise RuntimeError("final ID order differs from sample_submission")
if _ctb_final["id"].duplicated().any():
    raise RuntimeError("final submission has duplicate IDs")
if not np.isfinite(_ctb_final["tvt"].to_numpy(dtype=float)).all():
    raise RuntimeError("final submission has non-finite TVT")

_ctb_delta = (
    _ctb_final["tvt"].to_numpy(dtype=float)
    - _ctb_control["tvt"].to_numpy(dtype=float)
)
_ctb_delta_mean = float(np.mean(_ctb_delta))
_ctb_delta_std = float(np.std(_ctb_delta))
_ctb_delta_min = float(np.min(_ctb_delta))
_ctb_delta_max = float(np.max(_ctb_delta))
_CTB_EXPECTED_DELTA_STD_ORDER_FT = 1.4
_CTB_MAX_DELTA_STD_FT = 2.0
if _ctb_delta_std > _CTB_MAX_DELTA_STD_FT:
    raise RuntimeError(
        "control-to-blend delta std is too large for TRACK_B_WEIGHT=0.12: "
        f"std={{_ctb_delta_std:.6f}} ft > "
        f"{{_CTB_MAX_DELTA_STD_FT:.6f}} ft; expected order is "
        f"~{{_CTB_EXPECTED_DELTA_STD_ORDER_FT:.1f}} ft"
    )
_ctb_quantiles = np.quantile(
    _ctb_delta,
    [0.00, 0.01, 0.05, 0.25, 0.50, 0.75, 0.95, 0.99, 1.00],
)
_ctb_delta_report = {{
    "rows": int(len(_ctb_delta)),
    "TRACK_B_WEIGHT": TRACK_B_WEIGHT,
    "CONTROL_WEIGHT": CONTROL_WEIGHT,
    "mean": _ctb_delta_mean,
    "std": _ctb_delta_std,
    "min": _ctb_delta_min,
    "max": _ctb_delta_max,
    "expected_std_order_ft": _CTB_EXPECTED_DELTA_STD_ORDER_FT,
    "max_allowed_std_ft": _CTB_MAX_DELTA_STD_FT,
    "nonzero_rows": int(np.count_nonzero(_ctb_delta)),
    "max_abs": float(np.max(np.abs(_ctb_delta))),
    "quantiles": {{
        _name: float(_value)
        for _name, _value in zip(
            ["min", "q01", "q05", "q25", "q50", "q75", "q95", "q99", "max"],
            _ctb_quantiles,
        )
    }},
    "failed_wells": int(_ctb_failed_wells),
    "model_fallback_wells": int(_ctb_fallback_wells),
    "control_sha256_before_blend": _ctb_control_file_sha_before,
    "control_copy_sha256": _ctb_file_sha256(_CTB_CONTROL_COPY_PATH),
    "global_u_source_sha256": TRACK_B_GLOBAL_U_SOURCE_SHA256,
    "development_well_ids_sha256": TRACK_B_DEVELOPMENT_WELL_IDS_SHA256,
    "weight_derivation": TRACK_B_WEIGHT_DERIVATION,
}}

_ctb_final.to_csv(_CTB_SUBMISSION_PATH, index=False)
_ctb_written = pd.read_csv(_CTB_SUBMISSION_PATH)
if len(_ctb_written) != len(_ctb_sample):
    raise RuntimeError("written submission row count differs from sample")
if not _ctb_written["id"].astype(str).equals(_ctb_sample["id"].astype(str)):
    raise RuntimeError("written submission ID order differs from sample")
if _ctb_written["id"].duplicated().any():
    raise RuntimeError("written submission has duplicate IDs")
if _ctb_written["tvt"].isna().any():
    raise RuntimeError("written submission has NaN TVT")
if not np.isfinite(_ctb_written["tvt"].to_numpy(dtype=float)).all():
    raise RuntimeError("written submission has non-finite TVT")
with open(_CTB_WORK / "control_track_b_delta_report.json", "w", encoding="utf-8") as _ctb_handle:
    _ctb_json.dump(_ctb_delta_report, _ctb_handle, indent=2, sort_keys=True)
pd.DataFrame(_ctb_reports).to_csv(
    _CTB_WORK / "control_track_b_well_report.csv", index=False
)
print("CONTROL_UNCHANGED_SHA256:", _ctb_control_file_sha_before, flush=True)
print("TRACK_B_DEPLOYMENT_WEIGHT:", TRACK_B_WEIGHT, flush=True)
print("CONTROL_DEPLOYMENT_WEIGHT:", CONTROL_WEIGHT, flush=True)
print(
    "TRACK_B_WEIGHT_DERIVATION_REPORT_SHA256:",
    TRACK_B_WEIGHT_DERIVATION_REPORT_SHA256,
    flush=True,
)
print("CONTROL_TO_BLEND_DELTA:", _ctb_delta_report, flush=True)
print(
    "CONTROL_TO_BLEND_DELTA_SUMMARY:",
    {{
        "mean": _ctb_delta_mean,
        "std": _ctb_delta_std,
        "min": _ctb_delta_min,
        "max": _ctb_delta_max,
    }},
    flush=True,
)
print(
    "FINAL_HARD_CHECKS:",
    {{
        "rows": len(_ctb_final),
        "columns": list(_ctb_final.columns),
        "id_order_matches_sample": True,
        "duplicate_ids": int(_ctb_final["id"].duplicated().sum()),
        "nan_tvt": int(_ctb_final["tvt"].isna().sum()),
        "finite_tvt": bool(np.isfinite(_ctb_final["tvt"].to_numpy(dtype=float)).all()),
        "track_b_rows_covered": int(np.count_nonzero(np.isfinite(_ctb_track_b))),
        "track_b_nonfinite": int(np.count_nonzero(~np.isfinite(_ctb_track_b))),
        "failed_wells": int(_ctb_failed_wells),
    }},
    flush=True,
)
'''


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control", type=Path, default=CONTROL_NOTEBOOK)
    parser.add_argument("--global-u", type=Path, default=GLOBAL_U_SOURCE)
    parser.add_argument(
        "--weight-validator",
        type=Path,
        default=WEIGHT_VALIDATOR_SOURCE,
    )
    parser.add_argument(
        "--weight-derivation-report",
        type=Path,
        default=WEIGHT_DERIVATION_REPORT,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--track-b-weight", type=float, default=0.12)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    for output in (args.output, args.manifest):
        if output.exists():
            raise FileExistsError(f"refusing to overwrite: {output}")
        output.parent.mkdir(parents=True, exist_ok=True)
    if _sha256(args.control) != EXPECTED_CONTROL_SHA:
        raise RuntimeError("A-v2 control notebook SHA-256 mismatch")
    if _sha256(args.global_u) != EXPECTED_GLOBAL_U_SHA:
        raise RuntimeError("global_u_align.py SHA-256 mismatch")
    derivation_report = json.loads(
        args.weight_derivation_report.read_text(encoding="utf-8")
    )
    derivation_report_sha256 = _sha256(args.weight_derivation_report)
    selection = derivation_report["selection"]
    selected_candidate = derivation_report["minimax_demo"][
        "selected_demo_candidate"
    ]
    selected_weight = float(args.track_b_weight)
    if (
        selection["status"] != "undecided_pending_user_review"
        or selection["TRACK_B_WEIGHT"] is not None
        or selection["notebook_safety_cap"] != 0.20
        or derivation_report["inputs"]["is_current_a_v2_lb_result"] is not True
        or derivation_report["source_labels"]["control_lb_rmse"]
        != "[自测·本账号 LB 实测]"
        or abs(
            derivation_report["inputs"]["sigma1_control_lb_rmse"] - 6.566
        )
        > 1e-12
        or len(derivation_report["variants"]) != 3
        or derivation_report["sigma2_transfer_choice"][
            "preferred_variant"
        ]
        != "track_b_dev_rmse_scaled_by_population_factor"
        or derivation_report["minimax_demo"]["status"]
        != "current_sigma1_minimax_ready_for_user_selection"
        or abs(selected_candidate["track_b_weight"] - selected_weight)
        > 1e-12
        or selected_candidate["within_notebook_safety_cap_0_20"] is not True
        or selected_candidate["worst_case_scenario"]
        != "track_b_dev_rmse_unscaled"
        or abs(
            selected_candidate["worst_case_expected_rmse"]
            - 6.4363765269645
        )
        > 1e-12
        or derivation_report["safety"][
            "sealed_lockbox_manifest_opened_or_parsed"
        ]
        is not False
        or derivation_report["safety"][
            "sealed_lockbox_wells_or_rows_loaded_scored"
        ]
        != 0
    ):
        raise RuntimeError("weight derivation is not the reviewed safe state")
    if not 0.0 <= selected_weight <= 0.20:
        raise RuntimeError("selected Track-B weight violates 0.20 cap")
    deployment_metadata = {
        "selection_status": "selected",
        "TRACK_B_WEIGHT": selected_weight,
        "max_track_b_weight": 0.20,
        "derivation_report_sha256": derivation_report_sha256,
        "current_a_v2_lb_obtained": True,
        "control_lb_source": "[自测·本账号 LB 实测]",
        "selection_authority": "user_directive_2026-07-26",
    }

    source_document = json.loads(args.control.read_text(encoding="utf-8"))
    source_cells = copy.deepcopy(source_document["cells"])
    source_cell_hashes = [_cell_sha(cell) for cell in source_cells]
    global_u_source = args.global_u.read_text(encoding="utf-8")
    if hashlib.sha256(global_u_source.encode()).hexdigest() != EXPECTED_GLOBAL_U_SHA:
        raise RuntimeError("text-mode global-U SHA differs from file SHA")
    weight_validator_source = args.weight_validator.read_text(
        encoding="utf-8"
    )
    if (
        "MAX_TRACK_B_WEIGHT = 0.20" not in weight_validator_source
        or "def resolve_track_b_weight" not in weight_validator_source
    ):
        raise RuntimeError("unexpected Track-B weight validator source")

    derived_document = copy.deepcopy(source_document)
    derived_document["cells"].append(
        {
            "id": "track-b-d-final",
            "cell_type": "markdown",
            "metadata": {},
            "source": (
                "## D final: fixed-weight Track B augmentation\n\n"
                "The original A-v2 control cells above are structurally "
                "identical to the source notebook's raw JSON cells. "
                "[自测·本账号 LB 实测] sigma1=6.566 fixes the reviewed "
                "minimax Track-B weight at 0.12. Missing, pending, or "
                "above-cap weights fail closed before Track B inference. "
                "This private kernel candidate is for user review only; it "
                "must not be submitted automatically."
            ),
        }
    )
    derived_document["cells"].append(
        {
            "id": "track-b-frozen-blend",
            "cell_type": "code",
            "metadata": {
                "track_b_deployment": deployment_metadata,
            },
            "execution_count": None,
            "outputs": [],
            "source": _appended_code(
                global_u_source,
                weight_validator_source,
                deployment_metadata,
                derivation_report_sha256,
            ),
        }
    )
    derived_document.setdefault("metadata", {})
    derived_document["metadata"]["track_b_deployment"] = {
        "control_notebook_sha256": EXPECTED_CONTROL_SHA,
        "global_u_source_sha256": EXPECTED_GLOBAL_U_SHA,
        "weight_derivation_report_sha256": derivation_report_sha256,
        "weight_validator_source_sha256": _sha256(args.weight_validator),
        "development_well_ids_sha256": EXPECTED_DEV_SHA,
        "deployment_metadata": deployment_metadata,
        "original_cells": len(source_cells),
        "appended_cells": 2,
        "private_kernel_candidate": True,
        "competition_submission_authorized": False,
    }
    args.output.write_text(
        json.dumps(
            derived_document,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )

    written = json.loads(args.output.read_text(encoding="utf-8"))
    written_original_cells = written["cells"][: len(source_cells)]
    written_original_hashes = [
        _cell_sha(cell) for cell in written_original_cells
    ]
    if written_original_hashes != source_cell_hashes:
        raise RuntimeError("an original A-v2 control cell changed")
    if written_original_cells != source_cells:
        raise RuntimeError("original cells differ in raw JSON structure")
    if len(written["cells"]) != len(source_cells) + 2:
        raise RuntimeError("unexpected appended-cell count")

    manifest = {
        "source_label": "[自测]",
        "status": "d_final_private_kernel_ready_not_submitted",
        "control_notebook": str(args.control),
        "control_notebook_sha256": EXPECTED_CONTROL_SHA,
        "output_notebook": str(args.output),
        "output_notebook_sha256": _sha256(args.output),
        "global_u_source": str(args.global_u),
        "global_u_source_sha256": EXPECTED_GLOBAL_U_SHA,
        "weight_derivation_report": str(args.weight_derivation_report),
        "weight_derivation_report_sha256": derivation_report_sha256,
        "weight_validator_source": str(args.weight_validator),
        "weight_validator_source_sha256": _sha256(args.weight_validator),
        "deployment_metadata": deployment_metadata,
        "TRACK_B_WEIGHT": selected_weight,
        "CONTROL_WEIGHT": 1.0 - selected_weight,
        "development_well_ids_sha256": EXPECTED_DEV_SHA,
        "original_cells": len(source_cells),
        "appended_cells": 2,
        "original_cell_hashes_before": source_cell_hashes,
        "original_cell_hashes_after": written_original_hashes,
        "original_cells_exact_match": True,
        "original_cells_raw_json_equal": True,
        "third_party_pickle_loaded": False,
        "c_lockbox_manifest_opened_or_parsed": False,
        "c_lockbox_wells_or_rows_loaded_scored": 0,
    }
    args.manifest.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
