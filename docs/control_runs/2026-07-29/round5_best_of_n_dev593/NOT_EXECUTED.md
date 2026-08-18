# Round 5 dev593 cloud drafts — SUPERSEDED EXECUTION STATUS

This file's original `NOT EXECUTED` status was superseded by the user's explicit
2026-07-29 authorization to embed dev593 IDs in private Kaggle diagnostic
notebooks and run them.

Current status after the first full-OOF measurement wave:

- exact full OOF diagnostics `run1` and `run6` completed their measurement and
  reached the designed expected-stop `ERROR`; both outputs passed code,
  metadata, exact-dev593, row-integrity, and terminal-marker audits;
- `run2` and `run3` were pushed unchanged after the first GPU slots released,
  but both failed before feature construction with `train_wids=0`; new objects
  `run4` and `run5` independently reproduced the same competition-input mount
  absence. All four cloud pulls preserved the code SHA and declared metadata,
  so none is counted in K and no further retries were created;
- the lightweight `private_pf_replays` remain labeled PF-component diagnostics,
  not full-path exact C1. PF-R2 through PF-R6 completed successfully. PF-R1 V1,
  V2, and a bounded V3 readiness-guard retry proved that its competition input
  mount was absent, so that kernel object was rejected. Byte-identical PF-R7
  replaced it and completed. The six valid runs R2-R7 passed code, exact dev593,
  row-integrity, privacy, and four-field metadata audits; their analysis is under
  `private_pf_replays/cloud_analysis/`;
- no competition submission was created, no quota probe was made, and the
  C-lockbox was not accessed.

Authoritative PF/full-OOF status and outputs are recorded in the run manifests
and Round 5 report. Full OOF remains incomplete at K=2 valid runs; continuation
requires the Kaggle competition input mount to recover.
