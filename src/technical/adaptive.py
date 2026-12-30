from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass
from typing import Any


MIN_PERSONALIZED_TRAINING_EXAMPLES = 8
_DIFFICULTY_VALUES = {"easy": -1.0, "medium": 0.0, "hard": 1.0}


@dataclass(frozen=True)
class CandidatePerformanceModel:
    topics: tuple[str, ...]
    coefficients: tuple[float, ...]
    training_examples: int

    def predict_success_probability(self, topic: str, difficulty: str) -> float:
        normalized_topic = topic.strip().casefold()
        difficulty_value = _DIFFICULTY_VALUES.get(difficulty.casefold(), 0.0)
        prediction = self.coefficients[0] + self.coefficients[1] * difficulty_value
        if normalized_topic in self.topics:
            topic_index = self.topics.index(normalized_topic)
            prediction += self.coefficients[topic_index + 2]
        if prediction >= 0:
            return 1.0 / (1.0 + math.exp(-min(prediction, 30.0)))
        exp_prediction = math.exp(max(prediction, -30.0))
        return exp_prediction / (1.0 + exp_prediction)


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
        and 0 <= example["score"] <= 100
    ]
    labels = [int(example["score"] >= 60) for example in valid_examples]
    if (
        len(valid_examples) < MIN_PERSONALIZED_TRAINING_EXAMPLES
        or len(set(labels)) < 2
    ):
        return None

    topics = tuple(sorted({example["topic"].strip().casefold() for example in valid_examples}))
    coefficients = [0.0] * (2 + len(topics))
    samples = [
        (
            example["topic"].strip().casefold(),
            _DIFFICULTY_VALUES[example["difficulty"].casefold()],
            label,
        )
        for example, label in zip(valid_examples, labels)
    ]

    for _ in range(300):
        gradients = [0.0] * len(coefficients)
        for topic, difficulty_value, label in samples:
            topic_index = topics.index(topic)
            features = [1.0, difficulty_value] + [
                float(index == topic_index) for index in range(len(topics))
            ]
            prediction = sum(
                coefficient * feature
                for coefficient, feature in zip(coefficients, features)
            )
            if prediction >= 0:
                probability = 1.0 / (1.0 + math.exp(-min(prediction, 30.0)))
            else:
                exp_prediction = math.exp(max(prediction, -30.0))
                probability = exp_prediction / (1.0 + exp_prediction)
            for index, feature in enumerate(features):
                gradients[index] += (probability - label) * feature / len(samples)

        for index in range(1, len(coefficients)):
            gradients[index] += 0.05 * coefficients[index]
        for index, gradient in enumerate(gradients):
            coefficients[index] -= 0.2 * gradient

    return CandidatePerformanceModel(
        topics=topics,
        coefficients=tuple(coefficients),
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
            topic_count = topic_counts[question["topic"].strip().casefold()]
            value = 1.0 - abs(probability - 0.65)
            value += 0.1 / math.sqrt(1 + topic_count)
            if question["category"].lower() in relevant_categories:
                value += 0.05
            return value + generator.random() * 0.01

        available.sort(key=personalized_score, reverse=True)
        top = available[: min(5, len(available))]
        selected = dict(generator.choice(top))
        selected["_adaptation_method"] = "Candidate-specific logistic regression"
        return selected

    desired_difficulty = target_difficulty(history, experience_level)
    underperforming_topics = weak_topics(history)

    def score(question: dict[str, Any]) -> float:
        value = 0.0
        if question["difficulty"] == desired_difficulty:
            value += 5
        if question["topic"] in underperforming_topics:
            value += 4
        if question["category"].lower() in relevant_categories:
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