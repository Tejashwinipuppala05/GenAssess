from __future__ import annotations

import argparse
import hashlib
import json
import platform
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.technical.adaptive import (
    fit_candidate_performance_model,
    select_next_technical_question,
)


TOPICS = ("SQL", "DBMS", "Data Structures", "Cloud")
DIFFICULTIES = ("Easy", "Medium", "Hard")
ROLE = "Data Analyst"
TARGET_SCORE = 65.0
MIN_TRAIN_EXAMPLES = 5
SCENARIOS = {
    "matched_additive": {
        "topic_skill_sd": 0.13,
        "difficulty_effect": {"Easy": 0.12, "Medium": 0.0, "Hard": -0.13},
    },
    "topic_dominant": {
        "topic_skill_sd": 0.22,
        "difficulty_effect": {"Easy": 0.0, "Medium": 0.0, "Hard": 0.0},
    },
    "difficulty_dominant": {
        "topic_skill_sd": 0.02,
        "difficulty_effect": {"Easy": 0.20, "Medium": 0.0, "Hard": -0.20},
    },
    "inverted_difficulty": {
        "topic_skill_sd": 0.13,
        "difficulty_effect": {"Easy": -0.12, "Medium": 0.0, "Hard": 0.13},
    },
    "homogeneous": {
        "topic_skill_sd": 0.0,
        "difficulty_effect": {"Easy": 0.0, "Medium": 0.0, "Hard": 0.0},
    },
}


def _reproducibility_metadata() -> dict[str, Any]:
    repository_root = Path(__file__).resolve().parents[1]
    source_files = (
        Path(__file__).resolve(),
        repository_root / "src" / "technical" / "adaptive.py",
    )
    return {
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "python_build": sys.version.splitlines()[0],
        "platform": platform.platform(),
        "source_sha256": {
            str(path.relative_to(repository_root)): hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in source_files
        },
    }


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _make_candidate(
    generator: random.Random,
    questions_per_cell: int,
    scenario: str,
) -> tuple[dict[tuple[str, str], float], list[dict[str, Any]], list[dict[str, Any]]]:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown simulation scenario: {scenario}")
    design = SCENARIOS[scenario]
    ability = generator.uniform(0.42, 0.78)
    topic_skill = {
        topic: generator.gauss(0.0, design["topic_skill_sd"])
        for topic in TOPICS
    }
    difficulty_effect = design["difficulty_effect"]
    expected_scores = {
        (topic, difficulty): 100.0 * _clamp(
            ability + topic_skill[topic] + difficulty_effect[difficulty],
            0.12,
            0.92,
        )
        for topic in TOPICS
        for difficulty in DIFFICULTIES
    }
    bank = [
        {
            "id": f"{topic}-{difficulty}-{index}",
            "topic": topic,
            "category": topic,
            "difficulty": difficulty,
        }
        for topic, difficulty in expected_scores
        for index in range(questions_per_cell)
    ]
    training = []
    for _ in range(MIN_TRAIN_EXAMPLES):
        topic, difficulty = generator.choice(tuple(expected_scores))
        score = round(_clamp(
            generator.gauss(expected_scores[(topic, difficulty)], 18.0), 0.0, 100.0
        ))
        training.append({"topic": topic, "difficulty": difficulty, "score": score})
    return expected_scores, bank, training


def _score_prediction(
    examples: list[dict[str, Any]],
    topic: str,
    difficulty: str,
    strategy: str,
) -> float:
    prior_mean = TARGET_SCORE
    prior_strength = 4.0
    if strategy == "candidate_global":
        total = sum(example["score"] for example in examples)
        return (prior_mean * prior_strength + total) / (
            prior_strength + len(examples)
        )

    topic_examples = [example for example in examples if example["topic"] == topic]
    global_mean = (
        prior_mean * prior_strength
        + sum(example["score"] for example in examples)
    ) / (prior_strength + len(examples))
    topic_strength = 4.0
    if strategy == "topic_mean":
        return (
            global_mean * topic_strength
            + sum(example["score"] for example in topic_examples)
        ) / (topic_strength + len(topic_examples))

    model = fit_candidate_performance_model(examples)
    if model is None:
        return global_mean
    return 100.0 * model.predict_success_probability(topic, difficulty)


