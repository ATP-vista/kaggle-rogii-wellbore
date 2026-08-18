#!/usr/bin/env python3
"""Build private GOLDPROBE kernels: score the three gold profiles against truth.

Measurement question
--------------------
`2026-07-29` LB result: ARM-B (A1 with `RUN_VISIBLE_PREFIX_CALIBRATION=0`) scored
`7.446/7.504/7.533` against ARM-A control `mu=6.5266` -- the visible-prefix
("gold") overlay is worth about `0.97 ft` RMSE on the hidden set, `19.8 sigma_A`.
The overlay ships three hand-set profiles and every run already computes all
three; only one is written to `submission.csv`.  We currently ship `balanced`.

This build measures which profile is actually best, at zero competition-submission
cost, by turning held-out TRAIN wells into a shadow test set.

Design
------
1. An add-only prologue cell builds `/kaggle/working/shadow_data`:
   - `train/`  symlinks every train well EXCEPT the held-out evaluation wells,
   - `test/`   materialises the evaluation wells with the seven train-only
     columns dropped (`TVT` + the six geology surfaces), which is exactly the
     column set real `test/` wells have,
   - `sample_submission.csv` built from the `TVT_input` NaN rows, matching the
     verified `{well}_{row_index}` convention,
   - `goldprobe_truth.parquet` holding the withheld `TVT` for those rows.
   Holding the evaluation wells out of `train/` also disarms the guarded overlap
   override, so this is the guard-off bench `AGENTS.md` s8 requires for ablations.
2. The competition data-root string literals are redirected to the shadow root.
   No other pipeline logic is touched.
3. An add-only epilogue cell scores `submission_self_verified_anchor.csv` (the
   pre-gold base) and the three `submission_gold_prefix_*.csv` files against the
   withheld truth, and dumps per-row predictions so the alpha response curve can
   be fitted locally.

Every output of a single run shares one base prediction, so the profile
comparison is paired within the run.

The notebook never writes a competition submission and never touches the
C-lockbox.
"""

from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "docs/control_runs/2026-07-28/jinzhouli__rogii-arnav-control-byod-pin-20260728a/kernel_upload_v1"
SOURCE_NOTEBOOK = SOURCE_DIR / "rogii-public-6-451-base.ipynb"
SOURCE_METADATA = SOURCE_DIR / "kernel-metadata.json"
OUT_ROOT = ROOT / "docs/control_runs/2026-07-29/goldprobe"

REAL_ROOT = "/kaggle/input/competitions/rogii-wellbore-geology-prediction"
ALT_ROOT = "/kaggle/input/rogii-wellbore-geology-prediction"
SHADOW_ROOT = "/kaggle/working/shadow_data"

N_EVAL = 80
RUNS = [
    {"slug": "rogii-goldprobe-a-20260729", "title": "ROGII GoldProbe A 20260729", "seed": 20260729},
    {"slug": "rogii-goldprobe-b-20260729", "title": "ROGII GoldProbe B 20260729", "seed": 20260730},
]

