#!/usr/bin/env python3
"""Build a delta-response probe of the A1 (V41 de-visualized + timed) notebook.

The ONLY change is the scalar `_DYN_EXTRA_MAGNITUDE_FT`. Everything else --
source bytes, cell order, timing instrumentation, metadata -- is carried over
verbatim, so the run stays a single-variable experiment on the one layer that
has been shown to move the deliverable (see docs/progress.md 2026-07-28).

Usage:  build_v41_dyn_delta_probe.py <delta> <slug>
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASES = {
    # De-visualized A1 without timing instrumentation.
    "review": ROOT
    / "docs/control_runs/2026-07-27/v41_devisualized_dynq0261_review"
    / "kernel_upload_v1/rogii-v41-devisualized-dynq0261-review.ipynb",
    # What A1 (LB 6.501) was actually submitted from -- Kaggle's submissions page
    # names this kernel at Version 2. Carries the §9 per-well timing, and also an
    # unguarded assertion on A1's visible-well submission SHA. Changing delta makes
    # that assertion fire on the 3-well private run, so a private run of a variant
    # ends in ERROR after submission.csv is already written. It did NOT stop A1
    # from scoring, so the assertion is apparently harmless post-write on the
    # hidden rerun -- but that is inferred, not verified.
    "timed": ROOT
    / "docs/control_runs/2026-07-27/v41_devisualized_dynq0261_private_timed"
    / "kernel_upload_v1/rogii-v41-devisualized-dynq0261-private-timed.ipynb",
}
BASE_CONST = "_DYN_EXTRA_MAGNITUDE_FT = 0.261"

# A1's actual runtime image, pulled from its own cloud record on 2026-07-28, and
# the same digest Kaggle's internal version record gives for prvsiyan V41.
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


def code_sha(nb: dict) -> str:
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    return hashlib.sha256("\n".join(code).encode()).hexdigest()


def main() -> None:
    delta, slug = sys.argv[1], sys.argv[2]
    base = sys.argv[3] if len(sys.argv) > 3 else "review"
    src = BASES[base]
    new_const = f"_DYN_EXTRA_MAGNITUDE_FT = {delta}"

    src_text = src.read_text()
    nb = json.loads(src_text)
    before_sha = code_sha(nb)

    hits = []
    for idx, cell in enumerate(nb["cells"]):
        if cell["cell_type"] != "code":
            continue
        for line_no, line in enumerate(cell["source"]):
            if line.rstrip("\n") == BASE_CONST:
                cell["source"][line_no] = new_const + "\n"
                hits.append((idx, line_no))
    if len(hits) != 1:
        raise SystemExit(f"expected exactly 1 constant line, found {len(hits)}")

    # Nothing else may differ: re-serialise and diff the code text line by line.
    changed = []
    old_cells = json.loads(src_text)["cells"]
    for idx, (old, new) in enumerate(zip(old_cells, nb["cells"])):
        if old["source"] != new["source"]:
            changed.append(idx)
    if changed != [hits[0][0]]:
        raise SystemExit(f"unexpected cells changed: {changed}")

    out_dir = ROOT / f"docs/control_runs/2026-07-28/v41_dyn{delta}_{base}/kernel_upload_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_nb = out_dir / f"{slug.split('/')[-1]}.ipynb"
    out_nb.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n")

    meta = {
        "id": slug,
        "title": f"ROGII V41 DYN delta {delta} {base}",
        "code_file": out_nb.name,
        "language": "python",
        "kernel_type": "notebook",
        "is_private": True,
        "enable_gpu": False,
        "enable_tpu": False,
        "enable_internet": False,
        "docker_image": DOCKER,
        "keywords": ["review-only", "devisualized", "our-modification"],
        "dataset_sources": DATASETS,
        "kernel_sources": ["AmgedAlfaqih/7-091-public"],
        "competition_sources": ["rogii-wellbore-geology-prediction"],
        "model_sources": [],
    }
    (out_dir / "kernel-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")

    (out_dir.parent / "delta_probe.diff").write_text(
        f"--- {src.name}\n"
        f"+++ {slug}@v1\n"
        f"@@ notebook cell {hits[0][0]} / DYN transaction cell @@\n"
        f"-{BASE_CONST}\n+{new_const}\n"
    )
    manifest = {
        "source_notebook": str(src.relative_to(ROOT)),
        "source_code_sha256": before_sha,
        "built_code_sha256": code_sha(nb),
        "sole_change": {"from": BASE_CONST, "to": new_const, "cell": hits[0][0]},
        "docker_image": DOCKER,
        "enable_gpu": False,
        "dataset_sources": DATASETS,
        "kernel_sources": ["AmgedAlfaqih/7-091-public"],
    }
    (out_dir.parent / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
