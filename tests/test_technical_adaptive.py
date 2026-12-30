from __future__ import annotations

import random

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


def test_candidate_model_learns_different_performance_by_topic_and_difficulty():
    examples = []
    examples.extend(
        {"topic": "SQL", "difficulty": "Easy", "score": score}
        for score in [90] * 18 + [20] * 2
    )
    examples.extend(
        {"topic": "SQL", "difficulty": "Hard", "score": score}
        for score in [90] * 3 + [20] * 17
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


def test_candidate_model_requires_enough_mixed_opted_in_outcomes():
    examples = [
        {"topic": "SQL", "difficulty": "Medium", "score": 90}
        for _ in range(8)
    ]
    assert fit_candidate_performance_model(examples) is None

    examples[-1]["score"] = 20
    assert fit_candidate_performance_model(examples[:7]) is None
    assert fit_candidate_performance_model(examples) is not None


def test_selector_uses_candidate_model_only_after_enough_history():
    examples = [
        {"topic": "SQL", "difficulty": "Easy", "score": score}
        for score in [90] * 12 + [20] * 2
    ] + [
        {"topic": "SQL", "difficulty": "Hard", "score": score}
        for score in [90] * 2 + [20] * 12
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
    assert personalized["_adaptation_method"] == "Candidate-specific logistic regression"
    assert cold_start is not None
    assert cold_start["_adaptation_method"] == "Heuristic cold-start policy"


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
