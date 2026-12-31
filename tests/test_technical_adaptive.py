from __future__ import annotations

import random

import pytest

from scripts.evaluate_personalized_selector import (
    DIFFICULTIES,
    TOPICS,
    evaluate as evaluate_personalized,
    evaluate_scenario_suite,
    _policy_question,
)
from scripts.evaluate_technical_selector import evaluate
from src.technical.adaptive import (
    fit_candidate_performance_model,
    preferred_categories,
    select_next_technical_question,
    target_difficulty,
    weak_topics,
)


def test_target_difficulty_uses_experience_for_initial_question():
    assert target_difficulty([], "Fresher") == "Medium"
    assert target_difficulty([], "Experienced") == "Hard"


def test_target_difficulty_adjusts_and_clamps_after_answer():
    assert target_difficulty([{"score": 90, "difficulty": "Medium"}], "Fresher") == "Hard"
    assert target_difficulty([{"score": 20, "difficulty": "Medium"}], "Fresher") == "Easy"
    assert target_difficulty([{"score": 100, "difficulty": "Hard"}], "Fresher") == "Hard"
    assert target_difficulty([{"score": 0, "difficulty": "Easy"}], "Fresher") == "Easy"


def test_role_categories_are_selected_case_insensitively():
    assert "sql" in preferred_categories("Data Analyst")
    assert "dsa" in preferred_categories("MACHINE LEARNING ENGINEER")
    assert preferred_categories("Product Manager") == set()


def test_weak_topics_use_mean_score_and_ignore_empty_topics():
    history = [
        {"topic": "SQL", "score": 40},
        {"topic": "SQL", "score": 80},
        {"topic": "Python", "score": 70},
        {"topic": "", "score": 0},
    ]
    assert weak_topics(history) == set()
    assert weak_topics(history + [{"topic": "SQL", "score": 20}]) == {"SQL"}


def test_selector_is_seeded_and_excludes_used_questions():
    bank = [
        {"id": "q1", "topic": "SQL", "category": "SQL", "difficulty": "Hard"},
        {"id": "q2", "topic": "Python", "category": "Python", "difficulty": "Easy"},
    ]
    history = [{"topic": "SQL", "difficulty": "Medium", "score": 90}]
    first = select_next_technical_question(
        bank, set(), history, "Data Analyst", "Fresher", rng=random.Random(3)
    )
    repeated = select_next_technical_question(
        bank, set(), history, "Data Analyst", "Fresher", rng=random.Random(3)
    )
    assert first == repeated
    assert select_next_technical_question(
        bank, {"q1", "q2"}, history, "Data Analyst", "Fresher", rng=random.Random(3)
    ) is None


def test_candidate_model_learns_different_scores_by_topic_and_difficulty():
    examples = []
    examples.extend(
        {"topic": "SQL", "difficulty": "Easy", "score": score}
        for score in [90] * 18 + [20] * 6
    )
    examples.extend(
        {"topic": "SQL", "difficulty": "Hard", "score": score}
        for score in [90] * 6 + [20] * 18
    )
    examples.extend(
        {"topic": "Python", "difficulty": difficulty, "score": score}
        for difficulty in ("Easy", "Medium", "Hard")
        for score in [90, 20, 90, 20]
    )
    model = fit_candidate_performance_model(examples)

    assert model is not None
    assert model.training_examples == len(examples)
    assert (
        model.predict_success_probability("SQL", "Easy")
        > model.predict_success_probability("SQL", "Hard")
    )


def test_candidate_model_uses_fractional_scores_and_shrinks_sparse_cells():
    sparse = [
        {"topic": "SQL", "difficulty": "Easy", "score": 100}
        for _ in range(5)
    ]
    model = fit_candidate_performance_model(sparse)
    assert model is not None
    sparse_prediction = model.predict_success_probability("SQL", "Easy")
    sparse_uncertainty = model.predict_uncertainty("SQL", "Easy")
    assert 0.65 < sparse_prediction < 1.0

    dense = sparse * 20
    dense_model = fit_candidate_performance_model(dense)
    assert dense_model is not None
    assert dense_model.predict_success_probability("SQL", "Easy") > sparse_prediction
    assert dense_model.predict_uncertainty("SQL", "Easy") < sparse_uncertainty


def test_candidate_model_is_robust_to_invalid_scores_and_normalizes_cells():
    model = fit_candidate_performance_model(
        [
            {"topic": " SQL ", "difficulty": "easy", "score": 80},
            {"topic": "SQL", "difficulty": "Easy", "score": 40},
            {"topic": "SQL", "difficulty": "Easy", "score": 100},
            {"topic": "SQL", "difficulty": "Easy", "score": 70},
            {"topic": "SQL", "difficulty": "Easy", "score": 60},
            {"topic": "SQL", "difficulty": "Easy", "score": -1},
            {"topic": "SQL", "difficulty": "Easy", "score": True},
            {"topic": "", "difficulty": "Easy", "score": 90},
        ]
    )
    assert model is not None
    assert model.training_examples == 5
    assert (
        model.predict_success_probability("sql", "EASY")
        == model.predict_success_probability(" SQL ", "easy")
    )


def test_candidate_model_requires_five_valid_opted_in_scores():
    examples = [
        {"topic": "SQL", "difficulty": "Medium", "score": 90}
        for _ in range(4)
    ]
    assert fit_candidate_performance_model(examples) is None

    examples.append({"topic": "SQL", "difficulty": "Medium", "score": 80})
    assert fit_candidate_performance_model(examples) is not None


