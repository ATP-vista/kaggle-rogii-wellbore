#!/usr/bin/env python3
"""Build Round-3 private warmed-repeat timing notebooks (zero submit).

The three variants retain their own source-family metadata.  The control-only
same-well lookup paths are disabled so its three visible sample wells exercise
the hidden-well path, matching the already-nonguard A1 measurement sources.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "docs/control_runs/2026-07-28/v41_runtime_cut_round3/warmed-repeat"
N_PASS = 6

CONTROL_SOURCE = (
    ROOT
    / "docs/control_runs/2026-07-25/jinzhouli__rogii-public-6-451-control-20260725"
    / "kernel_upload_v2/rogii-public-6-451-base.ipynb"
)
CONTROL_METADATA = (
    ROOT
    / "docs/control_runs/2026-07-28/jinzhouli__rogii-arnav-control-byod-pin-20260728a"
    / "kernel_upload_v1/kernel-metadata.json"
)
A1_SOURCE = (
    ROOT
    / "docs/control_runs/2026-07-28/v41_runtime_cut_ablation/baseline-nonguard"
    / "kernel_upload_v1/rogii-v41-runtime-cut-baseline-nonguard-20260728a.ipynb"
)
A1_METADATA = A1_SOURCE.parent / "kernel-metadata.json"
NOGOLD_SOURCE = (
    ROOT
    / "docs/control_runs/2026-07-28/v41_runtime_cut_ablation/ablate-gold"
    / "kernel_upload_v1/rogii-v41-runtime-cut-ablate-gold-20260728a.ipynb"
)
NOGOLD_METADATA = NOGOLD_SOURCE.parent / "kernel-metadata.json"

VARIANTS = {
    "control": {
        "source": CONTROL_SOURCE,
        "metadata": CONTROL_METADATA,
        "loops": ["selector", "gold", "likpf"],
        "already_instrumented": False,
    },
    "a1": {
        "source": A1_SOURCE,
        "metadata": A1_METADATA,
        "loops": ["selector", "gold", "likpf"],
        "already_instrumented": True,
    },
    "a1-nogold": {
        "source": NOGOLD_SOURCE,
        "metadata": NOGOLD_METADATA,
        "loops": ["selector", "likpf"],
        "already_instrumented": True,
    },
}


def code_sha(nb: dict) -> str:
    code = ["".join(c["source"]) for c in nb["cells"] if c.get("cell_type") == "code"]
    return hashlib.sha256("\n".join(code).encode()).hexdigest()


def find_cell(nb: dict, needle: str) -> tuple[int, dict]:
    hits = [
        (i, c)
        for i, c in enumerate(nb["cells"])
        if c.get("cell_type") == "code" and needle in "".join(c.get("source", []))
    ]
    if len(hits) != 1:
        raise RuntimeError(f"expected one cell for {needle!r}, got {len(hits)}")
    return hits[0]


def set_source(cell: dict, text: str) -> None:
    cell["source"] = text.splitlines(keepends=True)


def indent(text: str, spaces: int = 4) -> str:
    pad = " " * spaces
    return "".join(pad + line if line.strip() else line for line in text.splitlines(keepends=True))


def replace_once(text: str, old: str, new: str, label: str) -> str:
    hits = text.count(old)
    if hits != 1:
        raise RuntimeError(f"{label}: expected one match, found {hits}")
    return text.replace(old, new, 1)


def wrap_for_with_timer(source: str, for_line: str, timer_line: str) -> str:
    """Wrap one indentation-delimited for-loop in a timing context."""
    lines = source.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.rstrip("\n") == for_line]
    if len(hits) != 1:
        raise RuntimeError(f"expected one exact for line {for_line!r}, got {len(hits)}")
    start = hits[0]
    base_indent = len(lines[start]) - len(lines[start].lstrip(" "))
    end = len(lines)
    for i in range(start + 1, len(lines)):
        stripped = lines[i].strip()
        if not stripped:
            continue
        cur_indent = len(lines[i]) - len(lines[i].lstrip(" "))
        if cur_indent <= base_indent:
            end = i
            break
    lines[start:end] = [" " * base_indent + timer_line + "\n"] + ["    " + x for x in lines[start:end]]
    return "".join(lines)


def insert_timer_helper(nb: dict, changes: list[dict]) -> None:
    helper = '''# OUR ROUND3 MEASUREMENT: prediction-irrelevant wall-clock event collector.
import contextlib as _rt_contextlib
import time as _rt_time

_RT_EVENTS = []

@_rt_contextlib.contextmanager
def _rt_loop(label, wells, scalable):
    _start = _rt_time.perf_counter()
    try:
        yield
    finally:
        _seconds = _rt_time.perf_counter() - _start
        _RT_EVENTS.append({
            "label": str(label),
            "wells": int(wells),
            "seconds": float(_seconds),
            "scalable_with_hidden_wells": bool(scalable),
        })
        print("RUNTIME_LOOP", _RT_EVENTS[-1], flush=True)
'''
    nb["cells"].insert(
        2,
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {"tags": ["our-round3-runtime-instrumentation"]},
            "outputs": [],
            "source": helper.splitlines(keepends=True),
        },
    )
    changes.append({"cell": 2, "change": "insert private warmed-repeat timer helper"})


def disable_control_same_well_paths(nb: dict, changes: list[dict]) -> None:
    idx, cell = find_cell(nb, "RUN_GUARDED_OVERLAP_OVERRIDE = bool")
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "RUN_GUARDED_OVERLAP_OVERRIDE = bool(_profile['run_guarded_overlap_override'])",
        "RUN_GUARDED_OVERLAP_OVERRIDE = False  # OUR ROUND3 MEASUREMENT: hidden-well path",
        "guard flag",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "disable guarded overlap override for hidden-path timing"})

    idx, cell = find_cell(nb, "Processing {i + 1}/{len(test_wells)}")
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "    if wid in train_wells:\n",
        "    if False and wid in train_wells:  # OUR ROUND3 MEASUREMENT: hide same-well train copy\n",
        "selector same-well branch",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "disable selector same-well train-copy branch"})

    idx, cell = find_cell(nb, "def _gold_contact_candidate(wid, hw, data_dir):")
    source = "".join(cell["source"])
    source = replace_once(
        source,
        "def _gold_contact_candidate(wid, hw, data_dir):\n    out = {}\n",
        "def _gold_contact_candidate(wid, hw, data_dir):\n"
        "    # OUR ROUND3 MEASUREMENT: hidden wells cannot read same-well train contacts.\n"
        "    return {}\n"
        "    out = {}\n",
        "gold contact lookup",
    )
    set_source(cell, source)
    changes.append({"cell": idx, "change": "disable Gold same-well contact candidate"})


def repeat_selector(nb: dict, already_instrumented: bool, changes: list[dict]) -> None:
    needle = 'with _rt_loop("selector_pf_test_wells"' if already_instrumented else "Processing {i + 1}/{len(test_wells)}"
    idx, cell = find_cell(nb, needle)
    source = "".join(cell["source"])
    if already_instrumented:
        source = replace_once(
            source,
            'with _rt_loop("selector_pf_test_wells", len(test_wells), True):',
            'with _rt_loop(f"warmed_repeat_selector_pass_{_wr_pass}", len(test_wells), True):',
            "selector timer label",
        )
    else:
        source = wrap_for_with_timer(
            source,
            "for i, wid in enumerate(test_wells):",
            'with _rt_loop(f"warmed_repeat_selector_pass_{_wr_pass}", len(test_wells), True):',
        )
    set_source(
        cell,
        f"# OUR ROUND3 MEASUREMENT: same three hidden-path wells, N={N_PASS} passes.\n"
        f"for _wr_pass in range(1, {N_PASS + 1}):\n"
        + indent(source),
    )
    changes.append({"cell": idx, "change": f"repeat selector loop N={N_PASS}; retain final pass output"})


def repeat_likpf(nb: dict, already_instrumented: bool, changes: list[dict]) -> None:
    idx, cell = find_cell(nb, "def build_likpf(wids, split):")
    source = "".join(cell["source"])
    if already_instrumented:
        old = '''def build_likpf(wids, split):
    # threads are safe here: the lik-PF numba kernel is compiled with nogil=True, so it
    # releases the GIL and parallelises across threads (no pickling of numba code needed).
    with _rt_loop("learned_likpf_parallel_wells", len(wids), split == 'test'):
        res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
    return pd.concat([r for r in res if r is not None], ignore_index=True)
'''
    else:
        old = '''def build_likpf(wids, split):
    # threads are safe here: the lik-PF numba kernel is compiled with nogil=True, so it
    # releases the GIL and parallelises across threads (no pickling of numba code needed).
    res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
    return pd.concat([r for r in res if r is not None], ignore_index=True)
'''
    new = f'''def build_likpf(wids, split):
    # OUR ROUND3 MEASUREMENT: repeat only test-well likPF work; train path is unchanged.
    if split == "test":
        res = None
        for _wr_pass in range(1, {N_PASS + 1}):
            with _rt_loop(f"warmed_repeat_likpf_pass_{{_wr_pass}}", len(wids), True):
                res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
        return pd.concat([r for r in res if r is not None], ignore_index=True)
    {"with _rt_loop(\"learned_likpf_parallel_wells\", len(wids), False):" if already_instrumented else "# original train path"}
        res = Parallel(n_jobs=CFG.n_jobs, prefer="threads")(delayed(_likpf_rows)(w, split) for w in wids)
    return pd.concat([r for r in res if r is not None], ignore_index=True)
'''
    if not already_instrumented:
        new = new.replace("    # original train path\n        res =", "    res =")
    set_source(cell, replace_once(source, old, new, "learned likPF function"))
    changes.append({"cell": idx, "change": f"repeat learned likPF test loop N={N_PASS}; train path unchanged"})


def repeat_gold(nb: dict, already_instrumented: bool, changes: list[dict]) -> None:
    needle = 'with _rt_loop("gold_calibration_test_wells"' if already_instrumented else "_gold_reports = []"
    idx, cell = find_cell(nb, needle)
    source = "".join(cell["source"])
    if already_instrumented:
        source = replace_once(
            source,
            'with _rt_loop("gold_calibration_test_wells", len(_gold_wells), True):',
            'with _rt_loop(f"warmed_repeat_gold_pass_{_wr_pass}", len(_gold_wells), True):',
            "Gold timer label",
        )
    else:
        source = wrap_for_with_timer(
            source,
            "    for _wi, _wid in enumerate(_gold_wells, 1):",
            'with _rt_loop(f"warmed_repeat_gold_pass_{_wr_pass}", len(_gold_wells), True):',
        )
    start = source.index("    _gold_reports = []\n")
    end = source.index("    _gold_report_df = _gold_pd.DataFrame(_gold_reports)\n", start)
    block = source[start:end]
    wrapped = (
        f"    # OUR ROUND3 MEASUREMENT: same three hidden-path wells, N={N_PASS} passes.\n"
        f"    for _wr_pass in range(1, {N_PASS + 1}):\n"
        + indent(block, 4)
    )
    set_source(cell, source[:start] + wrapped + source[end:])
    changes.append({"cell": idx, "change": f"repeat Gold calibration loop N={N_PASS}; retain final pass reports"})


def insert_summary(nb: dict, loops: list[str], variant: str, changes: list[dict]) -> None:
    groups_literal = json.dumps(loops)
    summary = f'''# OUR ROUND3 warmed-repeat summary; private timing only, never a competition submit.
import json as _r3_json
import statistics as _r3_stats
from pathlib import Path as _R3Path

_r3_names = {groups_literal}
_r3_groups = {{_name: [] for _name in _r3_names}}
for _r3_event in _RT_EVENTS:
    for _r3_name in _r3_names:
        if _r3_event["label"].startswith(f"warmed_repeat_{{_r3_name}}_pass_"):
            _r3_groups[_r3_name].append(_r3_event)
for _r3_name, _r3_events in _r3_groups.items():
    _r3_events.sort(key=lambda x: int(x["label"].rsplit("_", 1)[-1]))
    if len(_r3_events) != {N_PASS}:
        raise RuntimeError(f"{{_r3_name}} expected {N_PASS} passes, got {{len(_r3_events)}}")

_r3_loop = {{}}
for _r3_name, _r3_events in _r3_groups.items():
    _r3_times = [float(x["seconds"]) for x in _r3_events]
    _r3_plateau = float(_r3_stats.median(_r3_times[1:]))
    _r3_loop[_r3_name] = {{
        "pass_seconds": _r3_times,
        "plateau_median_pass2_to_6_seconds": _r3_plateau,
        "pass1_minus_plateau_seconds": float(_r3_times[0] - _r3_plateau),
    }}
_r3_total = sum(x["plateau_median_pass2_to_6_seconds"] for x in _r3_loop.values())
_r3_report = {{
    "variant": "{variant}",
    "measurement": "same three public wells on hidden-well path, repeated six passes in one private run",
    "loops_in_operational_variant": _r3_names,
    "loops": _r3_loop,
    "plateau_total_seconds_per_three_wells": float(_r3_total),
    "m_seconds_per_well": float(_r3_total / 3.0),
    "prediction_output_relevant": False,
    "competition_submit_authorized": False,
}}
_R3Path("/kaggle/working/round3_warmed_repeat_report.json").write_text(
    _r3_json.dumps(_r3_report, indent=2, sort_keys=True) + "\\n"
)
print("ROUND3_WARMED_REPEAT_REPORT", _r3_json.dumps(_r3_report, sort_keys=True), flush=True)
'''
    summary_cell = {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["our-round3-warmed-repeat-summary"]},
        "outputs": [],
        "source": summary.splitlines(keepends=True),
    }
    hits = [
        i
        for i, c in enumerate(nb["cells"])
        if c.get("cell_type") == "code"
        and "# OUR PRIVATE-RUN-ONLY runtime gate report" in "".join(c.get("source", []))
    ]
    if hits:
        if len(hits) != 1:
            raise RuntimeError(f"expected at most one legacy runtime report, got {len(hits)}")
        insert_at = hits[0]
        nb["cells"].insert(insert_at, summary_cell)
        changes.append({"cell": insert_at, "change": "insert Round3 summary before expected legacy SHA failure"})
    else:
        summary_cell["source"] += [
            "raise RuntimeError('ROUND3_PRIVATE_MEASUREMENT_COMPLETE_EXPECTED_ERROR')\n"
        ]
        nb["cells"].append(summary_cell)
        changes.append({"cell": len(nb["cells"]) - 1, "change": "append Round3 summary and expected private-run stop"})


def build(variant: str, repeat: str) -> Path:
    cfg = VARIANTS[variant]
    source_path: Path = cfg["source"]
    nb = json.loads(source_path.read_text())
    changes: list[dict] = []

    if not cfg["already_instrumented"]:
        insert_timer_helper(nb, changes)
        disable_control_same_well_paths(nb, changes)
    repeat_selector(nb, cfg["already_instrumented"], changes)
    repeat_likpf(nb, cfg["already_instrumented"], changes)
    if "gold" in cfg["loops"]:
        repeat_gold(nb, cfg["already_instrumented"], changes)
    insert_summary(nb, cfg["loops"], variant, changes)

    slug = f"rogii-r3-wr-{variant}-{repeat}-20260728"
    out_dir = OUT_ROOT / f"{variant}-{repeat}" / "kernel_upload_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_nb = out_dir / f"{slug}.ipynb"
    nb.setdefault("metadata", {})["our_round3_change"] = {
        "purpose": "private paired-family warmed-repeat marginal-cost measurement",
        "variant": variant,
        "repeat": repeat,
        "passes": N_PASS,
        "source": str(source_path.relative_to(ROOT)),
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "competition_submit_authorized": False,
        "changes": changes,
    }
    out_nb.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n")

    metadata = json.loads(Path(cfg["metadata"]).read_text())
    metadata["id"] = f"jinzhouli/{slug}"
    metadata["title"] = slug
    metadata["code_file"] = out_nb.name
    metadata["is_private"] = True
    metadata["enable_internet"] = False
    metadata["keywords"] = ["private-diagnostic", "round3-warmed-repeat", "our-modification"]
    (out_dir / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")

    manifest = {
        "slug": metadata["id"],
        "variant": variant,
        "repeat": repeat,
        "source_notebook": str(source_path.relative_to(ROOT)),
        "source_notebook_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "built_notebook_sha256": hashlib.sha256(out_nb.read_bytes()).hexdigest(),
        "source_code_sha256": code_sha(json.loads(source_path.read_text())),
        "built_code_sha256": code_sha(nb),
        "loops": cfg["loops"],
        "metadata_fidelity": {
            k: metadata.get(k)
            for k in ["docker_image", "enable_gpu", "dataset_sources", "kernel_sources"]
        },
        "changes": changes,
    }
    (out_dir.parent / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=sorted(VARIANTS))
    parser.add_argument("--repeat", choices=["r1", "r2"], required=True)
    args = parser.parse_args()
    build(args.variant, args.repeat)


if __name__ == "__main__":
    main()
