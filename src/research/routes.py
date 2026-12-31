from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from src.auth.authorization import require_role
from src.auth.database import get_database
from src.auth.models import User, UserRole
from src.auth.routes import get_current_user, require_frontend_origin

candidate_router = APIRouter(prefix="/candidate/research", tags=["research participation"])
reviewer_router = APIRouter(prefix="/research-review", tags=["expert question review"])


class ResearchStudyStatus(BaseModel):
    enabled: bool
    consent_version: str | None
    protocol_version: str | None
    rubric_version: str | None
    retention_statement: str | None
    consent_text: str | None


class QuestionReviewItem(BaseModel):
    review_id: str
    rubric_version: str
    question: str
    ideal_answer: str
    topic: str
    difficulty: str
    generation_method: str


class ExpertQuestionRating(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    rubric_version: str = Field(alias="rubricVersion", min_length=1, max_length=40)
    technical_correctness: int = Field(alias="technicalCorrectness", ge=1, le=5)
    clarity: int = Field(ge=1, le=5)
    answerability: int = Field(ge=1, le=5)
    difficulty_alignment: int = Field(alias="difficultyAlignment", ge=1, le=5)
    role_relevance: int = Field(alias="roleRelevance", ge=1, le=5)
    bias_or_safety_concern: bool = Field(alias="biasOrSafetyConcern")
    reviewer_comment: str | None = Field(
        default=None, alias="reviewerComment", max_length=1000
    )


class SavedRating(BaseModel):
    status: str


def research_study_config() -> ResearchStudyStatus:
    enabled = os.getenv("RESEARCH_DATA_COLLECTION_ENABLED", "").casefold() == "true"
    consent_version = os.getenv("RESEARCH_CONSENT_VERSION", "").strip()
    protocol_version = os.getenv("RESEARCH_PROTOCOL_VERSION", "").strip()
    rubric_version = os.getenv("RESEARCH_RUBRIC_VERSION", "").strip()
    retention_statement = os.getenv("RESEARCH_RETENTION_STATEMENT", "").strip()
    consent_text = os.getenv("RESEARCH_CONSENT_TEXT", "").strip()
    approval_reference = os.getenv("RESEARCH_APPROVAL_REFERENCE", "").strip()
    reviewer_emails = os.getenv("RESEARCH_REVIEWER_EMAILS", "").strip()
    reviewer_hash_salt = os.getenv("RESEARCH_REVIEWER_HASH_SALT", "")
    enabled = bool(
        enabled
        and consent_version
        and protocol_version
        and rubric_version
        and retention_statement
        and consent_text
        and approval_reference
        and reviewer_emails
        and len(reviewer_hash_salt) >= 32
    )
    return ResearchStudyStatus(
        enabled=enabled,
        consent_version=consent_version if enabled else None,
        protocol_version=protocol_version if enabled else None,
        rubric_version=rubric_version if enabled else None,
        retention_statement=retention_statement if enabled else None,
        consent_text=consent_text if enabled else None,
    )


def require_enabled_research_study() -> ResearchStudyStatus:
    config = research_study_config()
    if not config.enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Research collection is disabled pending approved study configuration.",
        )
    return config


def _reviewer_hash(user: User) -> str:
    require_enabled_research_study()
    if not user.email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An approved reviewer account is required.",
        )
    reviewers = {
        email.strip().casefold()
        for email in os.getenv("RESEARCH_REVIEWER_EMAILS", "").split(",")
        if email.strip()
    }
    salt = os.getenv("RESEARCH_REVIEWER_HASH_SALT", "")
    if not reviewers or not salt:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Expert reviewers are not configured on this server.",
        )
    email = user.email.casefold()
    if email not in reviewers:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to review research questions.",
        )
    return hashlib.sha256(f"{salt}:{email}".encode("utf-8")).hexdigest()