PROLOGUE = '''\
# === OUR GOLDPROBE CHANGE (add-only prologue) ===
# Build a shadow competition root out of held-out TRAIN wells so the full
# prediction path can be scored against known truth.  Zero competition
# submissions, zero quota probes, no C-lockbox access.
import os as _gp_os
import json as _gp_json
import hashlib as _gp_hashlib
from pathlib import Path as _GpPath

import numpy as _gp_np
import pandas as _gp_pd

_GP_REAL = _GpPath({real_root!r})
_GP_SHADOW = _GpPath({shadow_root!r})
_GP_N_EVAL = {n_eval}
_GP_SEED = {seed}
# Columns present in train/ but absent from real test/ wells (verified against
# data/raw: test header is exactly MD,X,Y,Z,GR,TVT_input).
_GP_DROP = ['TVT', 'ANCC', 'ASTNU', 'ASTNL', 'EGFDU', 'EGFDL', 'BUDA']

_gp_all = sorted(
    p.name.replace('__horizontal_well.csv', '')
    for p in (_GP_REAL / 'train').glob('*__horizontal_well.csv')
)
print('GOLDPROBE train files seen:', len(_gp_all), flush=True)
if len(_gp_all) < 700:
    raise RuntimeError(
        'GOLDPROBE ABORT: competition train mount absent (saw %d wells)' % len(_gp_all)
    )

_gp_rng = _gp_np.random.default_rng(_GP_SEED)
_gp_eval = sorted(_gp_rng.permutation(_gp_np.array(_gp_all))[:_GP_N_EVAL].tolist())
_gp_evalset = set(_gp_eval)
_gp_train = [w for w in _gp_all if w not in _gp_evalset]
if len(_gp_eval) != _GP_N_EVAL or (_gp_evalset & set(_gp_train)):
    raise RuntimeError('GOLDPROBE ABORT: evaluation/train split is not disjoint')

(_GP_SHADOW / 'train').mkdir(parents=True, exist_ok=True)
(_GP_SHADOW / 'test').mkdir(parents=True, exist_ok=True)
for _gp_w in _gp_train:
    for _gp_suf in ('__horizontal_well.csv', '__typewell.csv'):
        _gp_src = _GP_REAL / 'train' / (_gp_w + _gp_suf)
        _gp_dst = _GP_SHADOW / 'train' / (_gp_w + _gp_suf)
        if _gp_src.exists() and not _gp_dst.exists():
            _gp_os.symlink(_gp_src, _gp_dst)

_gp_ids = []
_gp_truth = []
_gp_well_rows = {{}}
for _gp_w in _gp_eval:
    _gp_hw = _gp_pd.read_csv(_GP_REAL / 'train' / (_gp_w + '__horizontal_well.csv'))
    _gp_ti = _gp_hw['TVT_input'].to_numpy(float)
    _gp_nan = _gp_np.flatnonzero(~_gp_np.isfinite(_gp_ti))
    if len(_gp_nan) == 0:
        raise RuntimeError('GOLDPROBE ABORT: %s has no hidden interval' % _gp_w)
    if not _gp_np.array_equal(_gp_nan, _gp_np.arange(_gp_nan[0], len(_gp_hw))):
        raise RuntimeError('GOLDPROBE ABORT: %s hidden interval not contiguous' % _gp_w)
    _gp_tr = _gp_hw['TVT'].to_numpy(float)[_gp_nan]
    if not _gp_np.isfinite(_gp_tr).all():
        raise RuntimeError('GOLDPROBE ABORT: %s truth contains NaN' % _gp_w)
    _gp_out = _gp_hw.drop(columns=[c for c in _GP_DROP if c in _gp_hw.columns])
    if list(_gp_out.columns) != ['MD', 'X', 'Y', 'Z', 'GR', 'TVT_input']:
        raise RuntimeError('GOLDPROBE ABORT: %s shadow columns %r' % (_gp_w, list(_gp_out.columns)))
    _gp_out.to_csv(_GP_SHADOW / 'test' / (_gp_w + '__horizontal_well.csv'), index=False)
    _gp_tw = _GP_SHADOW / 'test' / (_gp_w + '__typewell.csv')
    if not _gp_tw.exists():
        _gp_os.symlink(_GP_REAL / 'train' / (_gp_w + '__typewell.csv'), _gp_tw)
    _gp_ids += ['%s_%d' % (_gp_w, int(i)) for i in _gp_nan]
    _gp_truth += _gp_tr.tolist()
    _gp_well_rows[_gp_w] = int(len(_gp_nan))

_gp_pd.DataFrame({{'id': _gp_ids, 'tvt': 0.0}}).to_csv(
    _GP_SHADOW / 'sample_submission.csv', index=False
)
_gp_pd.DataFrame({{'id': _gp_ids, 'tvt_true': _gp_truth}}).to_parquet(
    '/kaggle/working/goldprobe_truth.parquet', index=False
)

_GP_MANIFEST = dict(
    seed=_GP_SEED,
    n_eval_wells=len(_gp_eval),
    n_shadow_train_wells=len(_gp_train),
    n_eval_rows=len(_gp_ids),
    eval_wells_sha256=_gp_hashlib.sha256('\\n'.join(_gp_eval).encode()).hexdigest(),
    eval_rows_per_well=_gp_well_rows,
    guard_disarmed_by_holdout=True,
    competition_submit_authorized=False,
    quota_probe=False,
    c_lockbox_access='none',
)
_GpPath('/kaggle/working/goldprobe_manifest.json').write_text(
    _gp_json.dumps(_GP_MANIFEST, indent=2, sort_keys=True) + '\\n'
)
print('GOLDPROBE_SHADOW_READY', _gp_json.dumps(
    {{k: v for k, v in _GP_MANIFEST.items() if k != 'eval_rows_per_well'}},
    sort_keys=True,
), flush=True)
'''

