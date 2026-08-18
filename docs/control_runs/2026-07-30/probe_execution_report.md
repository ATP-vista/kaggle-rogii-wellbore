# 2026-07-30 P-1 / P-3 execution report

## Outcome

`[自测]` Today’s five authorized competition draws are submission-confirmed:

1. P-1 `a=+1.0`, independent run 1, kernel V1.
2. P-1 `a=+1.0`, independent run 2, kernel V1.
3. P-1 `a=+1.0`, independent run 3 retry ref, kernel V1.
4. P-3 `SP45_BLEND_WEIGHT=0.00`, independent run, kernel V1.
5. Unchanged exact-BYOD lottery fallback, kernel V1 / scriptVersionId `338352660`.

The fifth submit response was `0 submissions remaining today`. This is a response
to an authorized submit, not a quota probe.

## Build and cloud-output gates

- P-1 three notebooks are byte-identical, SHA-256
  `32094b1df1342fe973b1c3e0f6610464e0d1324abe91ea8893f3285f159b195b`.
  Source 58 cells / 45 code cells are unchanged and one fail-closed vectorized cell
  is appended. Cloud runtimes for the added cell were `0.050097045s`,
  `0.054628200s`, and `0.052878221s`. Every run changed exactly 14,151/14,151
  rows by exactly `+1.0 ft`; IDs and sample order were preserved.
- P-3 notebook SHA-256 is
  `a7809487913eb31ce2d4ad6e4f8e029fd35b518a5da80adbfc27970d6f2c192a`.
  Only cell 7 changed, with exactly the two preregistered scalar lines.
  The cloud `w=0.00` candidate and `learned_trajectory_submission.csv` are
  byte-identical (SHA-256
  `86a844e369005c38bffcaf6e7fc9b648e032cf1b2477abb17262627ca58a5f6a`).
- `docker_image`, `enable_gpu`, `dataset_sources`, and `kernel_sources` are equal
  to exact-BYOD for all four constructed carriers.
- D-4 is retained as a dead shell with status `GATE_FAILED`; observed clean
  LOOCV gains were `-0.0099 ft` overall and `-0.0404 ft` on R2. It was not pushed
  or submitted.

## Score readout completed on 2026-07-31

Per user instruction, scoring was not monitored. After the user reported that the
five scores were ready, the official submission history and logged-in notebook
pages were read once:

| arm | submission id | scriptVersionId | public |
|---|---:|---:|---:|
| P-1 draw 1 | `55110404` | `339069616` | `6.713` |
| P-1 draw 2 | `55110427` | `339069642` | `6.632` |
| exact-BYOD fallback | `55110529` | `338352660` | `6.454` |
| P-1 draw 3 | `55111370` | `339078747` | `6.668` |
| P-3 w0.00 | `55111374` | `339079108` | `6.553` |

The eight exact-BYOD scores now have `mu0=6.512625` and sample
`sd=0.051933852`. P-1’s three-run mean is `6.671`, which is
`mu0+0.158375` and therefore above the frozen `mu0+0.05` close threshold.
The global-shift line is closed and P-2 will not be built or submitted.

P-3 falls in the frozen `6.20–6.60` partial-migration band, but is
`0.040375` worse than the updated exact-BYOD mean and `0.107` worse than
the account best. With no positive increment and an endpoint contrast below the
engineering measurement threshold, no intermediate weight will be scanned; the
`w_sp45` line is closed.

The frozen D-5 mapping is now:

- slot A candidate: submission `55056680`, `6.446`;
- slot B candidate: submission `55110529`, `6.454`, a different hidden rerun.

No final slot was selected or changed on Kaggle.

Confidence: `>0.999` that all five authorized submit calls were accepted, based on
five CLI exit-0 responses and the remaining-count sequence ending at zero.

Falsifier: Kaggle’s official submission history later shows any one of the five
kernel/version objects absent or rejected, or maps a submitted object to a
different kernel/version than recorded here.
