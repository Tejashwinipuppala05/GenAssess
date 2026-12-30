from __future__ import annotations

import json
import logging
import os
import re

from .models import Question
from .question_bank import fallback_question

logger = logging.getLogger(__name__)


class QuestionGenerationError(RuntimeError):
    pass


class QuestionGenerator:
    """Generates interview questions with the configured model and validates its output."""

    def __init__(self) -> None:
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.base_url = os.getenv("OPENAI_BASE_URL") or None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, role: str, topic: str, difficulty: str, job_description: str, used_prompts: set[str]) -> Question:
        if self.api_key:
            try:
                return self.generate_with_model(role, topic, difficulty, job_description, used_prompts)
            except QuestionGenerationError as exc:
                logger.warning(
                    "Model question generation failed (%s); using the local question bank.",
                    type(exc.__cause__ or exc).__name__,
                )
        else:
            logger.info("Model question generation is not configured; using the local question bank.")
        return fallback_question(topic, difficulty, used_prompts)

    def generate_with_model(
        self,
        role: str,
        topic: str,
        difficulty: str,
        job_description: str,
        used_prompts: set[str],
    ) -> Question:
        if not self.api_key:
            raise QuestionGenerationError("Model API credentials are not configured.")
        try:
            return self._generate_with_llm(role, topic, difficulty, job_description, used_prompts)
        except Exception as exc:
            raise QuestionGenerationError("The configured model could not produce a valid question.") from exc

    def _generate_with_llm(
        self,
        role: str,
        topic: str,
        difficulty: str,
        job_description: str,
        used_prompts: set[str],
    ) -> Question:
        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=30.0)
        response = client.chat.completions.create(
            model=self.model,
            temperature=0.4,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Create one original technical interview practice question. "
                        "Return only a JSON object with exactly these fields: "
                        "prompt (string), key_concepts (array of 3 to 5 short strings), "
                        "ideal_answer (string). Match the requested role, topic, and "
                        "difficulty. Ask one clear question; do not include multiple "
                        "questions, discriminatory criteria, or personal-data requests. "
                        "The ideal answer must be technically correct and explain the "
                        "key concepts. Do not copy or paraphrase any excluded question."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "role": role,
                            "topic": topic,
                            "difficulty": difficulty,
                            "job_description": job_description.strip() or None,
                            "exclude_questions": sorted(used_prompts),
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        )
        content = response.choices[0].message.content or ""
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("Model response must be a JSON object.")

        prompt = data.get("prompt")
        ideal_answer = data.get("ideal_answer")
        concepts = data.get("key_concepts")
        if not isinstance(prompt, str) or not 20 <= len(prompt.strip()) <= 1000:
            raise ValueError("Model returned an invalid question prompt.")
        if not isinstance(ideal_answer, str) or not 20 <= len(ideal_answer.strip()) <= 4000:
            raise ValueError("Model returned an invalid ideal answer.")
        if not isinstance(concepts, list) or not 3 <= len(concepts) <= 5:
            raise ValueError("Model must return 3 to 5 key concepts.")
        if any(not isinstance(concept, str) or not concept.strip() for concept in concepts):
            raise ValueError("Model returned an invalid key concept.")

        prompt = prompt.strip()
        normalized_prompt = re.sub(r"\W+", " ", prompt.casefold()).strip()
        normalized_used = {
            re.sub(r"\W+", " ", used.casefold()).strip()
            for used in used_prompts
        }
        if normalized_prompt in normalized_used:
            raise ValueError("Model repeated a question already used in this session.")

        cleaned_concepts = list(dict.fromkeys(concept.strip() for concept in concepts))
        if len(cleaned_concepts) < 3:
            raise ValueError("Model returned fewer than 3 distinct key concepts.")
        return Question(
            prompt=prompt,
            topic=topic,
            difficulty=difficulty,
            key_concepts=cleaned_concepts,
            ideal_answer=ideal_answer.strip(),
            source="LLM-generated",
        )
