from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass
from typing import Any


MIN_PERSONALIZED_TRAINING_EXAMPLES = 5
_DIFFICULTY_VALUES = {"easy": -1.0, "medium": 0.0, "hard": 1.0}
_BASE_PRIOR_ALPHA = 2.6
_BASE_PRIOR_BETA = 1.4
_LOCAL_PRIOR_STRENGTH = 4.0
_TARGET_SUCCESS_PROBABILITY = 0.65


@dataclass(frozen=True)
class CandidatePerformanceModel:
    cell_successes: dict[tuple[str, str], float]
    cell_counts: dict[tuple[str, str], int]
    topic_successes: dict[str, float]
    topic_counts: dict[str, int]
    difficulty_successes: dict[str, float]
    difficulty_counts: dict[str, int]
    total_successes: float
    training_examples: int

    def predict_success_probability(self, topic: str, difficulty: str) -> float:
        alpha, beta = self._posterior_parameters(topic, difficulty)
        return alpha / (alpha + beta)

    def predict_uncertainty(self, topic: str, difficulty: str) -> float:
        alpha, beta = self._posterior_parameters(topic, difficulty)
        total = alpha + beta
        return math.sqrt(alpha * beta / (total * total * (total + 1)))

    def _posterior_parameters(self, topic: str, difficulty: str) -> tuple[float, float]:
        cell = (topic.strip().casefold(), difficulty.strip().casefold())
        cell_count = self.cell_counts.get(cell, 0)
        cell_successes = self.cell_successes.get(cell, 0.0)
        other_count = self.training_examples - cell_count
        other_successes = self.total_successes - cell_successes
        global_alpha = _BASE_PRIOR_ALPHA + other_successes
        global_beta = _BASE_PRIOR_BETA + other_count - other_successes
        global_mean = global_alpha / (global_alpha + global_beta)

        topic_count = self.topic_counts.get(cell[0], 0) - cell_count
        topic_successes = self.topic_successes.get(cell[0], 0.0) - cell_successes
        topic_mean = (
            global_mean * _LOCAL_PRIOR_STRENGTH + topic_successes
        ) / (_LOCAL_PRIOR_STRENGTH + topic_count)

        difficulty_count = self.difficulty_counts.get(cell[1], 0) - cell_count
        difficulty_successes = (
            self.difficulty_successes.get(cell[1], 0.0) - cell_successes
        )
        difficulty_mean = (
            global_mean * _LOCAL_PRIOR_STRENGTH + difficulty_successes
        ) / (_LOCAL_PRIOR_STRENGTH + difficulty_count)

        cell_prior_mean = max(
            0.05, min(0.95, topic_mean + difficulty_mean - global_mean)
        )
        alpha = cell_prior_mean * _LOCAL_PRIOR_STRENGTH + cell_successes
        beta = (
            (1 - cell_prior_mean) * _LOCAL_PRIOR_STRENGTH
            + cell_count
            - cell_successes
        )
        return alpha, beta


def fit_candidate_performance_model(
    examples: list[dict[str, Any]],
) -> CandidatePerformanceModel | None:
    valid_examples = [
        example
        for example in examples
        if isinstance(example.get("topic"), str)
        and example["topic"].strip()
        and isinstance(example.get("difficulty"), str)
        and example.get("difficulty", "").casefold() in _DIFFICULTY_VALUES
        and isinstance(example.get("score"), (int, float))
        and not isinstance(example.get("score"), bool)
        and 0 <= example["score"] <= 100
    ]
    if len(valid_examples) < MIN_PERSONALIZED_TRAINING_EXAMPLES:
        return None

    cell_successes: dict[tuple[str, str], float] = {}
    cell_counts: Counter[tuple[str, str]] = Counter()
    topic_successes: dict[str, float] = {}
    topic_counts: Counter[str] = Counter()
    difficulty_successes: dict[str, float] = {}
    difficulty_counts: Counter[str] = Counter()
    total_successes = 0.0
    for example in valid_examples:
        cell = (
            example["topic"].strip().casefold(),
            example["difficulty"].strip().casefold(),
        )
        fractional_score = example["score"] / 100
        cell_successes[cell] = cell_successes.get(cell, 0.0) + fractional_score
        cell_counts[cell] += 1
        topic_successes[cell[0]] = (
            topic_successes.get(cell[0], 0.0) + fractional_score
        )
        topic_counts[cell[0]] += 1
        difficulty_successes[cell[1]] = (
            difficulty_successes.get(cell[1], 0.0) + fractional_score
        )
        difficulty_counts[cell[1]] += 1
        total_successes += fractional_score

    return CandidatePerformanceModel(
        cell_successes=cell_successes,
        cell_counts=dict(cell_counts),
        topic_successes=topic_successes,
        topic_counts=dict(topic_counts),
        difficulty_successes=difficulty_successes,
        difficulty_counts=dict(difficulty_counts),
        total_successes=total_successes,
        training_examples=len(valid_examples),
    )