EPILOGUE = '''\
# === OUR GOLDPROBE CHANGE (add-only epilogue) ===
# Score the pre-gold base and all three gold profiles against the withheld truth.
# Every file below came out of this one run, so the comparison is paired.
import json as _gpe_json
import hashlib as _gpe_hashlib
from pathlib import Path as _GpePath

import numpy as _gpe_np
import pandas as _gpe_pd

_gpe_truth = _gpe_pd.read_parquet('/kaggle/working/goldprobe_truth.parquet')
_gpe_truth['well'] = _gpe_truth['id'].astype(str).str.rsplit('_', n=1).str[0]

_GPE_FILES = [
    ('base_anchor', '/kaggle/working/submission_self_verified_anchor.csv'),
    ('conservative', '/kaggle/working/submission_gold_prefix_conservative.csv'),
    ('balanced', '/kaggle/working/submission_gold_prefix_balanced.csv'),
    ('aggressive', '/kaggle/working/submission_gold_prefix_aggressive.csv'),
    ('final_submission', '/kaggle/working/submission.csv'),
]

_gpe_scores = {}
_gpe_frame = _gpe_truth.copy()
for _gpe_k, _gpe_p in _GPE_FILES:
    _gpe_path = _GpePath(_gpe_p)
    if not _gpe_path.exists():
        _gpe_scores[_gpe_k] = {'status': 'missing'}
        continue
    _gpe_d = _gpe_pd.read_csv(_gpe_path)[['id', 'tvt']]
    _gpe_d['id'] = _gpe_d['id'].astype(str)
    _gpe_m = _gpe_truth[['id', 'tvt_true']].merge(_gpe_d, on='id', how='left')
    _gpe_pred = _gpe_m['tvt'].to_numpy(float)
    _gpe_err = _gpe_pred - _gpe_m['tvt_true'].to_numpy(float)
    _gpe_frame[_gpe_k] = _gpe_pred
    _gpe_scores[_gpe_k] = {
        'status': 'ok',
        'rmse': float(_gpe_np.sqrt(_gpe_np.nanmean(_gpe_err ** 2))),
        'mae': float(_gpe_np.nanmean(_gpe_np.abs(_gpe_err))),
        'rows': int(len(_gpe_m)),
        'missing_rows': int(_gpe_np.isnan(_gpe_pred).sum()),
        'sha256': _gpe_hashlib.sha256(_gpe_path.read_bytes()).hexdigest(),
    }

_gpe_frame.to_parquet('/kaggle/working/goldprobe_predictions.parquet', index=False)
_GpePath('/kaggle/working/goldprobe_scores.json').write_text(
    _gpe_json.dumps(_gpe_scores, indent=2, sort_keys=True) + '\\n'
)
print('GOLDPROBE_SCORES', _gpe_json.dumps(_gpe_scores, indent=2, sort_keys=True), flush=True)
print('GOLDPROBE_MEASUREMENT_COMPLETE_EXPECTED_STOP', flush=True)
'''


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        f"# === CODE CELL {index} ===\n{''.join(cell.get('source', []))}"
        for index, cell in enumerate(notebook["cells"])
        if cell.get("cell_type") == "code"
    )


def make_cell(source: str, tag: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": [tag]},
        "outputs": [],
        "source": source.splitlines(keepends=True),
    }


def first_code_cell_with(cells: list[dict], needle: str) -> int:
    for index, cell in enumerate(cells):
        if cell.get("cell_type") == "code" and needle in "".join(cell.get("source", [])):
            return index
    raise RuntimeError(f"no code cell contains {needle!r}")