def test_selector_uses_candidate_model_only_after_enough_history():
    examples = [
        {"topic": "SQL", "difficulty": "Easy", "score": score}
        for score in [90] * 12 + [20] * 3
    ] + [
        {"topic": "SQL", "difficulty": "Hard", "score": score}
        for score in [90] * 3 + [20] * 12
    ]
    bank = [
        {"id": "sql-easy", "topic": "SQL", "category": "SQL", "difficulty": "Easy"},
        {"id": "sql-hard", "topic": "SQL", "category": "SQL", "difficulty": "Hard"},
    ]

    personalized = select_next_technical_question(
        bank,
        set(),
        [],
        "Software Engineer",
        "Fresher",
        rng=random.Random(3),
        performance_history=examples,
    )
    cold_start = select_next_technical_question(
        bank,
        set(),
        [],
        "Software Engineer",
        "Fresher",
        rng=random.Random(3),
    )

    assert personalized is not None
    assert personalized["_adaptation_method"].startswith(
        "Candidate-specific Bayesian performance model (30 opted-in LLM-scored answers)"
    )
    assert personalized["id"] == "sql-easy"
    assert cold_start is not None
    assert cold_start["_adaptation_method"] == "Heuristic cold-start policy"
def test_heuristic_component_ablation_preserves_difficulty_only_choice():
    bank = [
        {"id": "medium", "topic": "Cloud", "category": "Cloud", "difficulty": "Medium"},
        {"id": "easy", "topic": "SQL", "category": "SQL", "difficulty": "Easy"},
    ]
    selected = select_next_technical_question(
        bank,
        set(),
        [],
        "Data Analyst",
        "Fresher",
        rng=random.Random(2),
        heuristic_components=frozenset({"difficulty"}),
    )
    assert selected is not None
    assert selected["id"] == "medium"

    with pytest.raises(ValueError, match="unsupported component"):
        select_next_technical_question(
            bank,
            set(),
            [],
            "Data Analyst",
            "Fresher",
            rng=random.Random(2),
            heuristic_components=frozenset({"unknown"}),
        )


def test_fixed_sequence_is_balanced_across_topic_difficulty_cells():
    bank = [
        {
            "id": f"{topic}-{difficulty}-{variant}",
            "topic": topic,
            "category": topic,
            "difficulty": difficulty,
        }
        for topic in TOPICS
        for difficulty in DIFFICULTIES
        for variant in range(3)
    ]
    used_ids = set()
    selected_cells = []
    for _ in range(36):
        question = _policy_question(
            "fixed_sequence",
            bank,
            used_ids,
            [],
            [],
            "Experienced",
            random.Random(1),
        )
        used_ids.add(question["id"])
        selected_cells.append((question["topic"], question["difficulty"]))

    assert len(selected_cells) == 3 * len(TOPICS) * len(DIFFICULTIES)
    assert len(set(selected_cells[:12])) == len(TOPICS) * len(DIFFICULTIES)
    assert len(used_ids) == len(selected_cells)


def test_offline_evaluation_is_reproducible_and_reports_bounded_rates():
    first = evaluate(trials=30, seed=7)
    second = evaluate(trials=30, seed=7)
    assert first == second
    assert first["question_bank"]["count"] > 0
    assert len(first["question_bank"]["sha256"]) == 64
    for metrics in first["metrics"].values():
        assert 0.0 <= metrics["target_difficulty_rate"] <= 1.0
        assert 0.0 <= metrics["weak_topic_rate"] <= 1.0
        assert 0.0 <= metrics["role_category_rate"] <= 1.0
        assert 1 <= metrics["unique_questions"] <= 30


def test_personalized_simulation_is_seeded_and_reports_paired_uncertainty():
    first = evaluate_personalized(candidates=12, episodes=8, seed=17)
    second = evaluate_personalized(candidates=12, episodes=8, seed=17)
    assert first == second
    assert first["simulated_candidates"] == 12
    assert first["reproducibility"]["python_version"]
    assert all(
        len(digest) == 64
        for digest in first["reproducibility"]["source_sha256"].values()
    )
    assert set(first["policy_evaluation"]) == {
        "personalized",
        "heuristic",
        "uniform_random",
        "fixed_sequence",
        "bank_order_fixed",
        "difficulty_only",
        "role_only",
        "no_weak_topic",
        "no_role_category",
    }
    for policy in first["policy_evaluation"].values():
        for result in policy.values():
            assert 0.0 <= result["mean"] <= 100.0
            lower, upper = result["candidate_bootstrap_95pct_ci"]
            assert lower <= upper
    for result in first["prediction_evaluation"]["metrics"].values():
        assert result["rmse"] >= 0.0
    assert len(first["paired_expected_score_differences"]) == 8
    for comparison in first["paired_expected_score_differences"].values():
        assert set(comparison) == {
            "observed_scores",
            "expected_scores",
            "target_distance",
            "topic_difficulty_coverage",
        }


def test_personalized_simulation_exposes_reproducible_assumption_sensitivity():
    first = evaluate_scenario_suite(candidates=8, episodes=6, seed=31)
    second = evaluate_scenario_suite(candidates=8, episodes=6, seed=31)
    assert first == second
    assert set(first["scenarios"]) == {
        "matched_additive",
        "topic_dominant",
        "difficulty_dominant",
        "inverted_difficulty",
        "homogeneous",
    }
    for scenario in first["scenarios"].values():
        assert scenario["simulated_candidates"] == 8
        assert set(scenario["policy_evaluation"]) == {
            "personalized",
            "heuristic",
            "uniform_random",
            "fixed_sequence",
            "bank_order_fixed",
            "bank_order_fixed",
            "difficulty_only",
            "role_only",
            "no_weak_topic",
            "no_role_category",
        }
