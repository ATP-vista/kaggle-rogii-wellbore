#!/usr/bin/env python3
"""Build a private, runtime-only Tamam V4 probe on the hidden-compatible model route."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = Path("/private/tmp/audit_tamam/notebooke0b75a04a9.ipynb")
META = Path("/private/tmp/audit_tamam/kernel-metadata.json")
OUT_DIR = ROOT / "docs/control_runs/2026-07-27/tamam_v4_runtime_probe/kernel_upload_v1"
OUT = OUT_DIR / "rogii-tamam-v4-runtime-model-route.ipynb"


def replace_once(source: str, old: str, new: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"expected one match, got {count}: {old[:80]!r}")
    return source.replace(old, new, 1)


def main() -> None:
    nb = json.loads(SRC.read_text())
    code_cells = [c for c in nb["cells"] if c.get("cell_type") == "code"]
    if len(code_cells) != 2:
        raise RuntimeError(f"expected two code cells, got {len(code_cells)}")
    target_cell = max(code_cells, key=lambda c: len(c.get("source", "")))
    source = target_cell["source"]
    if isinstance(source, list):
        source = "".join(source)

    source = """# OUR RUNTIME-PROBE-ONLY instrumentation; prediction algorithm unchanged.
import json as _rt_json
import time as _rt_time
from pathlib import Path as _RtPath
_RT_TOTAL_START = _rt_time.perf_counter()
_RT_EVENTS = []
_RT_ROUTE_STATS = {}

""" + source

    source = replace_once(
        source,
        "    for wi,wid in enumerate(train_wids):\n",
        "    _rt0 = _rt_time.perf_counter()\n"
        "    for wi,wid in enumerate(train_wids):\n",
    )
    source = replace_once(
        source,
        "    udb=dict(tree=cKDTree",
        "    _RT_EVENTS.append({'label':'build_assets_train_wells','wells':len(train_wids),"
        "'seconds':_rt_time.perf_counter()-_rt0,'scalable_with_hidden_wells':False})\n"
        "    print('RUNTIME_LOOP', _RT_EVENTS[-1], flush=True)\n"
        "    udb=dict(tree=cKDTree",
    )
    source = replace_once(
        source,
        "    for wid in train_wids:\n        if wid in exclude: continue\n",
        "    _rt0 = _rt_time.perf_counter()\n"
        "    for wid in train_wids:\n        if wid in exclude: continue\n",
    )
    source = replace_once(
        source,
        "    X=np.vstack(X);Y=np.concatenate(Y)\n",
        "    _RT_EVENTS.append({'label':'train_discriminator_train_wells','wells':len(train_wids)-len(set(exclude)),"
        "'seconds':_rt_time.perf_counter()-_rt0,'scalable_with_hidden_wells':False})\n"
        "    print('RUNTIME_LOOP', _RT_EVENTS[-1], flush=True)\n"
        "    X=np.vstack(X);Y=np.concatenate(Y)\n",
    )
    source = replace_once(
        source,
        "    preds={};stats={'lookup':0,'model':0,'const':0}\n    for wid in test_wids:\n",
        "    preds={};stats={'lookup':0,'model':0,'const':0}\n"
        "    _rt_test0 = _rt_time.perf_counter()\n"
        "    for wid in test_wids:\n",
    )
    source = replace_once(
        source,
        "    sub=ss[['id']].copy();sub['tvt']=sub['id'].map(preds)\n",
        "    _RT_EVENTS.append({'label':'predict_model_test_wells','wells':len(test_wids),"
        "'seconds':_rt_time.perf_counter()-_rt_test0,'scalable_with_hidden_wells':True})\n"
        "    print('RUNTIME_LOOP', _RT_EVENTS[-1], flush=True)\n"
        "    globals()['_RT_ROUTE_STATS'] = dict(stats)\n"
        "    sub=ss[['id']].copy();sub['tvt']=sub['id'].map(preds)\n",
    )
    source = replace_once(
        source,
        'sub = run(out_path="submission.csv", use_lookup=True, use_disc=True, verbose=True)',
        '# Runtime probe deliberately disables public-sample fingerprint lookup because hidden wells use the model route.\n'
        'sub = run(out_path="submission.csv", use_lookup=False, use_disc=True, verbose=True)',
    )
    target_cell["source"] = source

    summary = '''# OUR RUNTIME-PROBE-ONLY extrapolation and strict incremental-budget gate.
_rt_total = _rt_time.perf_counter() - _RT_TOTAL_START
_rt_scalable = [x for x in _RT_EVENTS if x["scalable_with_hidden_wells"]]
if len(_rt_scalable) != 1 or _rt_scalable[0]["wells"] != 3:
    raise RuntimeError(f"invalid scalable-loop instrumentation: {_rt_scalable}")
if _RT_ROUTE_STATS.get("model") != 3 or _RT_ROUTE_STATS.get("lookup") != 0 or _RT_ROUTE_STATS.get("const") != 0:
    raise RuntimeError(f"runtime probe did not exercise three successful model routes: {_RT_ROUTE_STATS}")
_rt_t_well_3 = sum(x["seconds"] for x in _rt_scalable)
_rt_c = _rt_t_well_3 / 3.0
_rt_F = _rt_total - _rt_t_well_3
if _rt_F < 0:
    raise RuntimeError(f"invalid overlapping timers: F={_rt_F}")
_rt_T200 = _rt_F + 200.0 * _rt_c
_rt_report = {
    "probe_route": "model only; public-sample fingerprint lookup deliberately disabled",
    "T_total_3_seconds": _rt_total,
    "T_well_3_seconds": _rt_t_well_3,
    "F_seconds": _rt_F,
    "c_seconds_per_well": _rt_c,
    "T_200_seconds": _rt_T200,
    "T_200_hours": _rt_T200 / 3600.0,
    "incremental_budget_seconds": 1.5 * 3600.0,
    "gate_increment_under_1_5h": _rt_T200 < 1.5 * 3600.0,
    "routing": _RT_ROUTE_STATS,
    "loop_events": _RT_EVENTS,
}
_RtPath("/kaggle/working/runtime_extrapolation.json").write_text(
    _rt_json.dumps(_rt_report, indent=2, sort_keys=True) + "\\n"
)
print("RUNTIME_EXTRAPOLATION", _rt_json.dumps(_rt_report, sort_keys=True), flush=True)
if not _rt_report["gate_increment_under_1_5h"]:
    raise RuntimeError("Tamam V4 incremental runtime gate failed")
print("TAMAM_V4_RUNTIME_GATE_COMPLETE", flush=True)
'''
    nb["cells"].append({
        "cell_type": "code",
        "execution_count": None,
        "metadata": {"tags": ["our-runtime-probe-only"]},
        "outputs": [],
        "source": summary,
    })
    nb.setdefault("metadata", {})["our_change"] = {
        "purpose": "private runtime probe of hidden-compatible model route",
        "prediction_algorithm_changed": False,
        "public_sample_lookup_disabled_for_timing": True,
        "source_sha256": hashlib.sha256(SRC.read_bytes()).hexdigest(),
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n")
    metadata = json.loads(META.read_text())
    metadata.update({
        "id": "jinzhouli/rogii-tamam-v4-private-runtime-model-route",
        "title": "ROGII Tamam V4 private runtime model route",
        "code_file": OUT.name,
        "is_private": True,
    })
    metadata.pop("id_no", None)
    (OUT_DIR / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(OUT)


if __name__ == "__main__":
    main()
