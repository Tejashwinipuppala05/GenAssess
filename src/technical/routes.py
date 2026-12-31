from __future__ import annotations

import json
import logging
import random
import sqlite3
import time
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from src.auth.authorization import require_role
from src.auth.database import get_database
from src.auth.models import User, UserRole
from src.evaluator import AnswerEvaluator
from src.models import Question
from src.question_generator import QuestionGenerationError, QuestionGenerator
from src.question_banks import TECHNICAL_QUESTIONS
from src.research.routes import research_study_config
from src.technical.adaptive import select_next_technical_question

router = APIRouter(prefix="/candidate/practice/technical", tags=["candidate technical interview"])
logger = logging.getLogger(__name__)


class TechnicalSessionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    target_role: str = Field(alias="targetRole", min_length=2, max_length=100)
    experience_level: str = Field(alias="experienceLevel")
    topic: str | None = None
    total_questions: int = Field(default=5, alias="totalQuestions", ge=1, le=10)
    personalized_learning: bool = Field(default=False, alias="personalizedLearning")
    research_consent: bool = Field(default=False, alias="researchConsent")
    research_consent_version: str | None = Field(
        default=None, alias="researchConsentVersion", max_length=40
    )


class TechnicalQuestionResponse(BaseModel):
    id: str
    question: str
    topic: str
    category: str
    difficulty: str
    source: str
    license: str
    generation_method: str = Field(serialization_alias="generationMethod")
    adaptation_method: str = Field(serialization_alias="adaptationMethod")
    options: list[str] | None = None

    model_config = ConfigDict(populate_by_name=True)


class TechnicalSessionResponse(BaseModel):
    id: str
    status: str
    target_role: str = Field(serialization_alias="targetRole")
    experience_level: str = Field(serialization_alias="experienceLevel")
    topic: str
    total_questions: int = Field(serialization_alias="totalQuestions")
    current_index: int = Field(serialization_alias="currentIndex")
    question: TechnicalQuestionResponse | None

    model_config = ConfigDict(populate_by_name=True)


class TechnicalAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    answer: str
    selected_answer: int | None = Field(default=None, alias="selectedAnswer")


class TechnicalEvaluationResponse(BaseModel):
    question_id: str = Field(serialization_alias="questionId")
    score: int
    method: str
    correctness: str
    strengths: list[str]
    missing_concepts: list[str] = Field(serialization_alias="missingConcepts")
    suggestions: list[str]
    ideal_answer: str = Field(serialization_alias="idealAnswer")
    next_question: TechnicalQuestionResponse | None = Field(serialization_alias="nextQuestion")

    model_config = ConfigDict(populate_by_name=True)


class TechnicalResultResponse(BaseModel):
    session_id: str = Field(serialization_alias="sessionId")
    target_role: str = Field(serialization_alias="targetRole")
    experience_level: str = Field(serialization_alias="experienceLevel")
    topic: str
    total_questions: int = Field(serialization_alias="totalQuestions")
    answered: int
    average_score: float = Field(serialization_alias="averageScore")
    topic_performance: dict[str, float] = Field(serialization_alias="topicPerformance")
    difficulty_progression: list[str] = Field(serialization_alias="difficultyProgression")
    answers: list[dict[str, Any]]
    recommendation: str

    model_config = ConfigDict(populate_by_name=True)


def _question_response(q: dict[str, Any]) -> TechnicalQuestionResponse:
    return TechnicalQuestionResponse(
        id=q["id"],
        question=q["question"],
        topic=q["topic"],
        category=q["category"],
        difficulty=q["difficulty"],
        source=q["source"],
        license=q["license"],
        generation_method=q.get("_generation_method", "Question bank"),
        adaptation_method=q.get("_adaptation_method", "Heuristic cold-start policy"),
        options=q.get("_options"),
    )


