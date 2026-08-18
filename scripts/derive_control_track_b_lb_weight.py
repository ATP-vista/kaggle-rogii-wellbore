"""Derive pending LB-scale control/Track-B blend-weight candidates.

This script never selects a deployment weight. It records three sigma2
transfer assumptions so the current A-v2 leaderboard result can be inserted
and reviewed later without retuning Track B.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT
    / "data"
    / "processed"
    / "control_track_b_lb_weight_pending_v3.json"
)
TRACK_B_DEV_RMSE = 11.503475941844014
ERROR_CORRELATION_RHO = 0.384595
GATE3_DEV_TO_LB_SCALE = 0.756
TRACK_B_POPULATION_SCALE = 0.8064
NEIGHBOR_DENSITY_NUMERATOR = 8.5582
NEIGHBOR_DENSITY_DENOMINATOR = 9.1271
POPULATION_LB_RMSE = 8.001
GATE3_DEV_RMSE = 10.5811
DEFAULT_CANDIDATE_WEIGHTS = "0.12,0.15,0.233,0.276"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _closed_form_weight(sigma1: float, sigma2: float, rho: float) -> float:
    numerator = sigma1**2 - rho * sigma1 * sigma2
    denominator = (
        sigma1**2 + sigma2**2 - 2.0 * rho * sigma1 * sigma2
    )
    if denominator <= 0.0:
        raise RuntimeError("non-positive blend-weight denominator")
    return numerator / denominator


def _expected_rmse(
    weight: float,
    sigma1: float,
    sigma2: float,
    rho: float,
) -> float:
    variance = (
        (1.0 - weight) ** 2 * sigma1**2
        + weight**2 * sigma2**2
        + 2.0 * weight * (1.0 - weight) * rho * sigma1 * sigma2
    )
    if variance < -1e-12:
        raise RuntimeError("negative expected blend variance")
    return max(variance, 0.0) ** 0.5


def _parse_float_list(value: str) -> list[float]:
    parsed = [float(item.strip()) for item in value.split(",") if item.strip()]
    if not parsed:
        raise ValueError("candidate weight list is empty")
    return parsed


def _parse_user_worst_cases(value: str) -> dict[float, float]:
    if not value.strip():
        return {}
    output: dict[float, float] = {}
    for item in value.split(","):
        weight_text, rmse_text = item.split(":", 1)
        output[float(weight_text.strip())] = float(rmse_text.strip())
    return output


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--control-lb-rmse", type=float, required=True)
    parser.add_argument(
        "--track-b-dev-rmse",
        type=float,
        default=TRACK_B_DEV_RMSE,
    )
    parser.add_argument(
        "--rho",
        type=float,
        default=ERROR_CORRELATION_RHO,
    )
    parser.add_argument(
        "--gate3-dev-to-lb-scale",
        type=float,
        default=GATE3_DEV_TO_LB_SCALE,
    )
    parser.add_argument(
        "--track-b-population-scale",
        type=float,
        default=TRACK_B_POPULATION_SCALE,
    )
    parser.add_argument(
        "--neighbor-density-numerator",
        type=float,
        default=NEIGHBOR_DENSITY_NUMERATOR,
    )
    parser.add_argument(
        "--neighbor-density-denominator",
        type=float,
        default=NEIGHBOR_DENSITY_DENOMINATOR,
    )
    parser.add_argument(
        "--population-lb-rmse",
        type=float,
        default=POPULATION_LB_RMSE,
    )
    parser.add_argument(
        "--gate3-dev-rmse",
        type=float,
        default=GATE3_DEV_RMSE,
    )
    parser.add_argument(
        "--candidate-weights",
        default=DEFAULT_CANDIDATE_WEIGHTS,
    )
    parser.add_argument(
        "--user-worst-case-rmses",
        default="",
        help="Comma-separated weight:rmse pairs for comparison only.",
    )
    parser.add_argument(
        "--control-lb-source-kind",
        choices=("historical_control_demo", "current_a_v2_observed"),
        required=True,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.output.exists():
        raise FileExistsError(f"refusing to overwrite: {args.output}")
    if args.control_lb_rmse <= 0.0 or args.track_b_dev_rmse <= 0.0:
        raise ValueError("sigma RMSE inputs must be positive")
    if not -1.0 <= args.rho <= 1.0:
        raise ValueError("--rho must be in [-1,1]")
    positive_inputs = {
        "gate3-dev-to-lb-scale": args.gate3_dev_to_lb_scale,
        "track-b-population-scale": args.track_b_population_scale,
        "neighbor-density-numerator": args.neighbor_density_numerator,
        "neighbor-density-denominator": args.neighbor_density_denominator,
        "population-lb-rmse": args.population_lb_rmse,
        "gate3-dev-rmse": args.gate3_dev_rmse,
    }
    for name, value in positive_inputs.items():
        if value <= 0.0:
            raise ValueError(f"--{name} must be positive")

    sigma1 = float(args.control_lb_rmse)
    track_b_dev_rmse = float(args.track_b_dev_rmse)
    rho = float(args.rho)
    gate3_scale = float(args.gate3_dev_to_lb_scale)
    population_scale = float(args.track_b_population_scale)
    neighbor_density = (
        float(args.neighbor_density_numerator)
        / float(args.neighbor_density_denominator)
    )
    population_factor_exact = float(args.population_lb_rmse) / (
        float(args.gate3_dev_rmse) * neighbor_density
    )
    cli_candidates = _parse_float_list(args.candidate_weights)
    if any(weight < 0.0 or weight > 1.0 for weight in cli_candidates):
        raise ValueError("--candidate-weights must be in [0,1]")
    user_worst_cases = _parse_user_worst_cases(
        args.user_worst_case_rmses
    )
    variants = []
    for name, sigma2, assumption in (
        (
            "track_b_dev_rmse_unscaled",
            track_b_dev_rmse,
            "sigma2_LB := Track-B dev593 pooled RMSE without scaling",
        ),
        (
            "track_b_dev_rmse_scaled_by_gate3_ratio",
            track_b_dev_rmse * gate3_scale,
            (
                "sigma2_LB := Track-B dev593 pooled RMSE * "
                f"{gate3_scale} Gate-3 dev-to-LB ratio"
            ),
        ),
        (
            "track_b_dev_rmse_scaled_by_population_factor",
            track_b_dev_rmse * population_scale,
            (
                "sigma2_LB := Track-B dev593 pooled RMSE * "
                f"{population_scale} user-specified population transfer; "
                "neighbor-library density is interpretation-only and is not "
                "applied to Track B"
            ),
        ),
    ):
        raw_weight = _closed_form_weight(
            sigma1,
            sigma2,
            rho,
        )
        variants.append(
            {
                "name": name,
                "sigma1_control_lb": sigma1,
                "sigma2_track_b_lb_assumption": sigma2,
                "rho": rho,
                "raw_closed_form_track_b_weight": raw_weight,
                "within_notebook_safety_cap_0_20": (
                    0.0 <= raw_weight <= 0.20
                ),
                "assumption": assumption,
            }
        )

    variant_by_name = {variant["name"]: variant for variant in variants}
    required_generated_candidates = [
        float(
            variant_by_name[
                "track_b_dev_rmse_scaled_by_population_factor"
            ]["raw_closed_form_track_b_weight"]
        ),
        float(
            variant_by_name[
                "track_b_dev_rmse_scaled_by_gate3_ratio"
            ]["raw_closed_form_track_b_weight"]
        ),
    ]
    candidates = sorted(
        set(float(weight) for weight in cli_candidates)
        | set(required_generated_candidates)
    )
    minimax_rows = []
    for weight in candidates:
        scenario_rmses = {
            variant["name"]: _expected_rmse(
                weight,
                sigma1,
                float(variant["sigma2_track_b_lb_assumption"]),
                rho,
            )
            for variant in variants
        }
        worst_name = max(scenario_rmses, key=scenario_rmses.get)
        minimax_rows.append(
            {
                "track_b_weight": weight,
                "within_notebook_safety_cap_0_20": 0.0 <= weight <= 0.20,
                "scenario_expected_rmse": scenario_rmses,
                "worst_case_scenario": worst_name,
                "worst_case_expected_rmse": scenario_rmses[worst_name],
            }
        )
    minimax_choice = min(
        minimax_rows,
        key=lambda row: (
            float(row["worst_case_expected_rmse"]),
            float(row["track_b_weight"]),
        ),
    )
    comparison_rows = []
    for weight, user_rmse in sorted(user_worst_cases.items()):
        calculated_scenarios = {
            variant["name"]: _expected_rmse(
                weight,
                sigma1,
                float(variant["sigma2_track_b_lb_assumption"]),
                rho,
            )
            for variant in variants
        }
        calculated = max(calculated_scenarios.values())
        delta = calculated - user_rmse
        comparison_rows.append(
            {
                "track_b_weight": weight,
                "user_provided_worst_case_rmse": user_rmse,
                "calculated_worst_case_rmse": calculated,
                "delta_calculated_minus_user": delta,
                "matches_same_formula_within_0_001": abs(delta) <= 0.001,
                "calculated_scenarios": calculated_scenarios,
            }
        )

    current_a_v2_observed = (
        args.control_lb_source_kind == "current_a_v2_observed"
    )
    report = {
        "source_labels": {
            "rho": "[自测]",
            "track_b_dev_rmse": "[自测]",
            "gate3_dev_to_lb_scale": "[转述]",
            "neighbor_library_density_inputs": "[转述][用户给定]",
            "population_factor_inputs": "[转述][用户给定]",
            "track_b_population_scale": "[转述][用户指定]",
            "minimax_expected_rmse": "[自测][公式计算]",
            "user_worst_case_rmse": "[转述][用户给定]",
            "control_lb_rmse": (
                "[自测·本账号 LB 实测]"
                if current_a_v2_observed
                else "[转述][历史control演示输入]"
            ),
        },
        "formula": (
            "w*=(sigma1^2-rho*sigma1*sigma2)/"
            "(sigma1^2+sigma2^2-2*rho*sigma1*sigma2)"
        ),
        "inputs": {
            "command_line": {
                "control_lb_rmse": sigma1,
                "track_b_dev_rmse": track_b_dev_rmse,
                "rho": rho,
                "gate3_dev_to_lb_scale": gate3_scale,
                "track_b_population_scale": population_scale,
                "neighbor_density_numerator": (
                    args.neighbor_density_numerator
                ),
                "neighbor_density_denominator": (
                    args.neighbor_density_denominator
                ),
                "population_lb_rmse": args.population_lb_rmse,
                "gate3_dev_rmse": args.gate3_dev_rmse,
                "candidate_weights": args.candidate_weights,
                "user_worst_case_rmses": args.user_worst_case_rmses,
                "control_lb_source_kind": args.control_lb_source_kind,
            },
            "sigma1_control_lb_rmse": sigma1,
            "control_lb_source_kind": args.control_lb_source_kind,
            "is_current_a_v2_lb_result": current_a_v2_observed,
            "sigma2_track_b_dev593_rmse": track_b_dev_rmse,
            "rho_control_track_b_error_dev593": rho,
            "gate3_dev_to_lb_scale": gate3_scale,
            "track_b_population_scale": population_scale,
            "neighbor_library_density_decomposition": {
                "numerator_g32_rmse": float(
                    args.neighbor_density_numerator
                ),
                "denominator_gate3_base_rmse": float(
                    args.neighbor_density_denominator
                ),
                "density_factor_exact": neighbor_density,
                "role": (
                    "interpretation only; not transferred to Track B"
                ),
            },
            "population_factor_decomposition": {
                "population_lb_rmse": float(args.population_lb_rmse),
                "gate3_dev_rmse": float(args.gate3_dev_rmse),
                "neighbor_density_factor": neighbor_density,
                "population_factor_exact": population_factor_exact,
                "user_specified_track_b_transfer": population_scale,
                "absolute_difference_exact_vs_user_specified": abs(
                    population_factor_exact - population_scale
                ),
            },
            "input_sources": {
                "control_lb_rmse": (
                    "user-supplied historical control demonstration input"
                    if not current_a_v2_observed
                    else "current A-v2 observed leaderboard result"
                ),
                "track_b_dev_rmse": (
                    "control_track_b_pair_dev593_strict_report.json"
                ),
                "rho": "control_track_b_pair_dev593_strict_report.json",
                "gate3_dev_to_lb_scale": "project-provided 0.756 ratio",
                "neighbor_density_inputs": (
                    "user-provided 8.5582 and 9.1271"
                ),
                "population_factor_inputs": (
                    "user-provided 8.001 and 10.5811"
                ),
                "track_b_population_scale": "user-specified 0.8064",
                "candidate_weights": "CLI plus generated variant optima",
                "user_worst_case_rmses": (
                    "user-provided comparison values; never used as computed "
                    "minimax scores"
                ),
            },
        },
        "variants": variants,
        "minimax_demo": {
            "status": (
                "current_sigma1_minimax_ready_for_user_selection"
                if current_a_v2_observed
                else "historical_sigma1_demo_not_deployment_selection"
            ),
            "expected_rmse_formula": (
                "sqrt((1-w)^2*sigma1^2+w^2*sigma2^2+"
                "2*w*(1-w)*rho*sigma1*sigma2)"
            ),
            "candidate_generation": {
                "cli_candidates": cli_candidates,
                "generated_required_candidates": (
                    required_generated_candidates
                ),
                "deduplicated_candidates": candidates,
            },
            "rows": minimax_rows,
            "selected_demo_candidate": minimax_choice,
            "user_worst_case_comparison": {
                "rounding_tolerance": 0.001,
                "rows": comparison_rows,
                "interpretation_if_mismatch": (
                    "A mismatch means the user values used rounded inputs, "
                    "a different sigma2 scenario set, or a different rho; "
                    "calculated values are not overwritten."
                ),
            },
        },
        "selection": {
            "status": "undecided_pending_user_review",
            "TRACK_B_WEIGHT": None,
            "reason": (
                "Current A-v2 leaderboard RMSE is not yet available in this "
                "run; the supplied sigma1 is historical control context/demo "
                "only and must "
                "not freeze the deployment weight."
                if not current_a_v2_observed
                else (
                    "Candidate weights are derived, but selection remains "
                    "pending explicit user review."
                )
            ),
            "notebook_safety_cap": 0.20,
        },
        "sigma2_transfer_choice": {
            "status": "provisional_preference_not_weight_selection",
            "preferred_variant": (
                "track_b_dev_rmse_scaled_by_population_factor"
            ),
            "reason": (
                "The neighbor-library density improvement is specific to "
                "Gate 3 and should not be transferred to Track B; the "
                "population factor maps the remaining dev-to-LB shift."
            ),
            "confidence": "low_to_medium",
            "counterevidence": (
                "The population factor inferred from Gate 3 may still not "
                "transfer to Track B."
            ),
        },
        "confidence": {
            "level": (
                "medium_sigma1_observed_sigma2_transferred"
                if current_a_v2_observed
                else "low_pending_current_a_v2_lb"
            ),
            "reason": (
                "The current A-v2 sigma1 is measured on this account, but "
                "Track-B sigma2 still transfers from dev593 under competing "
                "assumptions."
                if current_a_v2_observed
                else (
                    "The true current A-v2 sigma1 is missing and Track-B "
                    "sigma2 must be transferred from dev593 under competing "
                    "assumptions."
                )
            ),
        },
        "counterevidence_that_would_change_the_result": [
            (
                "A repeat of the same A-v2 control on this account differs "
                "materially from the observed sigma1."
                if current_a_v2_observed
                else (
                    "The current A-v2 leaderboard RMSE differs materially "
                    "from the historical 6.504 input."
                )
            ),
            "Hidden-test control/Track-B error correlation differs materially from the supplied dev593 rho.",
            "Track-B hidden-test RMSE does not follow any of the three sigma2 transfer assumptions.",
            "The neighbor-library density and population effects are not multiplicatively separable.",
        ],
        "safety": {
            "deployment_weight_selected": False,
            "minimax_demo_weight_is_not_deployment_weight": True,
            "track_b_retuned": False,
            "leaderboard_used_to_select_weight": False,
            "sealed_lockbox_manifest_opened_or_parsed": False,
            "sealed_lockbox_wells_or_rows_loaded_scored": 0,
        },
        "provenance": {
            "script": str(Path(__file__).resolve()),
            "script_sha256": _sha256(Path(__file__).resolve()),
            "track_b_dev_rmse_source": (
                "data/processed/"
                "control_track_b_pair_dev593_strict_report.json"
            ),
            "rho_source": (
                "data/processed/"
                "control_track_b_pair_dev593_strict_report.json"
            ),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2, sort_keys=True), flush=True)
    print(f"wrote {args.output}", flush=True)


if __name__ == "__main__":
    main()
