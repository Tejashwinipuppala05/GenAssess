from __future__ import annotations

import sqlite3

from fastapi.testclient import TestClient

from auth_api import app
from src.auth.database import initialize_database
from src.auth.routes import COOKIE_NAME
from src.models import Question
from src.question_generator import QuestionGenerator

ORIGIN = "http://localhost:3000"
ORIGIN_HEADERS = {"Origin": ORIGIN}
TEST_REVIEWER_EMAIL = "reviewer@example.com"


def _configure_app(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-at-least-32-bytes-long")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "research.sqlite3"))
    monkeypatch.setenv("FRONTEND_ORIGIN", ORIGIN)
    monkeypatch.setenv("COOKIE_SECURE", "false")


def _configure_approved_study(monkeypatch):
    monkeypatch.setenv("RESEARCH_DATA_COLLECTION_ENABLED", "true")
    monkeypatch.setenv("RESEARCH_APPROVAL_REFERENCE", "TEST-APPROVAL-001")
    monkeypatch.setenv("RESEARCH_CONSENT_VERSION", "consent-v1")
    monkeypatch.setenv("RESEARCH_PROTOCOL_VERSION", "protocol-v1")
    monkeypatch.setenv("RESEARCH_RUBRIC_VERSION", "rubric-v1")
    monkeypatch.setenv("RESEARCH_RETENTION_STATEMENT", "Retained for the approved study period.")
    monkeypatch.setenv(
        "RESEARCH_CONSENT_TEXT",
        "Approved study information, risks, contacts, and withdrawal terms.",
    )
    monkeypatch.setenv("RESEARCH_REVIEWER_EMAILS", TEST_REVIEWER_EMAIL)
    monkeypatch.setenv("RESEARCH_REVIEWER_HASH_SALT", "test-reviewer-hash-salt-long-enough")


def _register_and_login(client: TestClient, email: str, role: str = "CANDIDATE"):
    account = {
        "name": "Research Test User",
        "email": email,
        "password": "correct horse battery staple",
        "role": role,
    }
    registered = client.post("/auth/register", json=account, headers=ORIGIN_HEADERS)
    assert registered.status_code == 201, registered.text
    logged_in = client.post("/auth/login", json=account, headers=ORIGIN_HEADERS)
    assert logged_in.status_code == 200, logged_in.text
    assert client.cookies.get(COOKIE_NAME)


def test_research_collection_is_disabled_by_default(monkeypatch, tmp_path):
    _configure_app(monkeypatch, tmp_path)
    monkeypatch.delenv("RESEARCH_DATA_COLLECTION_ENABLED", raising=False)
    with TestClient(app) as client:
        _register_and_login(client, "candidate@example.com")
        study = client.get("/candidate/research/study-status")
        refused = client.post(
            "/candidate/practice/technical/sessions",
            json={
                "targetRole": "Software Engineer",
                "experienceLevel": "Fresher",
                "topic": "SQL",
                "researchConsent": True,
                "researchConsentVersion": "consent-v1",
            },
        )

    assert study.status_code == 200
    assert study.json()["enabled"] is False
    assert study.json()["consent_version"] is None
    assert refused.status_code == 503


def test_consent_versioned_session_review_and_withdrawal(monkeypatch, tmp_path):
    _configure_app(monkeypatch, tmp_path)
    _configure_approved_study(monkeypatch)
    monkeypatch.setattr(
        QuestionGenerator,
        "generate_with_model",
        lambda self, role, topic, difficulty, job_description, used_prompts: Question(
            prompt="How would you diagnose a slow SQL query?",
            topic=topic,
            difficulty=difficulty,
            key_concepts=["query plan", "indexes", "cardinality"],
            ideal_answer="Inspect the query plan, indexes, and row estimates.",
            source="LLM-generated",
        ),
    )

    with TestClient(app) as candidate_client:
        _register_and_login(candidate_client, "candidate@example.com")
        created = candidate_client.post(
            "/candidate/practice/technical/sessions",
            json={
                "targetRole": "Data Analyst",
                "experienceLevel": "Fresher",
                "topic": "SQL",
                "totalQuestions": 1,
                "researchConsent": True,
                "researchConsentVersion": "consent-v1",
            },
        )
        assert created.status_code == 200, created.text
        session_id = created.json()["id"]

        with TestClient(app) as reviewer_client:
            _register_and_login(
                reviewer_client, TEST_REVIEWER_EMAIL, role="RECRUITER"
            )
            queue = reviewer_client.get("/research-review/questions")
            assert queue.status_code == 200, queue.text
            assert len(queue.json()) == 1
            item = queue.json()[0]
            assert item["question"] == "How would you diagnose a slow SQL query?"
            assert item["rubric_version"] == "rubric-v1"
            assert "review_id" in item
            assert "session_id" not in item
            assert "candidate@example.com" not in str(item)

            rating = {
                "rubricVersion": "rubric-v1",
                "technicalCorrectness": 5,
                "clarity": 4,
                "answerability": 4,
                "difficultyAlignment": 4,
                "roleRelevance": 5,
                "biasOrSafetyConcern": False,
            }
            saved = reviewer_client.post(
                f"/research-review/questions/{item['review_id']}/ratings",
                json=rating,
                headers=ORIGIN_HEADERS,
            )
            duplicate = reviewer_client.post(
                f"/research-review/questions/{item['review_id']}/ratings",
                json=rating,
                headers=ORIGIN_HEADERS,
            )
            assert saved.status_code == 200, saved.text
            assert duplicate.status_code == 409
            assert reviewer_client.get("/research-review/questions").json() == []

        withdrawn = candidate_client.post(
            "/candidate/research/withdraw", headers=ORIGIN_HEADERS
        )
        assert withdrawn.status_code == 200, withdrawn.text
        assert withdrawn.json()["withdrawnSessions"] == 1

    database = sqlite3.connect(tmp_path / "research.sqlite3")
    session = database.execute(
        """
        SELECT research_consent, research_consent_version, research_withdrawn_at
        FROM technical_interview_sessions WHERE id = ?
        """,
        (session_id,),
    ).fetchone()
    rating_count = database.execute(
        "SELECT COUNT(*) FROM research_question_ratings"
    ).fetchone()[0]
    database.close()
    assert session[0] == 0
    assert session[1] == "consent-v1"
    assert session[2] is not None
    assert rating_count == 0


def test_research_consent_rejects_stale_version(monkeypatch, tmp_path):
    _configure_app(monkeypatch, tmp_path)
    _configure_approved_study(monkeypatch)
    with TestClient(app) as client:
        _register_and_login(client, "candidate@example.com")
        response = client.post(
            "/candidate/practice/technical/sessions",
            json={
                "targetRole": "Software Engineer",
                "experienceLevel": "Fresher",
                "topic": "SQL",
                "researchConsent": True,
                "researchConsentVersion": "old-version",
            },
        )
    assert response.status_code == 409


def test_non_allowlisted_reviewer_is_denied(monkeypatch, tmp_path):
    _configure_app(monkeypatch, tmp_path)
    _configure_approved_study(monkeypatch)
    with TestClient(app) as client:
        _register_and_login(client, "not-a-reviewer@example.com", role="RECRUITER")
        response = client.get("/research-review/questions")
    assert response.status_code == 403


def test_existing_database_migration_adds_research_consent_disabled(monkeypatch, tmp_path):
    database_path = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(database_path)
    connection.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT,
            role TEXT NOT NULL, password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE technical_interview_sessions (
            id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, target_role TEXT NOT NULL,
            experience_level TEXT NOT NULL, topic TEXT NOT NULL, status TEXT NOT NULL,
            total_questions INTEGER NOT NULL, current_index INTEGER NOT NULL DEFAULT 0,
            started_at INTEGER NOT NULL, completed_at INTEGER,
            personalized_learning INTEGER NOT NULL DEFAULT 0,
            personalized_learning_consent_at INTEGER
        );
        CREATE TABLE technical_session_questions (
            session_id TEXT NOT NULL, question_id TEXT NOT NULL,
            position INTEGER NOT NULL, difficulty TEXT NOT NULL,
            PRIMARY KEY (session_id, question_id)
        );
        INSERT INTO technical_interview_sessions
            (id, user_id, target_role, experience_level, topic, status, total_questions, started_at)
        VALUES ('legacy-session', 7, 'Engineer', 'Fresher', 'SQL', 'COMPLETED', 1, 123);
        """
    )
    connection.commit()
    connection.close()
    monkeypatch.setenv("DATABASE_PATH", str(database_path))

    initialize_database()

    connection = sqlite3.connect(database_path)
    columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(technical_interview_sessions)"
        )
    }
    session = connection.execute(
        """
        SELECT research_consent, research_consent_version, research_consent_at,
               research_withdrawn_at
        FROM technical_interview_sessions WHERE id = 'legacy-session'
        """
    ).fetchone()
    ratings_table = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'research_question_ratings'"
    ).fetchone()
    connection.close()

    assert {
        "research_consent",
        "research_consent_version",
        "research_consent_at",
        "research_withdrawn_at",
    }.issubset(columns)
    assert session == (0, None, None, None)
    assert ratings_table is not None
