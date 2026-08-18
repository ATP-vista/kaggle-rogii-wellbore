"""Build the private arnav-control OOF dump kernel without changing its logic."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "arnavsalkade__rogii-public-6-451-base"
)
SOURCE_NOTEBOOK = SOURCE_DIR / "rogii-public-6-451-base.ipynb"
SOURCE_METADATA = SOURCE_DIR / "kernel-metadata.json"
OUTPUT_DIR = (
    ROOT
    / "docs"
    / "control_audit"
    / "2026-07-25"
    / "private_kernel_control_oof_arnav"
)
OUTPUT_NOTEBOOK = OUTPUT_DIR / "rogii-control-oof-arnav-private.ipynb"
OUTPUT_METADATA = OUTPUT_DIR / "kernel-metadata.json"
BUILD_MANIFEST = OUTPUT_DIR / "build-manifest.json"

MARKER = "# CODEX_CONTROL_OOF_DUMP_BEGIN"
INSERT_AFTER = 'fold_scores["ridge (pp)"] = [ridge_score] * CFG.n_splits'
DUMP_CODE = f"""

{MARKER}
# Add-only audit output.  All third-party pickle loading remains inside Kaggle.
import json as _control_json
from pathlib import Path as _ControlPath

_control_row_id = pd.to_numeric(
    train_df["id"].astype(str).str.rsplit("_", n=1).str[-1],
    errors="raise",
).astype("int32")
_control_oof = pd.DataFrame({{
    "well": train_df["well"].astype("category"),
    "row_id": _control_row_id,
    "ytrue": np.asarray(ytrue, dtype=np.float32),
    "control_tvt": np.asarray(base + d, dtype=np.float32),
}})
if len(_control_oof) != len(train_df):
    raise RuntimeError("control OOF row count changed during dump")
if _control_oof[["ytrue", "control_tvt"]].isna().any().any():
    raise RuntimeError("control OOF dump contains NaN")
_control_oof_path = _ControlPath("/kaggle/working/control_oof_arnav.parquet")
_control_oof.to_parquet(
    _control_oof_path,
    index=False,
    compression="zstd",
)
_control_scores = {{
    "overall_scores": overall_scores,
    "fold_scores": fold_scores,
    "rows": int(len(_control_oof)),
    "wells": int(_control_oof["well"].nunique()),
    "nan_ytrue": int(_control_oof["ytrue"].isna().sum()),
    "nan_control_tvt": int(_control_oof["control_tvt"].isna().sum()),
    "pooled_rmse_recomputed": float(
        np.sqrt(np.mean(
            (
                _control_oof["ytrue"].to_numpy(dtype=float)
                - _control_oof["control_tvt"].to_numpy(dtype=float)
            ) ** 2
        ))
    ),
}}
_ControlPath("/kaggle/working/control_oof_arnav_scores.json").write_text(
    _control_json.dumps(
        _control_scores,
        indent=2,
        sort_keys=True,
        default=lambda value: (
            value.item() if hasattr(value, "item") else float(value)
        ),
    ),
    encoding="utf-8",
)
print(
    "CONTROL_OOF_DUMP",
    {{
        "path": str(_control_oof_path),
        "rows": len(_control_oof),
        "wells": _control_oof["well"].nunique(),
        "bytes": _control_oof_path.stat().st_size,
        "pooled_rmse": _control_scores["pooled_rmse_recomputed"],
    }},
)
# CODEX_CONTROL_OOF_DUMP_END
"""


def _source_text(cell: dict) -> str:
    source = cell.get("source", "")
    return "".join(source) if isinstance(source, list) else str(source)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
    original_sources = [_source_text(cell) for cell in notebook["cells"]]
    matching_cells = [
        index
        for index, source in enumerate(original_sources)
        if INSERT_AFTER in source
    ]
    if matching_cells != [24]:
        raise RuntimeError(
            f"expected score cell 24 exactly once, found {matching_cells}"
        )
    target_index = matching_cells[0]
    target_source = original_sources[target_index]
    if MARKER in target_source:
        raise RuntimeError("source notebook already contains control OOF dump")
    updated_source = target_source.replace(
        INSERT_AFTER,
        INSERT_AFTER + DUMP_CODE,
        1,
    )
    if updated_source.count(MARKER) != 1:
        raise RuntimeError("failed to insert exactly one OOF dump")
    notebook["cells"][target_index]["source"] = updated_source.splitlines(
        keepends=True
    )

    # Verify every other cell is byte-for-byte identical at the source level.
    updated_sources = [_source_text(cell) for cell in notebook["cells"]]
    changed_cells = [
        index
        for index, (before, after) in enumerate(
            zip(original_sources, updated_sources, strict=True)
        )
        if before != after
    ]
    if changed_cells != [target_index]:
        raise RuntimeError(f"unexpected changed cells: {changed_cells}")
    recovered = updated_sources[target_index].replace(DUMP_CODE, "", 1)
    if recovered != original_sources[target_index]:
        raise RuntimeError("insertion is not add-only")

    source_metadata = json.loads(SOURCE_METADATA.read_text(encoding="utf-8"))
    metadata = {
        "id": "jinzhouli/rogii-control-oof-arnav-private",
        "title": "ROGII Control OOF Arnav Private",
        "code_file": OUTPUT_NOTEBOOK.name,
        "language": source_metadata["language"],
        "kernel_type": source_metadata["kernel_type"],
        "is_private": True,
        "enable_gpu": source_metadata["enable_gpu"],
        "enable_tpu": False,
        "enable_internet": False,
        "dataset_sources": source_metadata["dataset_sources"],
        "kernel_sources": [],
        "competition_sources": source_metadata["competition_sources"],
        "model_sources": [],
        "machine_shape": source_metadata.get("machine_shape", "NvidiaTeslaT4"),
    }
    if metadata["dataset_sources"] != source_metadata["dataset_sources"]:
        raise RuntimeError("dataset sources changed")
    if len(metadata["dataset_sources"]) != 8:
        raise RuntimeError("expected the original eight dataset sources")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_NOTEBOOK.write_text(
        json.dumps(notebook, ensure_ascii=False),
        encoding="utf-8",
    )
    OUTPUT_METADATA.write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
        "source_notebook_sha256": _sha256(SOURCE_NOTEBOOK),
        "output_notebook_sha256": _sha256(OUTPUT_NOTEBOOK),
        "changed_cell_indices": changed_cells,
        "insert_after": INSERT_AFTER,
        "dump_marker": MARKER,
        "dataset_sources": metadata["dataset_sources"],
        "private": metadata["is_private"],
        "internet": metadata["enable_internet"],
    }
    BUILD_MANIFEST.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))
    print(f"wrote {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
