from __future__ import annotations

import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from auth_api import app
from src.auth.routes import COOKIE_NAME
from src.evaluator import AnswerEvaluator
from src.models import Question
from src.question_banks import TECHNICAL_QUESTIONS
from src.question_generator import QuestionGenerationError, QuestionGenerator
from src.technical.routes import (
    _candidate_performance_history,
    _generate_session_question,
)


def _model_response(content: str):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_model_generator_uses_configured_openai_compatible_client(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    monkeypatch.setenv("OPENAI_MODEL", "gemini-test-model")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.invalid/v1beta/openai/")
    payload = {
        "prompt": "How would you optimize a SQL query with a slow join?",
        "key_concepts": ["query plan", "join", "index"],
        "ideal_answer": "Inspect the query plan, indexes, cardinality estimates, and join strategy.",
    }
    client = Mock()
    client.chat.completions.create.return_value = _model_response(json.dumps(payload))

    with patch("openai.OpenAI", return_value=client) as openai_client:
        question = QuestionGenerator().generate_with_model(
            role="Data Analyst",
            topic="SQL",
            difficulty="Hard",
            job_description="",
            used_prompts=set(),
        )

    openai_client.assert_called_once_with(
        api_key="test-api-key",
        base_url="https://example.invalid/v1beta/openai/",
        timeout=30.0,
    )
    request = client.chat.completions.create.call_args.kwargs
    assert request["model"] == "gemini-test-model"
    assert question.prompt == payload["prompt"]
    assert question.key_concepts == payload["key_concepts"]
    assert question.source == "LLM-generated"
    assert "exclude_questions" in request["messages"][1]["content"]


@pytest.mark.parametrize(
    "payload",
    [
        {"prompt": "Too short", "key_concepts": ["one", "two", "three"], "ideal_answer": "A" * 25},
        {"prompt": "A valid prompt about SQL query performance?", "key_concepts": ["one", "two"], "ideal_answer": "A" * 25},
        {"prompt": "A valid prompt about SQL query performance?", "key_concepts": ["one", "two", "three"], "ideal_answer": ""},
    ],
)
def test_model_generator_rejects_malformed_or_incomplete_responses(monkeypatch, payload):
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    client = Mock()
    client.chat.completions.create.return_value = _model_response(json.dumps(payload))
    with patch("openai.OpenAI", return_value=client):
        with pytest.raises(QuestionGenerationError):
            QuestionGenerator().generate_with_model(
                "Data Analyst", "SQL", "Medium", "", set()
            )


def test_model_generator_rejects_repeated_question(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    payload = {
        "prompt": "How would you optimize a SQL query with a slow join?",
        "key_concepts": ["query plan", "join", "index"],
        "ideal_answer": "Inspect the plan, indexes, data distribution, and join strategy.",
    }
    client = Mock()
    client.chat.completions.create.return_value = _model_response(json.dumps(payload))
    with patch("openai.OpenAI", return_value=client):
        with pytest.raises(QuestionGenerationError, match="valid question"):
            QuestionGenerator().generate_with_model(
                "Data Analyst",
                "SQL",
                "Hard",
                "",
                {payload["prompt"]},
            )


def test_model_generator_requires_credentials(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    with pytest.raises(QuestionGenerationError, match="credentials"):
        QuestionGenerator().generate_with_model("Engineer", "Python", "Easy", "", set())


def test_adaptive_flow_uses_curated_bank_when_model_generation_fails(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")

    def fail_generation(self, role, topic, difficulty, job_description, used_prompts):
        raise QuestionGenerationError("Provider failed.")

    monkeypatch.setattr(QuestionGenerator, "generate_with_model", fail_generation)
    question = _generate_session_question(
        bank=TECHNICAL_QUESTIONS,
        used_ids=set(),
        history=[],
        target_role="Software Engineer",
        experience_level="Fresher",
        requested_topic="SQL",
        used_prompts=set(),
    )

    assert question is not None
    assert question["topic"].lower() == "sql"
    assert question["_generation_method"] == "Question bank fallback (model request failed)"
    assert question["source"]
    assert question["license"]


def test_candidate_performance_history_excludes_sessions_without_opt_in():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE technical_interview_sessions (
            id TEXT PRIMARY KEY, user_id INTEGER, personalized_learning INTEGER
        );
        CREATE TABLE technical_session_questions (
            session_id TEXT, question_id TEXT, question_json TEXT,
            PRIMARY KEY (session_id, question_id)
        );
        CREATE TABLE technical_session_answers (
            id INTEGER PRIMARY KEY, session_id TEXT, question_id TEXT,
            score INTEGER, answered_at INTEGER, method TEXT
        );
        """
    )
    for session_id, opted_in, score in (("opted-in", 1, 80), ("not-opted-in", 0, 20)):
        question_id = f"question-{session_id}"
        connection.execute(
            "INSERT INTO technical_interview_sessions VALUES (?, 42, ?)",
            (session_id, opted_in),
        )
        connection.execute(
            "INSERT INTO technical_session_questions VALUES (?, ?, ?)",
            (
                session_id,
                question_id,
                json.dumps(
                    {
                        "id": question_id,
                        "topic": "SQL",
                        "difficulty": "Medium",
                    }
                ),
            ),
        )
        connection.execute(
            """
            INSERT INTO technical_session_answers
                (session_id, question_id, score, answered_at, method)
            VALUES (?, ?, ?, 1, 'LLM evaluation')
            """,
            (session_id, question_id, score),
        )

    assert _candidate_performance_history(connection, 42) == [
        {"topic": "SQL", "difficulty": "Medium", "score": 80}
    ]
    connection.execute(
        "UPDATE technical_session_answers SET method = 'Multiple-choice' WHERE session_id = 'opted-in'"
    )
    assert _candidate_performance_history(connection, 42) == []
    connection.close()


def test_generated_questions_are_saved_and_used_across_session_requests(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-at-least-32-bytes-long")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "technical.sqlite3"))
    monkeypatch.setenv("FRONTEND_ORIGIN", "http://localhost:3000")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("OPENAI_API_KEY", "test-api-key")
    monkeypatch.setenv("OPENAI_MODEL", "gemini-test-model")

    def evaluate_locally(self, question, answer):
        return self._rule_based(question, answer)

    monkeypatch.setattr(AnswerEvaluator, "evaluate", evaluate_locally)
    generated_count = 0

    def generate_question(self, role, topic, difficulty, job_description, used_prompts):
        nonlocal generated_count
        generated_count += 1
        return Question(
            prompt=f"Explain SQL query planning approach number {generated_count}?",
            topic=topic,
            difficulty=difficulty,
            key_concepts=["query plan", "indexes", "cardinality"],
            ideal_answer="Inspect the plan, indexes, and row estimates before optimizing.",
            source="LLM-generated",
        )

    monkeypatch.setattr(QuestionGenerator, "generate_with_model", generate_question)
    with TestClient(app) as client:
        registered = client.post(
            "/auth/register",
            json={
                "name": "Generated Question Candidate",
                "email": "generated-questions@example.com",
                "password": "correct horse battery staple",
            },
            headers={"Origin": "http://localhost:3000"},
        )
        login = client.post(
            "/auth/login",
            json={
                "email": "generated-questions@example.com",
                "password": "correct horse battery staple",
            },
            headers={"Origin": "http://localhost:3000"},
        )
        assert registered.status_code == 201
        assert login.status_code == 200
        assert client.cookies.get(COOKIE_NAME)

        created = client.post(
            "/candidate/practice/technical/sessions",
            json={
                "targetRole": "Data Analyst",
                "experienceLevel": "Fresher",
                "topic": "SQL",
                "totalQuestions": 2,
                "personalizedLearning": True,
            },
        )
        assert created.status_code == 200, created.text
        session = created.json()
        first_question = session["question"]
        assert first_question["generationMethod"] == "LLM: gemini-test-model"
        assert first_question["adaptationMethod"] == "Heuristic cold-start policy"
        assert first_question["source"] == "LLM-generated (gemini-test-model)"
        assert "correct_answer" not in first_question
        database = sqlite3.connect(tmp_path / "technical.sqlite3")
        consent = database.execute(
            """
            SELECT personalized_learning, personalized_learning_consent_at
            FROM technical_interview_sessions WHERE id = ?
            """,
            (session["id"],),
        ).fetchone()
        database.close()
        assert consent[0] == 1
        assert consent[1] is not None

        reloaded = client.get(
            f"/candidate/practice/technical/sessions/{session['id']}"
        )
        assert reloaded.status_code == 200
        assert reloaded.json()["question"]["id"] == first_question["id"]
        assert reloaded.json()["question"]["question"] == first_question["question"]

        wrong_question = next(
            question
            for question in TECHNICAL_QUESTIONS
            if question["id"] != first_question["id"]
        )
        rejected = client.post(
            f"/candidate/practice/technical/sessions/{session['id']}/answers/{wrong_question['id']}",
            json={"answer": "not the question in this session"},
        )
        assert rejected.status_code == 409

        answer = client.post(
            f"/candidate/practice/technical/sessions/{session['id']}/answers/{first_question['id']}",
            json={"answer": "query plan indexes cardinality"},
        )
        assert answer.status_code == 200, answer.text
        second_question = answer.json()["nextQuestion"]
        assert second_question["id"] != first_question["id"]
        assert second_question["generationMethod"] == first_question["generationMethod"]
        assert generated_count == 2

        second_answer = client.post(
            f"/candidate/practice/technical/sessions/{session['id']}/answers/{second_question['id']}",
            json={"answer": "query plan indexes cardinality"},
        )
        assert second_answer.status_code == 200, second_answer.text
        submitted = client.post(
            f"/candidate/practice/technical/sessions/{session['id']}/submit"
        )
        assert submitted.status_code == 200, submitted.text
        result_questions = [item["question"] for item in submitted.json()["answers"]]
        assert result_questions == [
            first_question["question"],
            second_question["question"],
        ]
        assert all(item["generation_method"].startswith("LLM:") for item in submitted.json()["answers"])
