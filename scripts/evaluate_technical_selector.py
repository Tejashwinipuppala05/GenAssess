from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any, Callable

from src.question_banks import TECHNICAL_QUESTIONS
from src.technical.adaptive import (
    preferred_categories,
    select_next_technical_question,
    target_difficulty,
    weak_topics,
)


def _scenario() -> tuple[list[dict[str, Any]], str, str]:
    categories = preferred_categories("Data Analyst")
    hard_topics = {
        question["topic"]
        for question in TECHNICAL_QUESTIONS
        if question["category"].lower() in categories and question["difficulty"] == "Hard"
    }
    weak_question = next(
        (
            question
            for question in TECHNICAL_QUESTIONS
            if question["category"].lower() in categories and question["topic"] in hard_topics
        ),
        None,
    )
    if weak_question is None:
        raise ValueError(
            "The technical bank has no Hard questions in the Data Analyst preferred categories."
        )

    recent_question = next(
        (question for question in TECHNICAL_QUESTIONS if question["topic"] != weak_question["topic"]),
        None,
    )
    if recent_question is None:
        raise ValueError("The technical bank needs at least two distinct topics for this evaluation.")

    history = [
        {"topic": weak_question["topic"], "difficulty": "Easy", "score": 30},
        {"topic": recent_question["topic"], "difficulty": "Medium", "score": 90},
    ]
    return history, "Data Analyst", "Experienced"


def _make_baseline(
    bank: list[dict[str, Any]],
    history: list[dict[str, Any]],
    experience: str,
    target_only: bool,
) -> Callable[[random.Random], dict[str, Any]]:
    target = target_difficulty(history, experience)
    pool = (
        [question for question in bank if question["difficulty"] == target]
        if target_only
        else bank
    )
    if not pool:
        raise ValueError(f"The technical bank has no {target} questions.")

    def select(generator: random.Random) -> dict[str, Any]:
        return generator.choice(pool)

    return select


def _make_adaptive_selector(
    bank: list[dict[str, Any]],
    history: list[dict[str, Any]],
    role: str,
    experience: str,
) -> Callable[[random.Random], dict[str, Any]]:
    def select(generator: random.Random) -> dict[str, Any]:
        question = select_next_technical_question(
            bank, set(), history, role, experience, rng=generator
        )
        if question is None:
            raise RuntimeError("The adaptive selector returned no question.")
        return question

    return select


def _metrics(
    selections: list[dict[str, Any]],
    history: list[dict[str, Any]],
    role: str,
    experience: str,
) -> dict[str, float | int]:
    categories = preferred_categories(role)
    topics = weak_topics(history)
    count = len(selections)
    return {
        "target_difficulty_rate": sum(
            question["difficulty"] == target_difficulty(history, experience)
            for question in selections
        ) / count,
        "weak_topic_rate": sum(question["topic"] in topics for question in selections) / count,
        "role_category_rate": sum(
            question["category"].lower() in categories for question in selections
        ) / count,
        "unique_questions": len({question["id"] for question in selections}),
        "unique_question_rate": len({question["id"] for question in selections}) / count,
    }


def evaluate(trials: int = 1000, seed: int = 2026) -> dict[str, Any]:
    if trials < 1:
        raise ValueError("trials must be at least 1.")

    bank = list(TECHNICAL_QUESTIONS)
    history, role, experience = _scenario()
    digest_input = json.dumps(bank, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    strategies: dict[str, Callable[[random.Random], dict[str, Any]]] = {
        "adaptive": _make_adaptive_selector(bank, history, role, experience),
        "uniform_random": _make_baseline(bank, history, experience, target_only=False),
        "target_difficulty_only": _make_baseline(
            bank, history, experience, target_only=True
        ),
    }

    results: dict[str, Any] = {}
    for strategy_index, (name, select) in enumerate(strategies.items()):
        selections: list[dict[str, Any]] = []
        for trial in range(trials):
            generator = random.Random(seed + strategy_index * trials + trial)
            question = select(generator)
            if question is None:
                raise RuntimeError(f"The {name} selector returned no question.")
            selections.append(question)
        results[name] = _metrics(selections, history, role, experience)

    return {
        "benchmark": "technical_selector_one_step_synthetic_scenario",
        "seed": seed,
        "trials_per_strategy": trials,
        "scenario": {
            "target_role": role,
            "experience_level": experience,
            "target_difficulty": target_difficulty(history, experience),
            "weak_topics": sorted(weak_topics(history)),
            "preferred_categories": sorted(preferred_categories(role)),
            "history": history,
        },
        "question_bank": {
            "count": len(bank),
            "sha256": hashlib.sha256(digest_input.encode("utf-8")).hexdigest(),
        },
        "metrics": results,
        "limitations": [
            "This is a one-step policy-alignment benchmark using a synthetic answer history.",
            "It does not measure candidate learning, assessment validity, fairness, or job performance.",
            "A question matching a preferred category or weak topic is not necessarily a higher-quality question.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the technical question selector offline.")
    parser.add_argument("--trials", type=int, default=1000, help="Independent seeded selections per strategy.")
    parser.add_argument("--seed", type=int, default=2026, help="Base random seed.")
    parser.add_argument("--json-out", type=Path, help="Optional path for writing the JSON report.")
    args = parser.parse_args()

    report = evaluate(trials=args.trials, seed=args.seed)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
