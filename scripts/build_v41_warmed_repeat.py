#!/usr/bin/env python3
"""Build the Round-2 private warmed-repeat timing notebook (zero submit)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_ablation/baseline-nonguard/kernel_upload_v1/rogii-v41-runtime-cut-baseline-nonguard-20260728a.ipynb"
OUT = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_round2/warmed-repeat/kernel_upload_v1"
SLUG = "rogii-v41-warmed-repeat-n6-20260728a"
N_PASS = 6


def find_cell(nb: dict, needle: str) -> tuple[int, dict]:
    hits = [(i, c) for i, c in enumerate(nb["cells"]) if c.get("cell_type") == "code" and needle in "".join(c.get("source", []))]
    if len(hits) != 1:
        raise RuntimeError(f"expected one cell for {needle!r}, got {len(hits)}")
    return hits[0]


def set_source(cell: dict, text: str) -> None:
    cell["source"] = text.splitlines(keepends=True)


def indent(text: str, spaces: int = 4) -> str:
    pad = " " * spaces
    return "".join(pad + line if line.strip() else line for line in text.splitlines(keepends=True))


def build() -> None:
    nb = json.loads(SOURCE.read_text())
    changes = []

    selector_idx, selector = find_cell(nb, 'with _rt_loop("selector_pf_test_wells"')
    selector_source = "".join(selector["source"]).replace(
        'with _rt_loop("selector_pf_test_wells", len(test_wells), True):',
        'with _rt_loop(f"warmed_repeat_selector_pass_{_wr_pass}", len(test_wells), True):',
        1,
    )
    set_source(selector, f"# OUR ROUND2 MEASUREMENT: same three wells, N={N_PASS} passes.\nfor _wr_pass in range(1, {N_PASS + 1}):\n" + indent(selector_source))
    changes.append({"cell": selector_idx, "change": f"repeat selector loop N={N_PASS}; retain final pass output"})

    lik_idx, lik = find_cell(nb, 'with _rt_loop("learned_likpf_parallel_wells"')
    lik_source = "".join(lik["source"])
    old = '''def build_likpf(wids, split):
    # threads are safe here: the lik-PF numba kernel is compiled with nogil=True, so it
    # releases the GIL and parallelises across threads (no pickling of numba code needed).
    with _rt_loop("learned_likpf_parallel_wells", len(wids), split == 'test'):
        res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
    return pd.concat([r for r in res if r is not None], ignore_index=True)
'''
    new = f'''def build_likpf(wids, split):
    # OUR ROUND2 MEASUREMENT: repeat only the test-well likPF work; train path is unchanged.
    if split == "test":
        res = None
        for _wr_pass in range(1, {N_PASS + 1}):
            with _rt_loop(f"warmed_repeat_likpf_pass_{{_wr_pass}}", len(wids), True):
                res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
        return pd.concat([r for r in res if r is not None], ignore_index=True)
    with _rt_loop("learned_likpf_parallel_wells", len(wids), False):
        res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
    return pd.concat([r for r in res if r is not None], ignore_index=True)
'''
    if lik_source.count(old) != 1:
        raise RuntimeError("learned likPF function shape changed")
    set_source(lik, lik_source.replace(old, new, 1))
    changes.append({"cell": lik_idx, "change": f"repeat learned likPF test loop N={N_PASS}; train path unchanged"})

    gold_idx, gold = find_cell(nb, 'with _rt_loop("gold_calibration_test_wells"')
    gold_source = "".join(gold["source"])
    start = gold_source.index("    _gold_reports = []\n")
    end = gold_source.index("    _gold_report_df = _gold_pd.DataFrame(_gold_reports)\n", start)
    block = gold_source[start:end]
    block = block.replace(
        'with _rt_loop("gold_calibration_test_wells", len(_gold_wells), True):',
        'with _rt_loop(f"warmed_repeat_gold_pass_{_wr_pass}", len(_gold_wells), True):',
        1,
    )
    wrapped = f"    # OUR ROUND2 MEASUREMENT: same three wells, N={N_PASS} passes; keep final pass reports.\n    for _wr_pass in range(1, {N_PASS + 1}):\n" + indent(block, 4)
    set_source(gold, gold_source[:start] + wrapped + gold_source[end:])
    changes.append({"cell": gold_idx, "change": f"repeat Gold calibration loop N={N_PASS}; retain final pass report"})

    report_idx, _ = find_cell(nb, "# OUR PRIVATE-RUN-ONLY runtime gate report")
    summary_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["our-round2-warmed-repeat-summary"]},
        "outputs": [],
        "source": f'''# OUR ROUND2 warmed-repeat summary; prediction output is irrelevant.
import json as _wr_json
import statistics as _wr_stats
from pathlib import Path as _WrPath

_wr_groups = {{"selector": [], "gold": [], "likpf": []}}
for _wr_event in _RT_EVENTS:
    for _wr_name in _wr_groups:
        if _wr_event["label"].startswith(f"warmed_repeat_{{_wr_name}}_pass_"):
            _wr_groups[_wr_name].append(_wr_event)
for _wr_name, _wr_events in _wr_groups.items():
    _wr_events.sort(key=lambda x: int(x["label"].rsplit("_", 1)[-1]))
    if len(_wr_events) != {N_PASS}:
        raise RuntimeError(f"{{_wr_name}} expected {N_PASS} passes, got {{len(_wr_events)}}")

_wr_loop = {{}}
for _wr_name, _wr_events in _wr_groups.items():
    _wr_times = [float(x["seconds"]) for x in _wr_events]
    _wr_plateau = float(_wr_stats.median(_wr_times[1:]))
    _wr_loop[_wr_name] = {{
        "pass_seconds": _wr_times,
        "plateau_median_pass2_to_6_seconds": _wr_plateau,
        "pass1_minus_plateau_seconds": float(_wr_times[0] - _wr_plateau),
    }}
_wr_plateau_total = sum(x["plateau_median_pass2_to_6_seconds"] for x in _wr_loop.values())
_wr_pass1_total = sum(x["pass_seconds"][0] for x in _wr_loop.values())
_wr_m = _wr_plateau_total / 3.0
_wr_n = 3.0 + 22950.6 / _wr_m
_wr_report = {{
    "measurement": "same three public wells repeated six passes in one private run",
    "loops": _wr_loop,
    "plateau_total_seconds_per_three_wells": _wr_plateau_total,
    "pass1_total_seconds_per_three_wells": _wr_pass1_total,
    "total_pass1_minus_plateau_seconds": _wr_pass1_total - _wr_plateau_total,
    "m_seconds_per_well": _wr_m,
    "anchor_formula": "n = 3 + (6.6*3600 - 809.4)/m",
    "inferred_n": _wr_n,
    "within_prior_interval_239_401": bool(239.0 <= _wr_n <= 401.0),
    "prediction_output_relevant": False,
}}
_WrPath("/kaggle/working/warmed_repeat_report.json").write_text(_wr_json.dumps(_wr_report, indent=2, sort_keys=True) + "\\n")
print("WARMED_REPEAT_REPORT", _wr_json.dumps(_wr_report, sort_keys=True), flush=True)
'''.splitlines(keepends=True),
    }
    nb["cells"].insert(report_idx, summary_cell)
    changes.append({"cell": report_idx, "change": "insert warmed-repeat m/preheat/n summary before expected legacy SHA failure"})

    nb.setdefault("metadata", {})["our_round2_change"] = {
        "purpose": "private warmed-repeat marginal-cost measurement",
        "passes": N_PASS,
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "competition_submit_authorized": False,
        "changes": changes,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    out_nb = OUT / f"{SLUG}.ipynb"
    out_nb.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n")
    metadata = {
        "id": f"jinzhouli/{SLUG}", "title": SLUG, "code_file": out_nb.name,
        "language": "python", "kernel_type": "notebook", "is_private": True,
        "enable_gpu": False, "enable_tpu": False, "enable_internet": False,
        "docker_image": "gcr.io/kaggle-images/python@sha256:dafd4ce5668bbf1ad422e4c109e0f18c9623c3a7c7f48b0235f13142755c40b9",
        "keywords": ["private-diagnostic", "warmed-repeat", "our-modification"],
        "dataset_sources": ["phongnguyn23021656/koolbox-offline", "nina2025/rogii-03", "pilkwang/rogii-model-package", "thbdh5765/rogii-v10-fresh-artifacts", "fleongg/rogii-claude-models-pub", "needless090/rogii-tabicl-mirror", "ravaghi/wellbore-geology-prediction-artifacts"],
        "kernel_sources": ["AmgedAlfaqih/7-091-public"],
        "competition_sources": ["rogii-wellbore-geology-prediction"], "model_sources": [],
    }
    (OUT / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    manifest = {"slug": metadata["id"], "notebook_sha256": hashlib.sha256(out_nb.read_bytes()).hexdigest(), "changes": changes, "metadata_fidelity": {k: metadata[k] for k in ["docker_image", "enable_gpu", "dataset_sources", "kernel_sources"]}}
    (OUT.parent / "build-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    build()