def _policy_question(
    policy: str,
    bank: list[dict[str, Any]],
    used_ids: set[str],
    episode_history: list[dict[str, Any]],
    all_history: list[dict[str, Any]],
    experience: str,
    generator: random.Random,
) -> dict[str, Any]:
    if policy == "uniform_random":
        available = [question for question in bank if question["id"] not in used_ids]
        return generator.choice(available)
    if policy == "fixed_sequence":
        cells = [
            (topic, difficulty)
            for topic in TOPICS
            for difficulty in DIFFICULTIES
        ]
        episode = len(used_ids)
        cell = cells[episode % len(cells)]
        cell_questions = sorted(
            (
                question
                for question in bank
                if (question["topic"], question["difficulty"]) == cell
                and question["id"] not in used_ids
            ),
            key=lambda question: int(question["id"].rsplit("-", 1)[1]),
        )
        if not cell_questions:
            raise RuntimeError("Balanced fixed-sequence schedule exhausted a cell.")
        return cell_questions[0]
    if policy == "bank_order_fixed":
        available = [question for question in bank if question["id"] not in used_ids]
        return available[0]
    heuristic_components = {
        "difficulty_only": frozenset({"difficulty"}),
        "role_only": frozenset({"role_category"}),
        "no_weak_topic": frozenset({"difficulty", "role_category"}),
        "no_role_category": frozenset({"difficulty", "weak_topic"}),
    }.get(policy)
    question = select_next_technical_question(
        bank,
        used_ids,
        episode_history,
        ROLE,
        experience,
        rng=generator,
        performance_history=all_history if policy == "personalized" else None,
        heuristic_components=heuristic_components,
    )
    if question is None:
        raise RuntimeError(f"{policy} policy exhausted the synthetic question bank")
    return question


def _bootstrap_interval(
    candidate_values: list[float],
    generator: random.Random,
    samples: int = 2000,
) -> list[float]:
    if len(candidate_values) < 2:
        return [candidate_values[0], candidate_values[0]]
    means = [
        statistics.fmean(generator.choices(candidate_values, k=len(candidate_values)))
        for _ in range(samples)
    ]
    means.sort()
    return [means[int(0.025 * samples)], means[int(0.975 * samples)]]


