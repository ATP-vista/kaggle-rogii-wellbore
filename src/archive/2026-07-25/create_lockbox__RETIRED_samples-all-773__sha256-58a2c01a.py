"""Create the procedural C-lockbox manifest exactly once.

Selection reads file names only.  It never loads TVT, features, or predictions.
The resulting manifest must not be regenerated after candidate development.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TRAIN_DIR = ROOT / "data" / "raw" / "train"
DEFAULT_OUTPUT = ROOT / "data" / "processed" / "C_LOCKBOX_DO_NOT_PEEK.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-dir", type=Path, default=DEFAULT_TRAIN_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=20260725)
    parser.add_argument("--wells", type=int, default=180)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.output.exists():
        raise FileExistsError(
            f"refusing to overwrite sealed lockbox manifest: {args.output}"
        )
    well_ids = sorted(
        path.name.replace("__horizontal_well.csv", "")
        for path in args.train_dir.glob("*__horizontal_well.csv")
    )
    if not well_ids:
        raise FileNotFoundError(f"no training wells found under {args.train_dir}")
    if args.wells <= 0 or args.wells >= len(well_ids):
        raise ValueError("--wells must be positive and smaller than the full pool")
    rng = np.random.default_rng(args.seed)
    selected_indices = np.sort(
        rng.choice(len(well_ids), size=args.wells, replace=False)
    )
    selected = [well_ids[int(index)] for index in selected_indices]
    digest = hashlib.sha256(("\n".join(selected) + "\n").encode()).hexdigest()
    manifest = {
        "name": "C_LOCKBOX_DO_NOT_PEEK",
        "status": "sealed",
        "source_label": "[自测]",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": int(args.seed),
        "selection": (
            "Uniform random sample without replacement from sorted training well "
            "IDs; file names only, with no labels/features/predictions loaded."
        ),
        "total_wells": len(well_ids),
        "lockbox_wells": len(selected),
        "development_wells": len(well_ids) - len(selected),
        "well_ids_sha256": digest,
        "well_ids": selected,
        "statistical_limit": (
            "Procedural lockbox from 2026-07-25 onward, not a pristine unseen "
            "set: earlier experiments already reported aggregate OOF results "
            "over the same 773-well pool."
        ),
        "opening_condition": (
            "Open once only after the candidate passes every preregistered "
            "development gate without using these wells for selection."
        ),
        "retired_sets": (
            "B-heldout is retired to development because it was inspected during "
            "Gate2 blend, seed sweep, selector, G3.2, and P1 experiments."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({key: manifest[key] for key in (
        "name",
        "status",
        "seed",
        "total_wells",
        "lockbox_wells",
        "development_wells",
        "well_ids_sha256",
        "statistical_limit",
        "opening_condition",
        "retired_sets",
    )}, indent=2, sort_keys=True))
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
