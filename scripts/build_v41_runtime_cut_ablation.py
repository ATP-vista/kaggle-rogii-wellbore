#!/usr/bin/env python3
"""Build R1/R2 private-only V41 runtime-cut ablation notebooks.

All variants disable visible-well same-well lookup paths.  Each R2 variant then
ablates exactly one expensive test-well loop while leaving the rest untouched.
The generated kernels are private diagnostics and are never competition submits.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (
    ROOT
    / "docs/control_runs/2026-07-27/v41_devisualized_dynq0261_private_timed"
    / "kernel_upload_v1/rogii-v41-devisualized-dynq0261-private-timed.ipynb"
)
OUT_ROOT = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_ablation"

DOCKER = (
    "gcr.io/kaggle-images/python@sha256:"
    "dafd4ce5668bbf1ad422e4c109e0f18c9623c3a7c7f48b0235f13142755c40b9"
)
DATASETS = [
    "phongnguyn23021656/koolbox-offline",
    "nina2025/rogii-03",
    "pilkwang/rogii-model-package",
    "thbdh5765/rogii-v10-fresh-artifacts",
    "fleongg/rogii-claude-models-pub",
    "needless090/rogii-tabicl-mirror",
    "ravaghi/wellbore-geology-prediction-artifacts",
]
VARIANTS = {
    "baseline-nonguard": "baseline-nonguard",
    "ablate-selector": "ablate-selector",
    "ablate-gold": "ablate-gold",
    "ablate-likpf": "ablate-likpf",
}


def code_sha(nb: dict) -> str:
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    return hashlib.sha256("\n".join(code).encode()).hexdigest()


def replace_once(text: str, old: str, new: str, label: str) -> str:
    hits = text.count(old)
    if hits != 1:
        raise RuntimeError(f"{label}: expected one match, found {hits}")
    return text.replace(old, new, 1)


def find_cell(nb: dict, needle: str) -> tuple[int, dict]:
    hits = [
        (i, c)
        for i, c in enumerate(nb["cells"])
        if c["cell_type"] == "code" and needle in "".join(c["source"])
    ]
    if len(hits) != 1:
        raise RuntimeError(f"expected one cell containing {needle!r}, found {len(hits)}")
    return hits[0]


def set_source(cell: dict, source: str) -> None:
    cell["source"] = source.splitlines(keepends=True)


def disable_same_well_lookup(nb: dict, changes: list[dict]) -> None:
    idx, cell = find_cell(nb, "RUN_GUARDED_OVERLAP_OVERRIDE = bool")
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "RUN_GUARDED_OVERLAP_OVERRIDE = bool(_profile['run_guarded_overlap_override'])",
        "RUN_GUARDED_OVERLAP_OVERRIDE = False  # OUR CHANGE: hidden-path ablation",
        "guard flag",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "disable guarded and gold contact reapply"})

    idx, cell = find_cell(nb, 'with _rt_loop("selector_pf_test_wells"')
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "        if wid in train_wells:\n",
        "        if False and wid in train_wells:  # OUR CHANGE: hide same-well train copy\n",
        "selector train-copy guard",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "disable selector same-well train-copy branch"})

    idx, cell = find_cell(nb, "def _gold_contact_candidate(wid, hw, data_dir):")
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "def _gold_contact_candidate(wid, hw, data_dir):\n    out = {}\n",
        "def _gold_contact_candidate(wid, hw, data_dir):\n"
        "    # OUR CHANGE: hidden-path ablation; no same-well train lookup candidate.\n"
        "    return {}\n"
        "    out = {}\n",
        "gold lookup candidate",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "disable gold contact_md_lookup candidates"})


def update_runtime_report(nb: dict, changes: list[dict]) -> None:
    idx, cell = find_cell(nb, "_rt_T200 = _rt_F + 200.0 * _rt_c")
    source = "".join(cell["source"])
    replacements = {
        "_rt_T200 = _rt_F + 200.0 * _rt_c": "_rt_T292 = _rt_F + 292.0 * _rt_c",
        "_rt_safety = 9.0 * 3600.0 / _rt_T200": "_rt_safety = 9.0 * 3600.0 / _rt_T292",
        '"T_200_seconds": _rt_T200': '"T_292_seconds": _rt_T292',
        '"T_200_hours": _rt_T200 / 3600.0': '"T_292_hours": _rt_T292 / 3600.0',
        '"safety_factor_9h_over_T200": _rt_safety': '"safety_factor_9h_over_T292": _rt_safety',
        '"gate_under_9h": _rt_T200 < 9.0 * 3600.0': '"gate_under_9h": _rt_T292 < 9.0 * 3600.0',
    }
    for old, new in replacements.items():
        source = replace_once(source, old, new, f"runtime report {old}")
    set_source(cell, source)
    changes.append({"cell": idx, "change": "replace obsolete T_200 report with T_292"})


def ablate_selector(nb: dict, changes: list[dict]) -> None:
    idx, cell = find_cell(nb, 'with _rt_loop("selector_pf_test_wells"')
    replacement = '''# OUR R2 single-loop ablation: omit selector PF/beam work.
sample = pd.read_csv(CFG.dataset_path / 'sample_submission.csv')
sample['well'] = sample['id'].str[:8]
sample['row_idx'] = sample['id'].str[9:].astype(int)
test_hw_files = sorted(glob.glob(str(CFG.dataset_path / 'test' / '*__horizontal_well.csv')))
test_wells = [os.path.basename(f).split('__')[0] for f in test_hw_files]
rows = sub_1[['id', 'tvt']].to_dict('records')
bimodal_report_rows = []
PF_SEED_BRANCH_STATS = {}
with _rt_loop("selector_pf_test_wells", len(test_wells), True):
    pass
print('OUR ABLATION selector_pf_test_wells: using ridge sub_1 as sub_2', flush=True)
'''
    set_source(cell, replacement)
    changes.append({"cell": idx, "change": "ablate selector PF loop; ridge sub_1 fallback"})

    # Downstream DYNQ reads the branch report unconditionally.  With the selector
    # ablated there are no branch rows, so preserve the report schema instead of
    # letting pandas emit a one-byte, headerless CSV.
    idx, cell = find_cell(nb, "_bh_pd.DataFrame(_bh_rows).to_csv")
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "_bh_pd.DataFrame(_bh_rows).to_csv(_BH_WORK / 'pf_seed_branch_hedge_report.csv', index=False)",
        "_bh_pd.DataFrame(_bh_rows, columns=['well', 'reason', 'shift', 'moved_rows']).to_csv("
        "_BH_WORK / 'pf_seed_branch_hedge_report.csv', index=False)",
        "empty selector branch report schema",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "preserve empty PF branch report schema for downstream audit"})


def ablate_gold(nb: dict, changes: list[dict]) -> None:
    idx, cell = find_cell(nb, "RUN_VISIBLE_PREFIX_CALIBRATION = bool")
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "RUN_VISIBLE_PREFIX_CALIBRATION = bool(_profile['run_visible_prefix_calibration'])",
        "RUN_VISIBLE_PREFIX_CALIBRATION = False  # OUR R2 single-loop ablation",
        "gold calibration flag",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "ablate gold_calibration_test_wells"})


def ablate_likpf(nb: dict, changes: list[dict]) -> None:
    idx, cell = find_cell(nb, 'with _rt_loop("learned_likpf_parallel_wells"')
    source = "".join(cell["source"])
    old = '''def build_likpf(wids, split):
    # threads are safe here: the lik-PF numba kernel is compiled with nogil=True, so it
    # releases the GIL and parallelises across threads (no pickling of numba code needed).
    with _rt_loop("learned_likpf_parallel_wells", len(wids), split == 'test'):
        res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
    return pd.concat([r for r in res if r is not None], ignore_index=True)
'''
    new = '''def build_likpf(wids, split):
    # OUR R2 single-loop ablation: legal carry fallback for test lik-PF features.
    if split == 'test':
        fallback_rows = []
        with _rt_loop("learned_likpf_parallel_wells", len(wids), True):
            pass
        for wid in wids:
            hw, _ = load_well(wid, split)
            last = float(hw.loc[hw.TVT_input.notna(), 'TVT_input'].iloc[-1])
            for row_idx in hw.index[hw.TVT_input.isna()]:
                fallback_rows.append({
                    'id': f'{wid}_{int(row_idx)}',
                    'likpf_scale_3': last,
                    'likpf_scale_5': last,
                    'likpf_scale_8': last,
                    'likpf_scale_12': last,
                    'likpf_mean': last,
                })
        print('OUR ABLATION learned_likpf_parallel_wells: carry feature fallback', flush=True)
        return pd.DataFrame(fallback_rows)
    with _rt_loop("learned_likpf_parallel_wells", len(wids), False):
        res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
    return pd.concat([r for r in res if r is not None], ignore_index=True)
'''
    source = replace_once(source, old, new, "learned lik-PF function")
    set_source(cell, source)
    changes.append({"cell": idx, "change": "ablate learned lik-PF; carry feature fallback"})


def build(variant: str, suffix: str, upload_version: str) -> Path:
    nb = json.loads(SOURCE.read_text())
    source_sha = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    changes: list[dict] = []
    disable_same_well_lookup(nb, changes)
    update_runtime_report(nb, changes)
    if variant == "ablate-selector":
        ablate_selector(nb, changes)
    elif variant == "ablate-gold":
        ablate_gold(nb, changes)
    elif variant == "ablate-likpf":
        ablate_likpf(nb, changes)

    slug_tail = f"rogii-v41-runtime-cut-{VARIANTS[variant]}-{suffix}"
    out_dir = OUT_ROOT / variant / f"kernel_upload_{upload_version}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_nb = out_dir / f"{slug_tail}.ipynb"
    nb.setdefault("metadata", {})["our_change"] = {
        "purpose": "private hidden-path runtime ablation",
        "variant": variant,
        "source_notebook_sha256": source_sha,
        "changes": changes,
    }
    out_nb.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n")

    metadata = {
        "id": f"jinzhouli/{slug_tail}",
        "title": slug_tail,
        "code_file": out_nb.name,
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": False,
        "enable_tpu": False,
        "enable_internet": False,
        "docker_image": DOCKER,
        "keywords": ["private-diagnostic", "runtime-ablation", "our-modification"],
        "dataset_sources": DATASETS,
        "kernel_sources": ["AmgedAlfaqih/7-091-public"],
        "competition_sources": ["rogii-wellbore-geology-prediction"],
        "model_sources": [],
    }
    (out_dir / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    manifest = {
        "variant": variant,
        "slug": metadata["id"],
        "source_notebook": str(SOURCE.relative_to(ROOT)),
        "source_notebook_sha256": source_sha,
        "built_notebook_sha256": hashlib.sha256(out_nb.read_bytes()).hexdigest(),
        "source_code_sha256": code_sha(json.loads(SOURCE.read_text())),
        "built_code_sha256": code_sha(nb),
        "metadata_fidelity": {
            "docker_image": DOCKER,
            "enable_gpu": False,
            "dataset_sources": DATASETS,
            "kernel_sources": ["AmgedAlfaqih/7-091-public"],
        },
        "changes": changes,
    }
    manifest_name = "build-manifest.json" if upload_version == "v1" else f"build-manifest-{upload_version}.json"
    (out_dir.parent / manifest_name).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=sorted(VARIANTS))
    parser.add_argument("--suffix", default="20260728a")
    parser.add_argument("--upload-version", default="v1")
    args = parser.parse_args()
    build(args.variant, args.suffix, args.upload_version)


if __name__ == "__main__":
    main()