def evaluate(
    candidates: int = 200,
    episodes: int = 30,
    seed: int = 2026,
    scenario: str = "matched_additive",
) -> dict[str, Any]:
    if candidates < 2:
        raise ValueError("candidates must be at least 2 for paired intervals.")
    if episodes < 1:
        raise ValueError("episodes must be at least 1.")
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown simulation scenario: {scenario}")

    root = random.Random(seed)
    prediction_errors: dict[str, list[float]] = defaultdict(list)
    policy_results: dict[str, dict[str, list[float]]] = {
        name: {
            "observed_scores": [],
            "expected_scores": [],
            "target_distance": [],
            "topic_difficulty_coverage": [],
        }
        for name in (
            "personalized",
            "heuristic",
            "uniform_random",
            "fixed_sequence",
            "bank_order_fixed",
            "difficulty_only",
            "role_only",
            "no_weak_topic",
            "no_role_category",
        )
    }
    policy_names = tuple(policy_results)

    for candidate_index in range(candidates):
        candidate_rng = random.Random(root.randrange(2**63))
        expected, bank, training = _make_candidate(candidate_rng, episodes, scenario)
        candidate_prediction_errors: dict[str, list[float]] = defaultdict(list)

        test_scores = {
            cell: [
                round(_clamp(candidate_rng.gauss(mean, 18.0), 0.0, 100.0))
                for _ in range(5)
            ]
            for cell, mean in expected.items()
        }
        question_observed_scores = {}
        for question in bank:
            cell = (question["topic"], question["difficulty"])
            question_seed = int.from_bytes(
                hashlib.sha256(
                    f"{seed}:{candidate_index}:{question['id']}".encode("utf-8")
                ).digest()[:8],
                "big",
            )
            question_rng = random.Random(question_seed)
            question_observed_scores[question["id"]] = round(
                _clamp(
                    question_rng.gauss(expected[cell], 18.0),
                    0.0,
                    100.0,
                )
            )
        for topic, difficulty in expected:
            observations = test_scores[(topic, difficulty)]
            for baseline in (
                "candidate_global",
                "topic_mean",
                "personalized",
                "population_prior",
            ):
                if baseline == "population_prior":
                    prediction = TARGET_SCORE
                else:
                    prediction = _score_prediction(
                        training, topic, difficulty, baseline
                    )
                for score in observations:
                    candidate_prediction_errors[baseline].append(
                        (prediction - score) ** 2
                    )
        for baseline, errors in candidate_prediction_errors.items():
            prediction_errors[baseline].append(statistics.fmean(errors))

        for policy_index, policy in enumerate(policy_names):
            policy_rng = random.Random(
                seed + candidate_index * len(policy_names) * episodes
                + policy_index * episodes
            )
            history = list(training) if policy == "personalized" else []
            episode_history: list[dict[str, Any]] = []
            used_ids: set[str] = set()
            observed_scores = []
            expected_selected_scores = []
            selected_cells: set[tuple[str, str]] = set()

            for _ in range(episodes):
                question = _policy_question(
                    policy,
                    bank,
                    used_ids,
                    episode_history,
                    history,
                    "Experienced",
                    policy_rng,
                )
                used_ids.add(question["id"])
                cell = (question["topic"], question["difficulty"])
                expected_score = expected[cell]
                score = question_observed_scores[question["id"]]
                selected_cells.add(cell)
                expected_selected_scores.append(expected_score)
                observed_scores.append(score)
                observation = {
                    "topic": question["topic"],
                    "difficulty": question["difficulty"],
                    "score": score,
                }
                episode_history.append(observation)
                if policy == "personalized":
                    history.append(observation)

            metrics = policy_results[policy]
            metrics["observed_scores"].append(statistics.fmean(observed_scores))
            metrics["expected_scores"].append(
                statistics.fmean(expected_selected_scores)
            )
            metrics["target_distance"].append(
                statistics.fmean(
                    abs(score - TARGET_SCORE) for score in expected_selected_scores
                )
            )
            metrics["topic_difficulty_coverage"].append(
                len(selected_cells) / len(expected)
            )

    ci_rng = random.Random(seed + 1)
    prediction_metrics = {
        name: {
            "rmse": statistics.fmean(values) ** 0.5,
            "candidate_bootstrap_95pct_ci_for_rmse": [
                value**0.5
                for value in _bootstrap_interval(values, ci_rng)
            ],
        }
        for name, values in prediction_errors.items()
    }
    personalized_mse_by_candidate = prediction_errors["personalized"]
    paired_prediction_differences = {
        baseline: [
            learned - comparison
            for learned, comparison in zip(
                personalized_mse_by_candidate,
                prediction_errors[baseline],
            )
        ]
        for baseline in (
            "candidate_global",
            "topic_mean",
            "population_prior",
        )
    }
    paired_differences = {
        policy: {
            metric: [
                personalized_value - baseline_value
                for personalized_value, baseline_value in zip(
                    policy_results["personalized"][metric],
                    policy_results[policy][metric],
                )
            ]
            for metric in (
                "observed_scores",
                "expected_scores",
                "target_distance",
                "topic_difficulty_coverage",
            )
        }
        for policy in policy_names
        if policy != "personalized"
    }
    return {
        "benchmark": "synthetic_personalized_technical_question_selection",
        "scenario": scenario,
        "reproducibility": _reproducibility_metadata(),
        "seed": seed,
        "simulated_candidates": candidates,
        "questions_per_candidate": episodes,
        "warmup_answers_per_candidate": MIN_TRAIN_EXAMPLES,
        "simulation_design": {
            "topics": list(TOPICS),
            "difficulties": list(DIFFICULTIES),
            "candidate_ability": "Uniform(0.42, 0.78)",
            "topic_skill_effect": (
                f"Normal(0, {SCENARIOS[scenario]['topic_skill_sd']}) per topic"
            ),
            "difficulty_effect": SCENARIOS[scenario]["difficulty_effect"],
            "latent_mean_clipping": [0.12, 0.92],
            "answer_score_noise": "Normal(0, 18 score points), clipped to [0, 100]",
            "question_variants_per_topic_difficulty": episodes,
            "target_expected_score": TARGET_SCORE,
            "prediction_baselines": [
                "candidate global mean with prior mean 65 and strength 4",
                "topic mean shrunk toward candidate global mean with strength 4",
                "hierarchical Beta score estimator",
                "fixed population prior of 65",
            ],
            "selection_baselines": [
                "candidate-specific hierarchical score estimator",
                "current heuristic cold-start selector",
                "uniform random",
                "balanced fixed curriculum (round-robin topic/difficulty cells)",
                "question-bank-order fixed sequence",
                "difficulty-only heuristic",
                "role-category-only heuristic",
                "cold-start heuristic without weak-topic term",
                "cold-start heuristic without role-category term",
            ],
            "shared_question_outcomes_across_policies": True,
            "question_score_seed": "SHA-256(global seed, candidate index, question ID)",
        },
        "score_generation": (
            "Candidate-specific latent topic/difficulty means with Gaussian "
            "measurement noise (sd=18), clipped to [0,100]."
        ),
        "prediction_evaluation": {
            "held_out_responses_per_candidate_cell": 5,
            "metrics": prediction_metrics,
            "paired_mse_differences": {
                name: {
                    "personalized_minus_baseline_mean": statistics.fmean(values),
                    "candidate_bootstrap_95pct_ci": _bootstrap_interval(
                        values, ci_rng
                    ),
                }
                for name, values in paired_prediction_differences.items()
            },
            "note": (
                "Synthetic within-profile held-out score prediction; not evidence "
                "of performance on real candidates."
            ),
        },
        "policy_evaluation": {
            name: {
                metric: {
                    "mean": statistics.fmean(values),
                    "candidate_bootstrap_95pct_ci": _bootstrap_interval(
                        values, ci_rng
                    ),
                }
                for metric, values in metrics.items()
            }
            for name, metrics in policy_results.items()
        },
        "paired_expected_score_differences": {
            name: {
                metric: {
                    "personalized_minus_baseline_mean": statistics.fmean(values),
                    "candidate_bootstrap_95pct_ci": _bootstrap_interval(
                        values, ci_rng
                    ),
                }
                for metric, values in metric_differences.items()
            }
            for name, metric_differences in paired_differences.items()
        },
        "limitations": [
            "All candidate profiles and response scores are synthetic.",
            "Synthetic score-generating assumptions are sensitivity scenarios, not validated candidate models.",
            "The matched_additive scenario shares structure with the estimator and may favor it.",
            "Policy comparisons use shared per-question synthetic scores to reduce outcome-noise variance.",
            "This experiment does not validate the answer evaluator or generated questions.",
            "Results do not establish candidate learning, hiring validity, or fairness.",
        ],
    }