def _load_session(connection, session_id, user_id):
    row = connection.execute(
        "SELECT * FROM technical_interview_sessions WHERE id = ? AND user_id = ?",
        (session_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    return row


def _session_question(connection, session_id: str, question_id: str) -> dict[str, Any] | None:
    row = connection.execute(
        """
        SELECT question_json FROM technical_session_questions
        WHERE session_id = ? AND question_id = ?
        """,
        (session_id, question_id),
    ).fetchone()
    if row is None:
        return None
    if row["question_json"]:
        try:
            question = json.loads(row["question_json"])
        except json.JSONDecodeError as exc:
            logger.exception("Stored technical question JSON is invalid.")
            raise HTTPException(status_code=500, detail="Stored question data is unavailable.") from exc
        if not isinstance(question, dict):
            raise HTTPException(status_code=500, detail="Stored question data is unavailable.")
        if question.get("_options") and isinstance(question.get("_correct_option_index"), int):
            from src.rounds.routes import _TECHNICAL_OPTION_ANSWERS, _TECHNICAL_OPTIONS_CACHE

            _TECHNICAL_OPTIONS_CACHE[question_id] = question["_options"]
            _TECHNICAL_OPTION_ANSWERS[question_id] = question["_correct_option_index"]
        return question
    question = next(
        (dict(item) for item in TECHNICAL_QUESTIONS if item["id"] == question_id),
        None,
    )
    if question is not None:
        _ensure_options(question, TECHNICAL_QUESTIONS, allow_llm=False)
    return question


def _candidate_performance_history(
    connection: sqlite3.Connection, user_id: int
) -> list[dict[str, Any]]:
    rows = connection.execute(
        """
        SELECT session.id AS session_id, answer.question_id, answer.score
        FROM technical_session_answers AS answer
        JOIN technical_interview_sessions AS session
            ON session.id = answer.session_id
        WHERE session.user_id = ?
            AND session.personalized_learning = 1
            AND answer.method = 'LLM evaluation'
        ORDER BY answer.answered_at, answer.id
        """,
        (user_id,),
    ).fetchall()
    examples = []
    for row in rows:
        question = _session_question(
            connection, row["session_id"], row["question_id"]
        )
        if question is None:
            continue
        examples.append(
            {
                "topic": question["topic"],
                "difficulty": question["difficulty"],
                "score": row["score"],
            }
        )
    return examples


def _generate_session_question(
    bank: list[dict[str, Any]],
    used_ids: set[str],
    history: list[dict[str, Any]],
    target_role: str,
    experience_level: str,
    requested_topic: str,
    used_prompts: set[str],
    performance_history: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    if requested_topic.lower() != "general":
        matching_questions = [
            question
            for question in bank
            if requested_topic.lower() in question["topic"].lower()
        ]
        if matching_questions:
            bank = matching_questions

    seed = select_next_technical_question(
        bank,
        used_ids,
        history,
        target_role,
        experience_level,
        performance_history=performance_history,
    )
    if seed is None:
        return None

    generator = QuestionGenerator()
    topic = requested_topic if requested_topic.lower() != "general" else seed["topic"]
    if generator.is_configured:
        try:
            generated = generator.generate_with_model(
                role=target_role,
                topic=topic,
                difficulty=seed["difficulty"],
                job_description="",
                used_prompts=used_prompts,
            )
        except QuestionGenerationError as exc:
            logger.warning(
                "Question generation with model %s failed (%s); using the curated bank.",
                generator.model,
                type(exc.__cause__ or exc).__name__,
            )
            seed = dict(seed)
            seed["_generation_method"] = "Question bank fallback (model request failed)"
            _ensure_options(seed, TECHNICAL_QUESTIONS, allow_llm=False)
            return seed

        return {
            "id": f"generated-{uuid.uuid4()}",
            "question": generated.prompt,
            "topic": generated.topic,
            "category": seed["category"],
            "difficulty": generated.difficulty,
            "source": f"LLM-generated ({generator.model})",
            "license": "AI-generated; review provider terms before redistribution",
            "correct_answer": generated.ideal_answer,
            "key_concepts": generated.key_concepts,
            "_generation_method": f"LLM: {generator.model}",
            "_adaptation_method": seed["_adaptation_method"],
            "_options": None,
        }

    logger.info("Question generation model is not configured; using the curated question bank.")
    seed = dict(seed)
    seed["_generation_method"] = "Question bank fallback (model not configured)"
    _ensure_options(seed, TECHNICAL_QUESTIONS, allow_llm=False)
    return seed


def _ensure_options(question, bank, allow_llm: bool = True):
    if question.get("_options"):
        if isinstance(question.get("_correct_option_index"), int):
            from src.rounds.routes import _TECHNICAL_OPTION_ANSWERS, _TECHNICAL_OPTIONS_CACHE

            _TECHNICAL_OPTIONS_CACHE[question["id"]] = question["_options"]
            _TECHNICAL_OPTION_ANSWERS[question["id"]] = question["_correct_option_index"]
        return
    from src.rounds.routes import (
        _TECHNICAL_OPTION_ANSWERS,
        _TECHNICAL_OPTIONS_CACHE,
        _llm_distractors,
        _truncate_option,
        _word_overlap,
    )
    if allow_llm:
        try:
            distractors = _llm_distractors(question)
        except Exception as exc:
            logger.warning("Technical distractor generation failed (%s).", type(exc).__name__)
            distractors = None
        if distractors is not None:
            correct = _truncate_option(question["correct_answer"])
            options = distractors + [correct]
            random.SystemRandom().shuffle(options)
            options.append("I don't know")
            question["_options"] = options
            question["_correct_option_index"] = options.index(correct)
            _TECHNICAL_OPTIONS_CACHE[question["id"]] = options
            _TECHNICAL_OPTION_ANSWERS[question["id"]] = options.index(correct)
            return
    # Fallback: same-category distractors with word overlap.
    rng = random.SystemRandom()
    all_answers = [q["correct_answer"] for q in bank]
    correct = question["correct_answer"]
    same_topic = [q["correct_answer"] for q in bank if q["topic"] == question["topic"] and q["correct_answer"] != correct]
    candidates = [a for a in same_topic if _word_overlap(correct, a) >= 0.15]
    if len(candidates) < 3:
        candidates = same_topic if len(same_topic) >= 3 else [a for a in all_answers if a != correct]
    if len(candidates) < 3:
        question["_options"] = None
        return
    distractors = rng.sample(candidates, min(3, len(candidates)))
    options = [_truncate_option(a) for a in distractors] + [_truncate_option(correct)]
    rng.shuffle(options)
    options.append("I don't know")
    question["_options"] = options
    question["_correct_option_index"] = options.index(_truncate_option(correct))
    _TECHNICAL_OPTIONS_CACHE[question["id"]] = options
    _TECHNICAL_OPTION_ANSWERS[question["id"]] = question["_correct_option_index"]
@router.post("/sessions", response_model=TechnicalSessionResponse)
def create_session(
    payload: TechnicalSessionCreateRequest,
    user: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> TechnicalSessionResponse:
    if payload.research_consent:
        study = research_study_config()
        if not study.enabled:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Research collection is disabled pending approved study configuration.",
            )
        if payload.research_consent_version != study.consent_version:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Research consent must match the active consent version.",
            )
    elif payload.research_consent_version is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A research consent version requires explicit consent.",
        )

    session_id = str(uuid.uuid4())
    now = int(time.time())
    topic = payload.topic or "General"
    bank = [q for q in TECHNICAL_QUESTIONS if topic.lower() in q["topic"].lower() or topic.lower() == "general"]
    if not bank:
        bank = TECHNICAL_QUESTIONS
    first = _generate_session_question(
        bank=bank,
        used_ids=set(),
        history=[],
        target_role=payload.target_role,
        experience_level=payload.experience_level,
        requested_topic=topic,
        used_prompts=set(),
        performance_history=(
            _candidate_performance_history(connection, user.id)
            if payload.personalized_learning
            else []
        ),
    )
    if first is None:
        raise HTTPException(status_code=400, detail="No questions available.")
    with connection:
        connection.execute(
            """
            INSERT INTO technical_interview_sessions
            (id, user_id, target_role, experience_level, topic, status, total_questions,
             current_index, started_at, personalized_learning, personalized_learning_consent_at,
             research_consent, research_consent_version, research_consent_at)
            VALUES (?, ?, ?, ?, ?, 'IN_PROGRESS', ?, 0, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                user.id,
                payload.target_role,
                payload.experience_level,
                topic,
                payload.total_questions,
                now,
                int(payload.personalized_learning),
                now if payload.personalized_learning else None,
                int(payload.research_consent),
                payload.research_consent_version if payload.research_consent else None,
                now if payload.research_consent else None,
            ),
        )
        connection.execute(
            """
            INSERT INTO technical_session_questions
                (session_id, question_id, position, difficulty, question_json)
            VALUES (?, ?, 0, ?, ?)
            """,
            (session_id, first["id"], first["difficulty"], json.dumps(first)),
        )
    return TechnicalSessionResponse(
        id=session_id,
        status="IN_PROGRESS",
        target_role=payload.target_role,
        experience_level=payload.experience_level,
        topic=topic,
        total_questions=payload.total_questions,
        current_index=0,
        question=_question_response(first),
    )


@router.get("/sessions/{session_id}", response_model=TechnicalSessionResponse)
def get_session(
    session_id: str,
    user: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> TechnicalSessionResponse:
    session = _load_session(connection, session_id, user.id)
    current_index = session["current_index"]
    total = session["total_questions"]
    if current_index >= total:
        return TechnicalSessionResponse(
            id=session_id,
            status=session["status"],
            target_role=session["target_role"],
            experience_level=session["experience_level"],
            topic=session["topic"],
            total_questions=total,
            current_index=current_index,
            question=None,
        )
    row = connection.execute(
        "SELECT question_id FROM technical_session_questions WHERE session_id = ? AND position = ?",
        (session_id, current_index),
    ).fetchone()
    if row is None:
        return TechnicalSessionResponse(
            id=session_id,
            status=session["status"],
            target_role=session["target_role"],
            experience_level=session["experience_level"],
            topic=session["topic"],
            total_questions=total,
            current_index=current_index,
            question=None,
        )
    q = _session_question(connection, session_id, row["question_id"])
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found.")
    return TechnicalSessionResponse(
        id=session_id,
        status=session["status"],
        target_role=session["target_role"],
        experience_level=session["experience_level"],
        topic=session["topic"],
        total_questions=total,
        current_index=current_index,
        question=_question_response(q),
    )
@router.post("/sessions/{session_id}/answers/{question_id}", response_model=TechnicalEvaluationResponse)
def submit_answer(
    session_id: str,
    question_id: str,
    payload: TechnicalAnswerRequest,
    user: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> TechnicalEvaluationResponse:
    session = _load_session(connection, session_id, user.id)
    if session["status"] != "IN_PROGRESS":
        raise HTTPException(status_code=409, detail="Session already completed.")
    current_question = connection.execute(
        """
        SELECT question_id FROM technical_session_questions
        WHERE session_id = ? AND position = ?
        """,
        (session_id, session["current_index"]),
    ).fetchone()
    if current_question is None or current_question["question_id"] != question_id:
        raise HTTPException(status_code=409, detail="Question is not the current question for this session.")
    q = _session_question(connection, session_id, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found.")

    if payload.selected_answer is not None:
        if not q.get("_options"):
            raise HTTPException(status_code=400, detail="This question requires a written answer.")
        from src.rounds.routes import _TECHNICAL_OPTION_ANSWERS
        correct_index = _TECHNICAL_OPTION_ANSWERS.get(question_id)
        if correct_index is None:
            _ensure_options(q, TECHNICAL_QUESTIONS)
            correct_index = _TECHNICAL_OPTION_ANSWERS.get(question_id)
        if correct_index is None:
            raise HTTPException(status_code=400, detail="Multiple-choice options are unavailable.")
        is_correct = payload.selected_answer == correct_index
        score = 100 if is_correct else 0
        evaluation = None
    else:
        if not payload.answer.strip():
            raise HTTPException(status_code=422, detail="A written answer is required.")
        question_obj = Question(
            prompt=q["question"],
            topic=q["topic"],
            difficulty=q["difficulty"],
            key_concepts=q.get("key_concepts") or [q["topic"]],
            ideal_answer=q["correct_answer"],
            source="LLM-generated" if q.get("_generation_method", "").startswith("LLM:") else "Local question bank",
        )
        evaluation = AnswerEvaluator().evaluate(question_obj, payload.answer)
        score = evaluation.score
        is_correct = score >= 60

    now = int(time.time())
    with connection:
        connection.execute(
            """
            INSERT INTO technical_session_answers
            (session_id, question_id, answer, score, method, correctness, strengths, missing_concepts, suggestions, ideal_answer, answered_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                question_id,
                payload.answer if payload.selected_answer is None else f"Option {payload.selected_answer}",
                score,
                "Multiple-choice" if payload.selected_answer is not None else (evaluation.method if evaluation else "Rule-based fallback"),
                "Correct" if is_correct else "Incorrect",
                json.dumps([] if payload.selected_answer is not None else (evaluation.strengths if evaluation else [])),
                json.dumps([] if payload.selected_answer is not None else (evaluation.missing_concepts if evaluation else [])),
                json.dumps([] if payload.selected_answer is not None else (evaluation.suggestions if evaluation else [])),
                q["correct_answer"],
                now,
            ),
        )
        current_index = session["current_index"] + 1
        connection.execute(
            "UPDATE technical_interview_sessions SET current_index = ? WHERE id = ?",
            (current_index, session_id),
        )

    used_ids = {r["question_id"] for r in connection.execute(
        "SELECT question_id FROM technical_session_questions WHERE session_id = ?", (session_id,)
    ).fetchall()}
    used_ids.add(question_id)
    history_rows = connection.execute(
        """
        SELECT answer.question_id, answer.score
        FROM technical_session_answers AS answer
        WHERE answer.session_id = ?
        ORDER BY answer.answered_at, answer.id
        """,
        (session_id,),
    ).fetchall()
    history = []
    for hr in history_rows:
        hq = _session_question(connection, session_id, hr["question_id"])
        if hq:
            history.append({"question_id": hr["question_id"], "topic": hq["topic"], "difficulty": hq["difficulty"], "score": hr["score"]})
    target_role = session["target_role"]
    experience = session["experience_level"]
    next_response = None
    if current_index < session["total_questions"]:
        used_prompts: set[str] = set()
        delivered_rows = connection.execute(
            "SELECT question_id FROM technical_session_questions WHERE session_id = ?",
            (session_id,),
        ).fetchall()
        for delivered_row in delivered_rows:
            delivered_question = _session_question(
                connection, session_id, delivered_row["question_id"]
            )
            if delivered_question:
                used_prompts.add(delivered_question["question"])
        next_q = _generate_session_question(
            bank=TECHNICAL_QUESTIONS,
            used_ids=used_ids,
            history=history,
            target_role=target_role,
            experience_level=experience,
            requested_topic=session["topic"],
            used_prompts=used_prompts,
            performance_history=(
                _candidate_performance_history(connection, user.id)
                if session["personalized_learning"]
                else []
            ),
        )
        if next_q is not None:
            connection.execute(
                """
                INSERT INTO technical_session_questions
                    (session_id, question_id, position, difficulty, question_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    next_q["id"],
                    current_index,
                    next_q["difficulty"],
                    json.dumps(next_q),
                ),
            )
            connection.commit()
            next_response = _question_response(next_q)

    strengths = [] if payload.selected_answer is not None else (evaluation.strengths if evaluation else [])
    missing = [] if payload.selected_answer is not None else (evaluation.missing_concepts if evaluation else [])
    suggestions = [] if payload.selected_answer is not None else (evaluation.suggestions if evaluation else [])
    ideal = q["correct_answer"]
    method = "Multiple-choice" if payload.selected_answer is not None else (evaluation.method if evaluation else "Rule-based fallback")
    correctness = "Correct" if is_correct else "Incorrect"

    return TechnicalEvaluationResponse(
        question_id=question_id,
        score=score,
        method=method,
        correctness=correctness,
        strengths=strengths,
        missing_concepts=missing,
        suggestions=suggestions,
        ideal_answer=ideal,
        next_question=next_response,
    )
@router.post("/sessions/{session_id}/submit", response_model=TechnicalResultResponse)
def submit_session(
    session_id: str,
    user: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> TechnicalResultResponse:
    session = _load_session(connection, session_id, user.id)
    if session["status"] == "IN_PROGRESS":
        now = int(time.time())
        connection.execute(
            "UPDATE technical_interview_sessions SET status = 'COMPLETED', completed_at = ? WHERE id = ?",
            (now, session_id),
        )
        connection.commit()
        session = _load_session(connection, session_id, user.id)
    return _result(connection, session)


@router.get("/sessions/{session_id}/result", response_model=TechnicalResultResponse)
def get_result(
    session_id: str,
    user: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
) -> TechnicalResultResponse:
    session = _load_session(connection, session_id, user.id)
    if session["status"] == "IN_PROGRESS":
        answers = connection.execute(
            "SELECT COUNT(*) FROM technical_session_answers WHERE session_id = ?", (session_id,)
        ).fetchone()[0]
        if answers >= session["total_questions"]:
            now = int(time.time())
            connection.execute(
                "UPDATE technical_interview_sessions SET status = 'COMPLETED', completed_at = ? WHERE id = ?",
                (now, session_id),
            )
            connection.commit()
            session = _load_session(connection, session_id, user.id)
    return _result(connection, session)


def _result(connection, session):
    session_id = session["id"]
    answers = connection.execute(
        "SELECT * FROM technical_session_answers WHERE session_id = ? ORDER BY answered_at",
        (session_id,),
    ).fetchall()
    scores = [r["score"] for r in answers]
    avg = sum(scores) / len(scores) if scores else 0.0
    topic_perf: dict[str, list[int]] = {}
    difficulty_progression = []
    answer_list = []
    for r in answers:
        q = _session_question(connection, session_id, r["question_id"])
        topic = q["topic"] if q else "Unknown"
        topic_perf.setdefault(topic, []).append(r["score"])
        difficulty_progression.append(q["difficulty"] if q else "Medium")
        answer_list.append({
            "question_id": r["question_id"],
            "question": q["question"] if q else "",
            "source": q["source"] if q else "Unknown",
            "generation_method": q.get("_generation_method", "Unknown") if q else "Unknown",
            "answer": r["answer"],
            "score": r["score"],
            "method": r["method"],
            "correctness": r["correctness"],
            "ideal_answer": r["ideal_answer"],
            "strengths": json.loads(r["strengths"]),
            "missing_concepts": json.loads(r["missing_concepts"]),
            "suggestions": json.loads(r["suggestions"]),
        })
    topic_performance = {t: (sum(s) / len(s)) for t, s in topic_perf.items()}
    if avg >= 80:
        recommendation = "Strong performance. Move to harder topics and system design."
    elif avg >= 50:
        recommendation = "Good progress. Focus on weak topics and deeper follow-ups."
    else:
        recommendation = "Review fundamentals and practice core concepts."
    return TechnicalResultResponse(
        session_id=session_id,
        target_role=session["target_role"],
        experience_level=session["experience_level"],
        topic=session["topic"],
        total_questions=session["total_questions"],
        answered=len(answers),
        average_score=round(avg, 1),
        topic_performance=topic_performance,
        difficulty_progression=difficulty_progression,
        answers=answer_list,
        recommendation=recommendation,
    )


@router.get("/history")
def history(
    user: Annotated[User, Depends(require_role(UserRole.CANDIDATE))],
    connection: Annotated[sqlite3.Connection, Depends(get_database)],
):
    rows = connection.execute(
        "SELECT * FROM technical_interview_sessions WHERE user_id = ? ORDER BY started_at DESC",
        (user.id,),
    ).fetchall()
    return [dict(row) for row in rows]