def _review_id(session_id: str, question_id: str) -> str:
    salt = os.getenv("RESEARCH_REVIEWER_HASH_SALT", "")
    return hmac.new(
        salt.encode("utf-8"),
        f"{session_id}:{question_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


@candidate_router.get("/study-status", response_model=ResearchStudyStatus)
def get_research_study_status(
    _: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
) -> ResearchStudyStatus:
    return research_study_config()


@candidate_router.post(
    "/withdraw",
    dependencies=[Depends(require_frontend_origin)],
)
def withdraw_research_consent(
    user: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> dict[str, int]:
    now = int(time.time())
    with connection:
        connection.execute(
            """
            DELETE FROM research_question_ratings
            WHERE session_id IN (
                SELECT id FROM technical_interview_sessions
                WHERE user_id = ? AND research_consent = 1
            )
            """,
            (user.id,),
        )
        cursor = connection.execute(
            """
            UPDATE technical_interview_sessions
            SET research_consent = 0, research_withdrawn_at = ?
            WHERE user_id = ? AND research_consent = 1
            """,
            (now, user.id),
        )
    return {"withdrawnSessions": cursor.rowcount}


@reviewer_router.get("/questions", response_model=list[QuestionReviewItem])
def list_questions_for_expert_review(
    user: Annotated[User, Depends(get_current_user)],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
    limit: int = Query(default=20, ge=1, le=100),
) -> list[QuestionReviewItem]:
    reviewer_hash = _reviewer_hash(user)
    config = require_enabled_research_study()
    rubric_version = config.rubric_version or ""
    consent_version = config.consent_version or ""
    rows = connection.execute(
        """
        SELECT questions.session_id, questions.question_id, questions.question_json
        FROM technical_session_questions AS questions
        JOIN technical_interview_sessions AS sessions
            ON sessions.id = questions.session_id
        WHERE sessions.research_consent = 1
            AND sessions.research_withdrawn_at IS NULL
            AND sessions.research_consent_version = ?
            AND questions.question_json IS NOT NULL
            AND NOT EXISTS (
                SELECT 1 FROM research_question_ratings AS ratings
                WHERE ratings.session_id = questions.session_id
                    AND ratings.question_id = questions.question_id
                    AND ratings.reviewer_hash = ?
                    AND ratings.rubric_version = ?
            )
        """,
        (consent_version, reviewer_hash, rubric_version),
    ).fetchall()
    review_items = []
    for row in rows:
        question = json.loads(row["question_json"])
        generation_method = question.get("_generation_method", "")
        if not generation_method.startswith("LLM:"):
            continue
        review_items.append(
            QuestionReviewItem(
                review_id=_review_id(row["session_id"], row["question_id"]),
                rubric_version=rubric_version,
                question=question["question"],
                ideal_answer=question["correct_answer"],
                topic=question["topic"],
                difficulty=question["difficulty"],
                generation_method=generation_method,
            )
        )
    review_items.sort(
        key=lambda item: hashlib.sha256(
            f"{reviewer_hash}:{item.review_id}".encode("utf-8")
        ).digest()
    )
    return review_items[:limit]


@reviewer_router.post(
    "/questions/{review_id}/ratings",
    response_model=SavedRating,
    dependencies=[Depends(require_frontend_origin)],
)
def submit_expert_question_rating(
    review_id: str,
    payload: ExpertQuestionRating,
    user: Annotated[User, Depends(get_current_user)],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> SavedRating:
    reviewer_hash = _reviewer_hash(user)
    config = research_study_config()
    if payload.rubric_version != config.rubric_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The submitted rubric version does not match the active study.",
        )
    try:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                """
                SELECT questions.session_id, questions.question_id, questions.question_json
                FROM technical_session_questions AS questions
                JOIN technical_interview_sessions AS sessions
                    ON sessions.id = questions.session_id
                WHERE sessions.research_consent = 1
                    AND sessions.research_withdrawn_at IS NULL
                    AND sessions.research_consent_version = ?
                """,
                (config.consent_version,),
            ).fetchall()
            row = None
            question_id = None
            for candidate in rows:
                if hmac.compare_digest(
                    _review_id(candidate["session_id"], candidate["question_id"]),
                    review_id,
                ):
                    row = candidate
                    question_id = candidate["question_id"]
                    break
            if row is None or question_id is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Consented research question was not found.",
                )

            question = json.loads(row["question_json"])
            if not question.get("_generation_method", "").startswith("LLM:"):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Only generated questions are included in expert review.",
                )
            connection.execute(
                """
                INSERT INTO research_question_ratings (
                    session_id, question_id, reviewer_hash, rubric_version,
                    technical_correctness, clarity, answerability, difficulty_alignment,
                    role_relevance, bias_or_safety_concern, reviewer_comment, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["session_id"],
                    question_id,
                    reviewer_hash,
                    payload.rubric_version,
                    payload.technical_correctness,
                    payload.clarity,
                    payload.answerability,
                    payload.difficulty_alignment,
                    payload.role_relevance,
                    int(payload.bias_or_safety_concern),
                    payload.reviewer_comment,
                    int(time.time()),
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This reviewer has already rated the question for this rubric.",
        ) from exc
    return SavedRating(status="saved")