def evaluate_scenario_suite(
    candidates: int = 200,
    episodes: int = 30,
    seed: int = 2026,
) -> dict[str, Any]:
    return {
        "benchmark": "synthetic_personalized_selector_sensitivity_suite",
        "seed": seed,
        "reproducibility": _reproducibility_metadata(),
        "simulated_candidates_per_scenario": candidates,
        "questions_per_candidate": episodes,
        "scenarios": {
            scenario: evaluate(
                candidates=candidates,
                episodes=episodes,
                seed=seed + index,
                scenario=scenario,
            )
            for index, scenario in enumerate(SCENARIOS)
        },
        "interpretation": (
            "Compare direction and magnitude across explicit synthetic data "
            "generating assumptions. These results are not human-subject evidence."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate personalized selection in a reproducible synthetic simulation."
    )
    parser.add_argument("--candidates", type=int, default=200)
    parser.add_argument("--episodes", type=int, default=30)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument(
        "--scenario",
        choices=tuple(SCENARIOS),
        default="matched_additive",
        help="Synthetic score-generating assumption to evaluate.",
    )
    parser.add_argument(
        "--scenario-suite",
        action="store_true",
        help="Run the full assumption-sensitivity suite.",
    )
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()
    if args.scenario_suite:
        report = evaluate_scenario_suite(args.candidates, args.episodes, args.seed)
    else:
        report = evaluate(
            args.candidates, args.episodes, args.seed, scenario=args.scenario
        )
    rendered = json.dumps(report, indent=2)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
