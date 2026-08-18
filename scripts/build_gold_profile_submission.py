#!/usr/bin/env python3
"""Build a competition-submission kernel that ships a different gold profile.

The visible-prefix ("gold") overlay computes `conservative`, `balanced` and
`aggressive` on every run and writes all three to disk; `_GOLD_FINAL_SELECTION`
then copies one of them onto `submission.csv`.  Switching profiles therefore
costs **no extra runtime** -- the expensive candidate pool is already shared --
so a profile change carries none of the timeout/yield risk that has killed other
variants in this project.

`2026-07-29` measured the overlay at about `0.97 ft` RMSE (ARM-B `mu=7.4943`
with it off vs ARM-A `mu=6.5266` with `balanced` on).  We ship `balanced`; its
alpha cap is `0.36` and its gate fires on ~58% of wells, while `aggressive` is a
strict superset (~85% of wells, cap `0.56`, 2.2x total correction mass).

Usage
-----
    # ship a built-in profile
    python scripts/build_gold_profile_submission.py --profile aggressive

    # ship a custom profile derived from an existing one
    python scripts/build_gold_profile_submission.py \\
        --profile custom --custom-from balanced --set cap=0.48 --set base=0.10

Writes an upload directory; it does not push and does not submit.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "docs/control_runs/2026-07-28/jinzhouli__rogii-arnav-control-byod-pin-20260728a/kernel_upload_v1"
SOURCE_NOTEBOOK = SOURCE_DIR / "rogii-public-6-451-base.ipynb"
SOURCE_METADATA = SOURCE_DIR / "kernel-metadata.json"
OUT_ROOT = ROOT / "docs/control_runs/2026-07-30/gold_profile_arms"

BRIDGE_ANCHOR = "os.environ['ROGII_GOLD_PROFILE'] = VISIBLE_PREFIX_PROFILE\n"
PROFILE_ANCHOR = "if _GOLD_PROFILE not in _GOLD_PROFILES:\n"

FIDELITY_FIELDS = (
    "docker_image", "enable_gpu", "dataset_sources", "kernel_sources",
    "competition_sources", "enable_internet", "is_private", "machine_shape",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def code_text(notebook: dict) -> str:
    return "\n\n".join(
        f"# === CODE CELL {i} ===\n{''.join(c.get('source', []))}"
        for i, c in enumerate(notebook["cells"])
        if c.get("cell_type") == "code"
    )


def patch_cell(cells: list[dict], anchor: str, addition: str, label: str) -> int:
    hits = [
        i for i, c in enumerate(cells)
        if c.get("cell_type") == "code" and anchor in "".join(c.get("source", []))
    ]
    if len(hits) != 1:
        raise RuntimeError(f"{label}: expected exactly one anchor cell, found {len(hits)}")
    index = hits[0]
    source = "".join(cells[index]["source"])
    if source.count(anchor) != 1:
        raise RuntimeError(f"{label}: anchor is not unique inside cell {index}")
    source = source.replace(anchor, anchor + addition, 1)
    cells[index]["source"] = source.splitlines(keepends=True)
    return index


def build(profile: str, custom_from: str | None, overrides: dict, slug: str, title: str) -> dict:
    source_bytes = SOURCE_NOTEBOOK.read_bytes()
    notebook = json.loads(source_bytes)
    original = code_text(notebook)
    cells = notebook["cells"]
    changes = []

    if profile == "custom":
        if not custom_from:
            raise SystemExit("--profile custom requires --custom-from")
        if not overrides:
            raise SystemExit("--profile custom requires at least one --set key=value")
        injection = (
            "# OUR GOLD PROFILE CHANGE: derive a custom profile and register it.\n"
            f"_GOLD_PROFILES['custom'] = dict(_GOLD_PROFILES[{custom_from!r}])\n"
            f"_GOLD_PROFILES['custom'].update({overrides!r})\n"
            "print('GOLD_CUSTOM_PROFILE', _GOLD_PROFILES['custom'], flush=True)\n"
        )
        changes.append({
            "cell": patch_cell(cells, PROFILE_ANCHOR, injection, "custom profile registration"),
            "change": f"register custom gold profile from {custom_from} with {overrides}",
        })

    bridge = (
        "# OUR GOLD PROFILE CHANGE: ship a different visible-prefix profile.\n"
        "# All three profiles are computed every run regardless; this only selects\n"
        "# which precomputed file is copied onto submission.csv, so runtime is unchanged.\n"
        f"os.environ['ROGII_GOLD_PROFILE'] = {profile!r}\n"
        f"print('GOLD_PROFILE_OVERRIDE', {profile!r}, 'was', VISIBLE_PREFIX_PROFILE, flush=True)\n"
    )
    changes.append({
        "cell": patch_cell(cells, BRIDGE_ANCHOR, bridge, "gold profile selection"),
        "change": f"select gold profile {profile!r}",
    })

    out_dir = OUT_ROOT / slug
    upload = out_dir / "kernel_upload_v1"
    upload.mkdir(parents=True, exist_ok=True)

    notebook_bytes = (json.dumps(notebook, indent=1, ensure_ascii=False) + "\n").encode()
    (upload / SOURCE_NOTEBOOK.name).write_bytes(notebook_bytes)

    metadata = json.loads(SOURCE_METADATA.read_text())
    baseline = json.loads(SOURCE_METADATA.read_text())
    metadata["id"] = f"jinzhouli/{slug}"
    metadata["title"] = title
    for field in FIDELITY_FIELDS:
        if metadata.get(field) != baseline.get(field):
            raise RuntimeError(f"metadata fidelity broken on {field}")
    (upload / "kernel-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")

    diff = "\n".join(difflib.unified_diff(
        original.splitlines(), code_text(notebook).splitlines(),
        fromfile="arnav-control-byod-pin@v1", tofile=slug, lineterm="",
    ))
    (out_dir / "notebook_code.diff").write_text(diff + "\n")

    manifest = {
        "slug": slug,
        "gold_profile": profile,
        "custom_from": custom_from,
        "custom_overrides": overrides or None,
        "source_notebook_sha256": sha256_bytes(source_bytes),
        "built_notebook_sha256": sha256_bytes(notebook_bytes),
        "code_cells": sum(1 for c in cells if c["cell_type"] == "code"),
        "changes": changes,
        "runtime_delta_expected": "none (all profiles already computed every run)",
        "metadata_fidelity_fields_unchanged": list(FIDELITY_FIELDS),
        "pushed": False,
        "submitted": False,
    }
    (out_dir / "build-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True,
                    choices=["conservative", "balanced", "aggressive", "custom"])
    ap.add_argument("--custom-from", choices=["conservative", "balanced", "aggressive"])
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="numeric override for a custom profile, repeatable")
    ap.add_argument("--slug")
    ap.add_argument("--title")
    args = ap.parse_args()

    overrides = {}
    for item in args.set:
        key, _, value = item.partition("=")
        overrides[key.strip()] = float(value)

    slug = args.slug or f"rogii-gold-{args.profile}-20260730"
    title = args.title or f"ROGII Gold {args.profile.title()} 20260730"
    print(json.dumps(build(args.profile, args.custom_from, overrides, slug, title),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
