"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type TechnicalQuestion = {
  id: string;
  question: string;
  topic: string;
  category: string;
  difficulty: string;
  generationMethod: string;
  adaptationMethod: string;
  options: string[] | null;
};

type TechnicalSessionResponse = {
  id: string;
  question: TechnicalQuestion | null;
};

type ResearchStudyStatus = {
  enabled: boolean;
  consent_version: string | null;
  protocol_version: string | null;
  rubric_version: string | null;
  retention_statement: string | null;
  consent_text: string | null;
};

type TechnicalEvaluationResponse = {
  score: number;
  method: string;
  correctness: string;
  suggestions: string[];
  idealAnswer: string;
  nextQuestion: TechnicalQuestion | null;
};

type TechnicalResult = {
  averageScore: number;
  answered: number;
  totalQuestions: number;
  recommendation: string;
  answers: Array<{
    question: string;
    generation_method: string;
    answer: string;
    score: number;
  }>;
};

export default function TechnicalInterviewPage() {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [question, setQuestion] = useState<TechnicalQuestion | null>(null);
  const [answer, setAnswer] = useState("");
  const [selectedAnswer, setSelectedAnswer] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<TechnicalEvaluationResponse | null>(null);
  const [result, setResult] = useState<TechnicalResult | null>(null);
  const [role, setRole] = useState("Software Engineer");
  const [experience, setExperience] = useState("Fresher");
  const [topic, setTopic] = useState("General");
  const [count, setCount] = useState(5);
  const [personalizedLearning, setPersonalizedLearning] = useState(false);
  const [researchStudy, setResearchStudy] = useState<ResearchStudyStatus | null>(null);
  const [researchConsent, setResearchConsent] = useState(false);
  const [researchNotice, setResearchNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/candidate/research/study-status`, { credentials: "include" })
      .then(async (res) => {
        if (!res.ok) throw new Error(await res.text());
        return await res.json() as ResearchStudyStatus;
      })
      .then((data) => {
        if (active) setResearchStudy(data);
      })
      .catch(() => {
        if (active) setResearchStudy({
          enabled: false,
          consent_version: null,
          protocol_version: null,
          rubric_version: null,
          retention_statement: null,
          consent_text: null,
        });
      });
    return () => { active = false; };
  }, []);

  async function start() {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/candidate/practice/technical/sessions`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          targetRole: role,
          experienceLevel: experience,
          topic,
          totalQuestions: count,
          personalizedLearning,
          researchConsent,
          researchConsentVersion: researchConsent ? researchStudy?.consent_version : null,
        }),
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json() as TechnicalSessionResponse;
      setSessionId(data.id);
      setQuestion(data.question);
      setAnswer("");
      setSelectedAnswer(null);
      setFeedback(null);
      setResult(null);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }

  async function withdrawResearchConsent() {
    setResearchNotice(null);
    try {
      const res = await fetch(`${API_BASE}/candidate/research/withdraw`, {
        method: "POST",
        credentials: "include",
      });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json() as { withdrawnSessions: number };
      setResearchConsent(false);
      setResearchNotice(`Research use withdrawn for ${data.withdrawnSessions} session(s). Product practice history is unchanged.`);
    } catch (e) {
      setResearchNotice(`Could not withdraw research participation: ${String(e)}`);
    }
  }

  async function submit() {
    if (!sessionId || !question) return;
    const res = await fetch(`${API_BASE}/candidate/practice/technical/sessions/${sessionId}/answers/${question.id}`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer, selectedAnswer }),
    });
    if (!res.ok) {
      alert(await res.text());
      return;
    }
    const data = await res.json() as TechnicalEvaluationResponse;
    setFeedback(data);
    if (data.nextQuestion) {
      setQuestion(data.nextQuestion);
      setAnswer("");
      setSelectedAnswer(null);
    } else {
      setQuestion(null);
      // Auto-finalize when the interview is complete.
      const finishRes = await fetch(`${API_BASE}/candidate/practice/technical/sessions/${sessionId}/submit`, {
        method: "POST",
        credentials: "include",
      });
      if (finishRes.ok) {
        setResult(await finishRes.json() as TechnicalResult);
      }
    }
  }
  async function finish() {
    if (!sessionId) return;
    const res = await fetch(`${API_BASE}/candidate/practice/technical/sessions/${sessionId}/submit`, {
      method: "POST",
      credentials: "include",
    });
    if (!res.ok) {
      alert(await res.text());
      return;
    }
    setResult(await res.json() as TechnicalResult);
  }

  if (!sessionId) {
    return (
      <main className="mx-auto max-w-4xl p-6">
        <h1 className="text-2xl font-bold">Adaptive Technical Interview</h1>
        <p className="mt-2 text-sm text-slate-600">
          Questions are generated for your role and selected topic when the configured model is available. The question source is shown during the interview.
        </p>
        <div className="mt-6 space-y-4">
          <div>
            <label className="mr-2 text-sm font-semibold">Role:</label>
            <select value={role} onChange={(e) => setRole(e.target.value)} className="rounded border border-slate-300 px-2 py-1 text-sm">
              <option>Software Engineer</option>
              <option>Data Analyst</option>
              <option>AI Engineer</option>
            </select>
          </div>
          <div>
            <label className="mr-2 text-sm font-semibold">Experience:</label>
            <select value={experience} onChange={(e) => setExperience(e.target.value)} className="rounded border border-slate-300 px-2 py-1 text-sm">
              <option>Fresher</option>
              <option>Experienced</option>
            </select>
          </div>
          <div>
            <label className="mr-2 text-sm font-semibold">Topic:</label>
            <input value={topic} onChange={(e) => setTopic(e.target.value)} className="rounded border border-slate-300 px-2 py-1 text-sm" />
          </div>
          <div>
            <label className="mr-2 text-sm font-semibold">Questions:</label>
            <input type="number" value={count} onChange={(e) => setCount(Number(e.target.value))} className="rounded border border-slate-300 px-2 py-1 text-sm w-20" />
          </div>
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={personalizedLearning}
              onChange={(e) => setPersonalizedLearning(e.target.checked)}
              className="mt-1"
            />
            <span>
              Use my answers from opted-in technical practice sessions to personalize future questions.
              This trains a private model for my account only; it is not shared with other candidates or sent to Gemini.
              Only LLM-scored written answers are used. Personalization starts after five eligible answers and updates as more feedback is collected.
            </span>
          </label>
          {researchStudy?.enabled && researchStudy.consent_version && (
            <section className="space-y-2 rounded border border-amber-300 bg-amber-50 p-3 text-sm text-slate-800">
              <p className="font-semibold">Optional research participation</p>
              <p>
                If you opt in, generated interview questions and their role, topic, and difficulty metadata from this session may be used for expert question-quality review under protocol {researchStudy.protocol_version}. Your interview answers and identity are not shown to expert reviewers. Question generation may involve an external AI provider.
              </p>
              <p>{researchStudy.retention_statement}</p>
              <p className="whitespace-pre-wrap">{researchStudy.consent_text}</p>
              <label className="flex items-start gap-2">
                <input
                  type="checkbox"
                  checked={researchConsent}
                  onChange={(e) => setResearchConsent(e.target.checked)}
                  className="mt-1"
                />
                <span>
                  I have reviewed the study information above and voluntarily consent to this session being included in the research question-review dataset.
                </span>
              </label>
            </section>
          )}
          {researchStudy && !researchStudy.enabled && (
            <p className="text-sm text-slate-600">Research participation is unavailable; this will not affect practice.</p>
          )}
          <div className="space-y-2">
            <button type="button" onClick={withdrawResearchConsent} className="text-sm text-indigo-700 underline">
              Withdraw consent for prior research sessions
            </button>
            {researchNotice && <p role="status" className="text-sm text-slate-700">{researchNotice}</p>}
          </div>
          <button onClick={start} disabled={loading} className="rounded bg-indigo-600 px-4 py-2 text-white">
            {loading ? "Starting..." : "Start Interview"}
          </button>
          {error && <p className="text-red-600">{error}</p>}
        </div>
        <div className="mt-6">
          <Link href="/candidate/practice" className="text-indigo-700">Back to practice</Link>
        </div>
      </main>
    );
  }

  if (result) {
    return (
      <main className="mx-auto max-w-4xl p-6">
        <h1 className="text-2xl font-bold">Interview Results</h1>
        <p className="mt-4">Average score: {result.averageScore}/100</p>
        <p>Answered: {result.answered}/{result.totalQuestions}</p>
        <p>{result.recommendation}</p>
        <ul className="mt-4 space-y-2">
          {result.answers.map((a, i) => (
            <li key={i} className="rounded border border-slate-200 p-3">
              <p className="font-semibold">{a.question}</p>
              <p className="text-xs text-slate-500">{a.generation_method}</p>
              <p className="text-sm">Your answer: {a.answer}</p>
              <p className="text-sm">Score: {a.score}/100</p>
            </li>
          ))}
        </ul>
        <button onClick={() => { setSessionId(null); setResult(null); }} className="mt-4 rounded bg-slate-800 px-4 py-2 text-white">
          New Interview
        </button>
        <div className="mt-6">
          <Link href="/candidate/practice" className="text-indigo-700">Back to practice</Link>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-4xl p-6">
      <h1 className="text-2xl font-bold">Adaptive Technical Interview</h1>
      {question ? (
        <div className="mt-6">
          <p className="mb-1 text-xs font-bold text-indigo-600">{question.topic} · {question.difficulty}</p>
          <p className="mb-2 text-xs text-slate-500">{question.generationMethod || "Question bank"}</p>
          <p className="mb-2 text-xs text-slate-500">{question.adaptationMethod}</p>
          <p className="mb-4 font-semibold">{question.question}</p>
          {question.options && (
            <div className="mb-4 space-y-2">
              {question.options.map((opt: string, idx: number) => (
                <label key={idx} className="flex items-center gap-2 rounded border border-slate-200 p-2">
                  <input type="radio" name={question.id} checked={selectedAnswer === idx} onChange={() => setSelectedAnswer(idx)} />
                  <span>{opt}</span>
                </label>
              ))}
            </div>
          )}
          <textarea
            className="w-full rounded border border-slate-300 p-2"
            rows={4}
            value={answer}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder="Or type a descriptive answer..."
          />
          <button onClick={submit} className="mt-3 rounded bg-slate-800 px-4 py-2 text-white">
            Submit Answer
          </button>
        </div>
      ) : (
        <p className="mt-6">Loading question...</p>
      )}
      {feedback && (
        <div className="mt-4 rounded border border-slate-200 p-4">
          <p className="font-semibold">Score: {feedback.score}/100 ({feedback.method})</p>
          <p>{feedback.correctness}</p>
          {feedback.suggestions?.length > 0 && <p>Suggestions: {feedback.suggestions.join(" ")}</p>}
          <p className="mt-2 text-sm text-slate-600">Ideal: {feedback.idealAnswer}</p>
          {!question && (
            <button onClick={finish} className="mt-3 rounded bg-indigo-600 px-4 py-2 text-white">
              View Results
            </button>
          )}
        </div>
      )}
      <div className="mt-6">
        <Link href="/candidate/practice" className="text-indigo-700">Back to practice</Link>
      </div>
    </main>
  );
}