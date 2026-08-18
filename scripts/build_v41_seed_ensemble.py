#!/usr/bin/env python3
"""Build the review-only V41 PF seed-group ensemble candidate."""

from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE_DIR = ROOT / "docs/control_runs/2026-07-27/v41_devisualized_dynq0261_review/kernel_upload_v1"
BASE = BASE_DIR / "rogii-v41-devisualized-dynq0261-review.ipynb"
OUT_DIR = ROOT / "docs/control_runs/2026-07-27/v41_seed_ensemble_review"
OUT = OUT_DIR / "rogii-v41-seed-ensemble-review.ipynb"


def code_text(nb: dict) -> str:
    return "\n\n".join(
        f"# === CODE CELL ===\n{''.join(cell.get('source', []))}"
        for cell in nb["cells"]
        if cell.get("cell_type") == "code"
    )


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, got {count}")
    return source.replace(old, new, 1)


def main() -> None:
    base_bytes = BASE.read_bytes()
    nb = json.loads(base_bytes)

    config_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["our-seed-ensemble-change"]},
        "outputs": [],
        "source": (
            "# OUR CHANGE: three independent 128-seed PF groups, averaged group-wise.\n"
            "PF_SEED_GROUP_BASES = (0, 128, 256)\n"
            "PF_SEED_GROUP_SIZE = 128\n"
            "assert len(PF_SEED_GROUP_BASES) == 3\n"
            "assert len(set(PF_SEED_GROUP_BASES)) == len(PF_SEED_GROUP_BASES)\n"
        ).splitlines(keepends=True),
    }
    nb["cells"].insert(2, config_cell)

    # Original cell 7 is now cell 8 after the inserted config cell.
    src = "".join(nb["cells"][8]["source"])
    src = replace_once(
        src,
        """def run_pf_lik_ensemble_scales(hw, tw, scales=SELECTOR_SCALES, n_particles=500, n_seeds=128, branch_stats=None):
    preds = []
    liks = []
    for s in range(n_seeds):
        p, ll = run_particle_filter(hw, tw, n_particles=n_particles, seed=s)
""",
        """def run_pf_lik_ensemble_scales(hw, tw, scales=SELECTOR_SCALES, n_particles=500, n_seeds=128, branch_stats=None, seed_base=0):
    preds = []
    liks = []
    for s in range(n_seeds):
        p, ll = run_particle_filter(hw, tw, n_particles=n_particles, seed=seed_base + s)
""",
        "selector signature and seed shift",
    )
    nb["cells"][8]["source"] = src.splitlines(keepends=True)

    # Original cell 22 is now cell 23. The branch diagnostic deliberately stays on
    # the original 0..127 group so DYNQ0261's classifier is not silently redefined.
    src = "".join(nb["cells"][23]["source"])
    old = """        _seed_branch = {}
        pf_by_scale = run_pf_lik_ensemble_scales(hw_te, tw_ref, n_particles=SP45_SELECTOR_N_PARTICLES, n_seeds=int(globals().get('SELECTOR_PF_SEEDS', SP45_SELECTOR_N_SEEDS)), branch_stats=_seed_branch)
        if _seed_branch:
            PF_SEED_BRANCH_STATS[str(wid)] = _seed_branch
        tvt_pf = pf_by_scale['pf_scale_8']
        print(f'  PF {int(globals().get('SELECTOR_PF_SEEDS', SP45_SELECTOR_N_SEEDS))}-seed lik-ensemble OK scales={SELECTOR_SCALES}')
"""
    new = """        _seed_branch = {}
        _pf_group_outputs = []
        for _pf_group_index, _pf_seed_base in enumerate(PF_SEED_GROUP_BASES):
            _pf_group_outputs.append(run_pf_lik_ensemble_scales(
                hw_te,
                tw_ref,
                n_particles=SP45_SELECTOR_N_PARTICLES,
                n_seeds=PF_SEED_GROUP_SIZE,
                branch_stats=_seed_branch if _pf_group_index == 0 else None,
                seed_base=int(_pf_seed_base),
            ))
        pf_by_scale = {
            _key: np.mean(np.stack([_group[_key] for _group in _pf_group_outputs], axis=0), axis=0)
            for _key in _pf_group_outputs[0]
        }
        if _seed_branch:
            PF_SEED_BRANCH_STATS[str(wid)] = _seed_branch
        tvt_pf = pf_by_scale['pf_scale_8']
        print(
            f'  PF {len(PF_SEED_GROUP_BASES)}x{PF_SEED_GROUP_SIZE}-seed '
            f'group-mean ensemble OK bases={PF_SEED_GROUP_BASES} scales={SELECTOR_SCALES}'
        )
"""
    src = replace_once(src, old, new, "selector group mean")
    nb["cells"][23]["source"] = src.splitlines(keepends=True)

    # Original cell 31 is now cell 32. Each group retains its own likelihood
    # normalization, then the group predictions are averaged pointwise.
    src = "".join(nb["cells"][32]["source"])
    old = """    preds, liks = _pf_lik_allseeds(ev.MD.values.astype(float), ev.Z.values.astype(float), gr_v,
                                   gg, gmin, gst, gs, ls, ir, n_particles, n_seeds, seed_base,
                                   0.998, 0.002, 0.005, 0.1, 0.001, 0.5, init_spr)
    ln = liks - liks.max(); out = {}
    for sc in scales:
        wts = np.exp(ln/float(sc)); wts /= wts.sum(); out[f"pf_scale_{sc:g}"] = (wts[:, None]*preds).sum(0)
    out["pf_mean"] = preds.mean(0)
    q = {}
    if with_quality:
        q = {"pf_best_ll": float(liks.max())/len(ev), "pf_ll_spread": float(liks.std()),
             "pf_pt_std": preds.std(0).astype(np.float32), "pf_gr_sig": gs}
    return out, ev.index.values, q
"""
    new = """    _group_outputs = []
    _group0_quality = {}
    for _group_index, _group_seed_base in enumerate(PF_SEED_GROUP_BASES):
        preds, liks = _pf_lik_allseeds(
            ev.MD.values.astype(float), ev.Z.values.astype(float), gr_v,
            gg, gmin, gst, gs, ls, ir, n_particles, PF_SEED_GROUP_SIZE, int(_group_seed_base),
            0.998, 0.002, 0.005, 0.1, 0.001, 0.5, init_spr,
        )
        ln = liks - liks.max(); _group_out = {}
        for sc in scales:
            wts = np.exp(ln/float(sc)); wts /= wts.sum()
            _group_out[f"pf_scale_{sc:g}"] = (wts[:, None]*preds).sum(0)
        _group_out["pf_mean"] = preds.mean(0)
        _group_outputs.append(_group_out)
        if _group_index == 0 and with_quality:
            _group0_quality = {
                "pf_best_ll": float(liks.max())/len(ev),
                "pf_ll_spread": float(liks.std()),
                "pf_pt_std": preds.std(0).astype(np.float32),
                "pf_gr_sig": gs,
            }
    out = {
        _key: np.mean(np.stack([_group[_key] for _group in _group_outputs], axis=0), axis=0)
        for _key in _group_outputs[0]
    }
    return out, ev.index.values, _group0_quality
"""
    src = replace_once(src, old, new, "learned lik-PF group mean")
    nb["cells"][32]["source"] = src.splitlines(keepends=True)

    nb.setdefault("metadata", {})["our_change"] = {
        "label": "PF_SEED_GROUP_MEAN_3X128",
        "seed_bases": [0, 128, 256],
        "seeds_per_group": 128,
        "aggregation": "likelihood-normalize within each group, pointwise mean across groups",
        "dynq0261_branch_stats": "kept on reference group seed_base=0",
        "base_notebook_sha256": hashlib.sha256(base_bytes).hexdigest(),
        "review_only": True,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n")
    base_nb = json.loads(base_bytes)
    diff = difflib.unified_diff(
        code_text(base_nb).splitlines(keepends=True),
        code_text(nb).splitlines(keepends=True),
        fromfile=str(BASE),
        tofile=str(OUT),
    )
    (OUT_DIR / "seed_ensemble.diff").write_text("".join(diff))
    manifest = {
        "label": "OUR CHANGE - PF seed group mean",
        "base_notebook": str(BASE.relative_to(ROOT)),
        "base_notebook_sha256": hashlib.sha256(base_bytes).hexdigest(),
        "candidate_notebook": str(OUT.relative_to(ROOT)),
        "candidate_notebook_sha256": hashlib.sha256(OUT.read_bytes()).hexdigest(),
        "seed_bases": [0, 128, 256],
        "seeds_per_group": 128,
        "runtime_decision": (
            "BLOCKED: A1 measured F=499.828502s and base T_well,3=379.136696s; "
            "adding selector+learned lik-PF groups projects 3x128 to 16.181697h "
            "and 2x128 to 11.670794h, so neither satisfies the 9h or 2x-margin gate"
        ),
        "push_or_submit": False,
    }
    (OUT_DIR / "build-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