def _difficulty_rank(difficulty: str) -> int:
    return {"Easy": 0, "Medium": 1, "Hard": 2}.get(difficulty, 1)


def _rank_to_difficulty(rank: int) -> str:
    rank = max(0, min(2, rank))
    return ("Easy", "Medium", "Hard")[rank]


def target_difficulty(history: list[dict[str, Any]], experience_level: str) -> str:
    if not history:
        return "Hard" if experience_level == "Experienced" else "Medium"

    last = history[-1]
    last_score = last.get("score", 0)
    last_rank = _difficulty_rank(last.get("difficulty", "Medium"))
    if last_score >= 80:
        last_rank += 1
    elif last_score <= 40:
        last_rank -= 1
    return _rank_to_difficulty(last_rank)


def preferred_categories(target_role: str) -> set[str]:
    role = target_role.lower()
    if "data" in role or "analytics" in role:
        return {"sql", "dbms", "dsa", "software engineering", "cloud"}
    if "ai" in role or "machine learning" in role:
        return {"dsa", "software engineering", "cloud"}
    return set()


def weak_topics(history: list[dict[str, Any]]) -> set[str]:
    topic_scores: dict[str, list[int]] = {}
    for item in history:
        topic_scores.setdefault(item.get("topic", ""), []).append(item.get("score", 0))
    return {
        topic
        for topic, scores in topic_scores.items()
        if topic and scores and sum(scores) / len(scores) < 60
    }


def select_next_technical_question(
    bank: list[dict[str, Any]],
    used_ids: set[str],
    history: list[dict[str, Any]],
    target_role: str,
    experience_level: str,
    rng: random.Random | None = None,
    performance_history: list[dict[str, Any]] | None = None,
    heuristic_components: frozenset[str] | None = None,
) -> dict[str, Any] | None:
    generator = rng or random.SystemRandom()
    available = [q for q in bank if q["id"] not in used_ids]
    if not available:
        return None

    learner = fit_candidate_performance_model(performance_history or [])
    relevant_categories = preferred_categories(target_role)
    if learner is not None:
        topic_counts = Counter(
            item["topic"].strip().casefold()
            for item in performance_history or []
            if isinstance(item.get("topic"), str) and item["topic"].strip()
        )

        def personalized_score(question: dict[str, Any]) -> float:
            probability = learner.predict_success_probability(
                question["topic"], question["difficulty"]
            )
            uncertainty = learner.predict_uncertainty(
                question["topic"], question["difficulty"]
            )
            topic_count = topic_counts[question["topic"].strip().casefold()]
            value = 1.0 - abs(probability - _TARGET_SUCCESS_PROBABILITY)
            value += 0.2 * uncertainty
            value += 0.1 / math.sqrt(1 + topic_count)
            if question["category"].lower() in relevant_categories:
                value += 0.05
            return value

        question_scores = [
            (personalized_score(question), question) for question in available
        ]
        best_score = max(score for score, _ in question_scores)
        best_questions = [
            question
            for score, question in question_scores
            if score >= best_score - 0.01
        ]
        selected = dict(generator.choice(best_questions))
        selected["_adaptation_method"] = (
            "Candidate-specific Bayesian performance model "
            f"({learner.training_examples} opted-in LLM-scored answers)"
        )
        return selected

    desired_difficulty = target_difficulty(history, experience_level)
    underperforming_topics = weak_topics(history)
    selected_components = (
        {"difficulty", "weak_topic", "role_category"}
        if heuristic_components is None
        else set(heuristic_components)
    )
    valid_components = {"difficulty", "weak_topic", "role_category"}
    if not selected_components.issubset(valid_components):
        raise ValueError("heuristic_components contains an unsupported component.")

    def score(question: dict[str, Any]) -> float:
        value = 0.0
        if (
            "difficulty" in selected_components
            and question["difficulty"] == desired_difficulty
        ):
            value += 5
        if (
            "weak_topic" in selected_components
            and question["topic"] in underperforming_topics
        ):
            value += 4
        if (
            "role_category" in selected_components
            and question["category"].lower() in relevant_categories
        ):
            value += 2
        # Slight randomness for variety.
        value += generator.random()
        return value

    available.sort(key=score, reverse=True)
    # Pick from top candidates to avoid always identical.
    top = available[: min(5, len(available))]
    selected = dict(generator.choice(top))
    selected["_adaptation_method"] = "Heuristic cold-start policy"
    return selected