def build(run: dict) -> dict:
    source_bytes = SOURCE_NOTEBOOK.read_bytes()
    notebook = json.loads(source_bytes)
    original_code = code_text(notebook)
    cells = notebook["cells"]

    real_hits = sum(
        "".join(c.get("source", [])).count(REAL_ROOT)
        for c in cells
        if c.get("cell_type") == "code"
    )
    if real_hits != 8:
        raise RuntimeError(f"expected 8 competition-root literals, found {real_hits}")

    insert_at = first_code_cell_with(cells, REAL_ROOT)
    prologue = PROLOGUE.format(
        real_root=REAL_ROOT,
        shadow_root=SHADOW_ROOT,
        n_eval=N_EVAL,
        seed=run["seed"],
    )
    cells.insert(insert_at, make_cell(prologue, "our-goldprobe-shadow-prologue"))

    # Redirect every data-root literal.  The alternate literal is redirected too so
    # a failed shadow build can never silently fall back onto the real competition
    # directory and quietly turn this into a leaky run.
    redirected = 0
    for cell in cells:
        if cell.get("cell_type") != "code":
            continue
        if "our-goldprobe-shadow-prologue" in cell.get("metadata", {}).get("tags", []):
            continue
        source = "".join(cell.get("source", []))
        if REAL_ROOT not in source and ALT_ROOT not in source:
            continue
        redirected += source.count(REAL_ROOT) + source.count(ALT_ROOT)
        source = source.replace(REAL_ROOT, SHADOW_ROOT).replace(ALT_ROOT, SHADOW_ROOT)
        cell["source"] = source.splitlines(keepends=True)

    cells.append(make_cell(EPILOGUE, "our-goldprobe-score-epilogue"))

    out_dir = OUT_ROOT / run["slug"]
    upload_dir = out_dir / "kernel_upload_v1"
    upload_dir.mkdir(parents=True, exist_ok=True)

    notebook_path = upload_dir / SOURCE_NOTEBOOK.name
    notebook_bytes = (json.dumps(notebook, indent=1, ensure_ascii=False) + "\n").encode()
    notebook_path.write_bytes(notebook_bytes)

    metadata = json.loads(SOURCE_METADATA.read_text())
    source_metadata = json.loads(SOURCE_METADATA.read_text())
    metadata["id"] = f"jinzhouli/{run['slug']}"
    metadata["title"] = run["title"]
    for field in ("docker_image", "enable_gpu", "dataset_sources", "kernel_sources",
                  "competition_sources", "enable_internet", "is_private", "machine_shape"):
        if metadata.get(field) != source_metadata.get(field):
            raise RuntimeError(f"metadata fidelity broken on {field}")
    (upload_dir / "kernel-metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n"
    )

    diff = "\n".join(
        difflib.unified_diff(
            original_code.splitlines(),
            code_text(notebook).splitlines(),
            fromfile="control@v1",
            tofile=run["slug"],
            lineterm="",
        )
    )
    (out_dir / "notebook_code.diff").write_text(diff + "\n")

    manifest = {
        "slug": run["slug"],
        "seed": run["seed"],
        "n_eval_wells": N_EVAL,
        "source_notebook": str(SOURCE_NOTEBOOK.relative_to(ROOT)),
        "source_notebook_sha256": sha256_bytes(source_bytes),
        "built_notebook_sha256": sha256_bytes(notebook_bytes),
        "code_cells": sum(1 for c in notebook["cells"] if c["cell_type"] == "code"),
        "data_root_literals_redirected": redirected,
        "added_cells": ["our-goldprobe-shadow-prologue", "our-goldprobe-score-epilogue"],
        "competition_submit_authorized": False,
        "quota_probe": False,
        "c_lockbox_access": "none",
        "metadata_fidelity_fields_unchanged": [
            "docker_image", "enable_gpu", "dataset_sources", "kernel_sources",
            "competition_sources", "enable_internet", "is_private", "machine_shape",
        ],
    }
    (out_dir / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    return manifest


def main() -> None:
    for run in RUNS:
        manifest = build(run)
        print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
