#!/usr/bin/env python3
"""Build Round 10 S1/S2 shells on the frozen a=-0.55 base.

The exact-BYOD source notebook stays immutable.  Each generated notebook
contains the original 58 cells plus one fail-closed postprocessor.  That sole
cell applies the global shift first and the normalized shape second.

This builder never pushes, runs, or submits a Kaggle object.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import build_round9_shift_and_shape_carriers as r9


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = ROOT / "docs" / "control_runs" / "2026-08-01"
SHAPE_ROOT = OUTPUT_ROOT / "shape_probe_shells"
SHIFT_FT = -0.55
SHAPE_C = 1.0

S1_KERNEL = (
    "jinzhouli/rogii-round10-s1-neg055-probe-20260801",
    "ROGII round10 s1 neg055 probe 20260801",
)
S2_KERNEL = (
    "jinzhouli/rogii-round10-s2-neg055-shell-20260801",
    "ROGII round10 s2 neg055 shell 20260801",
)

ROUND9_S1_NOTEBOOK = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-31"
    / "shape_probe_shells"
    / "s1_md_ramp"
    / "kernel_upload_v1"
    / "rogii-s1-md-ramp-shell-20260731.ipynb"
)
ROUND9_S2_NOTEBOOK = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-31"
    / "shape_probe_shells"
    / "s2_bend_shrink"
    / "kernel_upload_v1"
    / "rogii-s2-bend-shrink-shell-20260731.ipynb"
)
ROUND9_NEG055_NOTEBOOK = (
    ROOT
    / "docs"
    / "control_runs"
    / "2026-07-31"
    / "global_shift_neg055"
    / "draw_1"
    / "kernel_upload_v1"
    / "rogii-global-shift-neg055-draw-1-20260731.ipynb"
)
ROUND9_NEG055_REF = "jinzhouli/rogii-global-shift-0-55-draw-1-20260731"
ROUND9_NEG055_SCRIPT_VERSION_ID = 339205398


def replace_once(source: str, old: str, new: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"expected one replacement target, got {count}: {old[:80]!r}"
        )
    return source.replace(old, new, 1)


def combined_s1_source() -> str:
    source = r9.S1_RUNTIME_CELL
    source = replace_once(
        source,
        "# 【我们的改动】S1 shell: per-well normalized-MD ramp, c=+1.0.\n"
        "# Sole appended cell. It reads only MD/TVT_input from hidden test inputs and\n"
        "# applies a globally centered, unit-RMS shape to every submission row.\n",
        "# 【我们的改动】Round 10 S1 on a=-0.55: shift first, then c=+1.0 MD ramp.\n"
        "# Sole appended cell. It reads only MD/TVT_input from hidden test inputs and\n"
        "# applies the shift plus globally centered unit-RMS shape to every row.\n",
    )
    source = replace_once(
        source,
        "_s1_c = 1.0\n",
        "_s1_a = -0.55\n_s1_c = 1.0\n",
    )
    source = replace_once(
        source,
        'if _s1_c != 1.0:\n'
        '    raise RuntimeError("S1 fail-closed: preregistered c must be +1.0")\n',
        'if not _s1_np.isfinite(_s1_a) or _s1_a != -0.55:\n'
        '    raise RuntimeError("S1 fail-closed: preregistered a must be -0.55")\n'
        'if _s1_c != 1.0:\n'
        '    raise RuntimeError("S1 fail-closed: preregistered c must be +1.0")\n',
    )
    source = replace_once(
        source,
        '_s1_out["tvt"] = _s1_base_tvt + _s1_c * _s1_u\n',
        "_s1_expected_delta = _s1_a + _s1_c * _s1_u\n"
        '_s1_out["tvt"] = _s1_base_tvt + _s1_expected_delta\n',
    )
    source = replace_once(
        source,
        "if not _s1_np.allclose(_s1_delta, _s1_c * _s1_u, rtol=0.0, atol=1e-9):\n"
        '    raise RuntimeError("S1 fail-closed: shape was not applied to every row")\n',
        "if not _s1_np.allclose(\n"
        "    _s1_delta, _s1_expected_delta, rtol=0.0, atol=1e-12\n"
        "):\n"
        '    raise RuntimeError("S1 fail-closed: shift plus shape mismatch")\n',
    )
    source = replace_once(
        source,
        "_s1_delta_rms = float(_s1_np.sqrt(_s1_np.mean(_s1_delta ** 2)))\n"
        "if abs(_s1_delta_rms - abs(_s1_c)) >= 1e-9:\n"
        '    raise RuntimeError(f"S1 fail-closed: delta RMS={_s1_delta_rms!r}")\n',
        "_s1_shape_delta = _s1_delta - _s1_a\n"
        "_s1_shape_delta_rms = float(\n"
        "    _s1_np.sqrt(_s1_np.mean(_s1_shape_delta ** 2))\n"
        ")\n"
        "if abs(_s1_shape_delta_rms - abs(_s1_c)) >= 1e-9:\n"
        "    raise RuntimeError(\n"
        '        f"S1 fail-closed: shape delta RMS={_s1_shape_delta_rms!r}"\n'
        "    )\n"
        "_s1_mean_delta = float(_s1_np.mean(_s1_delta))\n"
        "if abs(_s1_mean_delta - _s1_a) >= 1e-9:\n"
        "    raise RuntimeError(\n"
        '        f"S1 fail-closed: mean output delta={_s1_mean_delta!r}"\n'
        "    )\n",
    )
    source = replace_once(
        source,
        '    "shape": "S1_md_ramp",\n    "c": float(_s1_c),\n',
        '    "shape": "S1_md_ramp",\n'
        '    "a": float(_s1_a),\n'
        '    "c": float(_s1_c),\n'
        '    "operation_order": "base_unshifted + a + c*u",\n',
    )
    source = replace_once(
        source,
        '    "delta_rms_ft": _s1_delta_rms,\n',
        '    "shape_delta_rms_ft": _s1_shape_delta_rms,\n'
        '    "mean_output_delta_ft": _s1_mean_delta,\n'
        '    "combined_allclose_atol": 1e-12,\n',
    )
    source = replace_once(
        source,
        'print("S1 shape probe OK", _s1_manifest, flush=True)\n',
        'print("Round 10 S1 a=-0.55 shape probe OK", _s1_manifest, flush=True)\n',
    )
    compile(source, "<round10-s1-runtime-cell>", "exec")
    return source


def combined_s2_source() -> str:
    source = r9.S2_RUNTIME_CELL
    source = replace_once(
        source,
        "# 【我们的改动】S2 shell: bend shrinkage orthogonal to constant and S1.\n"
        "# Sole appended cell. It reads only MD/TVT_input from hidden test inputs,\n"
        "# fits the last K=min(200,n_known) prefix rows, then applies c=+1.0.\n",
        "# 【我们的改动】Round 10 S2 on a=-0.55: shift first, then bend shrinkage.\n"
        "# Sole appended cell. It reads only MD/TVT_input from hidden test inputs,\n"
        "# fits K=min(200,n_known), centers/orthogonalizes, then applies c=+1.0.\n",
    )
    source = replace_once(
        source,
        "_s2_c = 1.0\n",
        "_s2_a = -0.55\n_s2_c = 1.0\n",
    )
    source = replace_once(
        source,
        'if _s2_c != 1.0:\n'
        '    raise RuntimeError("S2 fail-closed: preregistered c must be +1.0")\n',
        'if not _s2_np.isfinite(_s2_a) or _s2_a != -0.55:\n'
        '    raise RuntimeError("S2 fail-closed: preregistered a must be -0.55")\n'
        'if _s2_c != 1.0:\n'
        '    raise RuntimeError("S2 fail-closed: preregistered c must be +1.0")\n',
    )
    source = replace_once(
        source,
        "_s2_v_raw = _s2_base_tvt - _s2_line\n",
        "_s2_shifted_base_tvt = _s2_base_tvt + _s2_a\n"
        "_s2_v_raw = _s2_shifted_base_tvt - _s2_line\n",
    )
    source = replace_once(
        source,
        '_s2_out["tvt"] = _s2_base_tvt + _s2_c * _s2_u\n',
        "_s2_expected_delta = _s2_a + _s2_c * _s2_u\n"
        '_s2_out["tvt"] = _s2_base_tvt + _s2_expected_delta\n',
    )
    source = replace_once(
        source,
        "if not _s2_np.allclose(_s2_delta, _s2_c * _s2_u, rtol=0.0, atol=1e-9):\n"
        '    raise RuntimeError("S2 fail-closed: shape was not applied to every row")\n',
        "if not _s2_np.allclose(\n"
        "    _s2_delta, _s2_expected_delta, rtol=0.0, atol=1e-12\n"
        "):\n"
        '    raise RuntimeError("S2 fail-closed: shift plus shape mismatch")\n',
    )
    source = replace_once(
        source,
        "_s2_delta_rms = float(_s2_np.sqrt(_s2_np.mean(_s2_delta ** 2)))\n"
        "if abs(_s2_delta_rms - abs(_s2_c)) >= 1e-9:\n"
        '    raise RuntimeError(f"S2 fail-closed: delta RMS={_s2_delta_rms!r}")\n',
        "_s2_shape_delta = _s2_delta - _s2_a\n"
        "_s2_shape_delta_rms = float(\n"
        "    _s2_np.sqrt(_s2_np.mean(_s2_shape_delta ** 2))\n"
        ")\n"
        "if abs(_s2_shape_delta_rms - abs(_s2_c)) >= 1e-9:\n"
        "    raise RuntimeError(\n"
        '        f"S2 fail-closed: shape delta RMS={_s2_shape_delta_rms!r}"\n'
        "    )\n"
        "_s2_mean_delta = float(_s2_np.mean(_s2_delta))\n"
        "if abs(_s2_mean_delta - _s2_a) >= 1e-9:\n"
        "    raise RuntimeError(\n"
        '        f"S2 fail-closed: mean output delta={_s2_mean_delta!r}"\n'
        "    )\n",
    )
    source = replace_once(
        source,
        '    "shape": "S2_bend_shrink",\n    "c": float(_s2_c),\n',
        '    "shape": "S2_bend_shrink",\n'
        '    "a": float(_s2_a),\n'
        '    "c": float(_s2_c),\n'
        '    "operation_order": "base_unshifted + a + c*u",\n',
    )
    source = replace_once(
        source,
        '    "delta_rms_ft": _s2_delta_rms,\n',
        '    "shape_delta_rms_ft": _s2_shape_delta_rms,\n'
        '    "mean_output_delta_ft": _s2_mean_delta,\n'
        '    "combined_allclose_atol": 1e-12,\n',
    )
    source = replace_once(
        source,
        'print("S2 shape probe OK", _s2_manifest, flush=True)\n',
        'print("Round 10 S2 a=-0.55 shape probe OK", _s2_manifest, flush=True)\n',
    )
    compile(source, "<round10-s2-runtime-cell>", "exec")
    return source


def verify_round9_lineage(source_nb: dict[str, Any]) -> dict[str, Any]:
    records: dict[str, Any] = {}
    for label, path in (
        ("s1", ROUND9_S1_NOTEBOOK),
        ("s2", ROUND9_S2_NOTEBOOK),
        ("neg055", ROUND9_NEG055_NOTEBOOK),
    ):
        payload = path.read_bytes()
        notebook = json.loads(payload)
        if len(notebook["cells"]) != r9.EXPECTED_SOURCE_CELLS + 1:
            raise RuntimeError(f"{label}: expected exactly one appended cell")
        if notebook["cells"][:-1] != source_nb["cells"]:
            raise RuntimeError(f"{label}: exact-BYOD source cells drifted")
        records[label] = {
            "notebook": str(path.relative_to(ROOT)),
            "sha256": r9.sha256_bytes(payload),
            "source_cells_unchanged": True,
        }
    records["neg055"].update(
        {
            "kernel_ref": ROUND9_NEG055_REF,
            "script_version_id": ROUND9_NEG055_SCRIPT_VERSION_ID,
            "cloud_audit_status": "PASS_FROM_ROUND9_FROZEN_EVIDENCE",
        }
    )
    return records


def augment_manifest(
    manifest: dict[str, Any],
    *,
    lineage: dict[str, Any],
    shape: str,
) -> dict[str, Any]:
    manifest = copy.deepcopy(manifest)
    smoke = manifest["visible_smoke_test"]
    manifest.update(
        {
            "round": 10,
            "date_utc": "2026-08-01",
            "base_shift_a": SHIFT_FT,
            "c": SHAPE_C,
            "operation_order": "apply a=-0.55, then apply c*u",
            "base_unshifted_definition": (
                "submission.csv emitted by the unchanged exact-BYOD 58-cell base"
            ),
            "round9_lineage": lineage,
            "source_cells_canonical_sha256": r9.canonical_sha(
                r9.load_json(r9.SOURCE_NOTEBOOK)["cells"]
            ),
            "authoring_change": (
                "replace the Round 9 shape-only appended cell with one combined "
                "a=-0.55 plus shape cell; exact-BYOD cells remain unchanged"
            ),
            "public_score": None,
            "pushed": False,
            "submitted": False,
            "submission_id": None,
        }
    )
    manifest["fail_closed_gates"].update(
        {
            "combined_delta_allclose": (
                "out - base_unshifted == -0.55 + 1.0*u"
            ),
            "combined_delta_allclose_rtol": 0.0,
            "combined_delta_allclose_atol": 1e-12,
            "mean_output_delta_equals_a_abs_error_lt": 1e-9,
        }
    )
    manifest["runtime_manifest_fields"].update(
        {
            "a": SHIFT_FT,
            "c": SHAPE_C,
            "shape_delta_rms_ft": smoke["shape_delta_rms_ft"],
            "mean_output_delta_ft": smoke["mean_output_delta_ft"],
            "operation_order": smoke["operation_order"],
        }
    )
    if shape == "S2_bend_shrink":
        manifest["s2_shift_invariance"] = (
            "v_raw uses shifted p; v1 subtracts its global mean, so the constant "
            "-0.55 cancels before normalization"
        )
    return manifest


def build_one(
    *,
    source_nb: dict[str, Any],
    source_meta: dict[str, Any],
    source_sha: str,
    lineage: dict[str, Any],
    shape: str,
    runtime_source: str,
    kernel: tuple[str, str],
    output_dir: Path,
) -> dict[str, Any]:
    manifest = r9.build_shape_shell(
        source_nb=source_nb,
        source_meta=source_meta,
        source_sha=source_sha,
        shape=shape,
        runtime_source=runtime_source,
        kernel_id=kernel[0],
        title=kernel[1],
        output_dir=output_dir,
    )
    manifest = augment_manifest(manifest, lineage=lineage, shape=shape)
    r9.write_json(output_dir / "build-manifest.json", manifest)
    return manifest


def main() -> None:
    source_nb, source_meta, source_sha = r9.source_bundle()
    lineage = verify_round9_lineage(source_nb)
    s1_manifest = build_one(
        source_nb=source_nb,
        source_meta=source_meta,
        source_sha=source_sha,
        lineage=lineage,
        shape="S1_md_ramp",
        runtime_source=combined_s1_source(),
        kernel=S1_KERNEL,
        output_dir=SHAPE_ROOT / "s1_md_ramp",
    )
    s2_manifest = build_one(
        source_nb=source_nb,
        source_meta=source_meta,
        source_sha=source_sha,
        lineage=lineage,
        shape="S2_bend_shrink",
        runtime_source=combined_s2_source(),
        kernel=S2_KERNEL,
        output_dir=SHAPE_ROOT / "s2_bend_shrink",
    )
    summary = {
        "s1": {
            "notebook": s1_manifest["built_notebook"],
            "sha256": s1_manifest["built_notebook_sha256"],
            "smoke": s1_manifest["visible_smoke_test"],
        },
        "s2": {
            "notebook": s2_manifest["built_notebook"],
            "sha256": s2_manifest["built_notebook_sha256"],
            "smoke": s2_manifest["visible_smoke_test"],
        },
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
