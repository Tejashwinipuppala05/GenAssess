"use client";

import { useCallback, useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type ReviewItem = {
  review_id: string;
  rubric_version: string;
  question: string;
  ideal_answer: string;
  topic: string;
  difficulty: string;
  generation_method: string;
};

type Rating = {
  technicalCorrectness: number;
  clarity: number;
  answerability: number;
  difficultyAlignment: number;
  roleRelevance: number;
};

const RATING_FIELDS: Array<{ key: keyof Rating; label: string }> = [
  { key: "technicalCorrectness", label: "Technical correctness" },
  { key: "clarity", label: "Clarity" },
  { key: "answerability", label: "Answerability" },
  { key: "difficultyAlignment", label: "Difficulty alignment" },
  { key: "roleRelevance", label: "Role relevance" },
];

const INITIAL_RATING: Rating = {
  technicalCorrectness: 3,
  clarity: 3,
  answerability: 3,
  difficultyAlignment: 3,
  roleRelevance: 3,
};

export default function ResearchReviewPage() {
  const [item, setItem] = useState<ReviewItem | null>(null);
  const [rating, setRating] = useState<Rating>(INITIAL_RATING);
  const [biasOrSafetyConcern, setBiasOrSafetyConcern] = useState(false);
  const [comment, setComment] = useState("");
  const [message, setMessage] = useState("Loading review queue...");
  const [loading, setLoading] = useState(true);

  const loadNext = useCallback(async () => {
    setLoading(true);
    setMessage("");
    try {
      const response = await fetch(`${API_BASE}/research-review/questions?limit=1`, {
        credentials: "include",
      });
      if (!response.ok) throw new Error(await response.text());
      const queue = await response.json() as ReviewItem[];
      setItem(queue[0] ?? null);
      if (queue.length === 0) setMessage("No questions are currently awaiting your review.");
    } catch (error) {
      setItem(null);
      setMessage(`Unable to load the review queue: ${String(error)}`);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadNext();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadNext]);

  async function submitRating() {
    if (!item) return;
    setLoading(true);
    setMessage("");
    try {
      const response = await fetch(
        `${API_BASE}/research-review/questions/${item.review_id}/ratings`,
        {
          method: "POST",
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            rubricVersion: item.rubric_version,
            ...rating,
            biasOrSafetyConcern,
            reviewerComment: comment || null,
          }),
        },
      );
      if (!response.ok) throw new Error(await response.text());
      setRating(INITIAL_RATING);
      setBiasOrSafetyConcern(false);
      setComment("");
      await loadNext();
    } catch (error) {
      setMessage(`Unable to save this rating: ${String(error)}`);
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-3xl space-y-5 p-6">
      <h1 className="text-2xl font-bold">Expert question review</h1>
      <p className="text-sm text-slate-600">
        Review only the question content and metadata shown here. Do not try to identify participants or include identifying details in comments.
      </p>
      {message && <p role="status" className="text-sm text-slate-700">{message}</p>}
      {item && (
        <section className="space-y-4 rounded border border-slate-200 p-4">
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div><dt className="font-semibold">Topic</dt><dd>{item.topic}</dd></div>
            <div><dt className="font-semibold">Difficulty</dt><dd>{item.difficulty}</dd></div>
            <div className="col-span-2"><dt className="font-semibold">Generation method</dt><dd>{item.generation_method}</dd></div>
          </dl>
          <div>
            <h2 className="font-semibold">Question</h2>
            <p className="whitespace-pre-wrap">{item.question}</p>
          </div>
          <div>
            <h2 className="font-semibold">Ideal answer</h2>
            <p className="whitespace-pre-wrap">{item.ideal_answer}</p>
          </div>
          <div className="space-y-3">
            {RATING_FIELDS.map(({ key, label }) => (
              <label key={key} className="flex items-center justify-between gap-3 text-sm">
                <span>{label}</span>
                <select
                  value={rating[key]}
                  onChange={(event) => setRating({ ...rating, [key]: Number(event.target.value) })}
                  className="rounded border border-slate-300 px-2 py-1"
                >
                  {[1, 2, 3, 4, 5].map((score) => <option key={score} value={score}>{score}</option>)}
                </select>
              </label>
            ))}
          </div>
          <label className="flex items-start gap-2 text-sm">
            <input
              type="checkbox"
              checked={biasOrSafetyConcern}
              onChange={(event) => setBiasOrSafetyConcern(event.target.checked)}
              className="mt-1"
            />
            <span>Flag a potential bias or safety concern</span>
          </label>
          <label className="block space-y-1 text-sm">
            <span>Optional comment (do not include identifying information)</span>
            <textarea
              value={comment}
              maxLength={1000}
              onChange={(event) => setComment(event.target.value)}
              className="min-h-20 w-full rounded border border-slate-300 p-2"
            />
          </label>
          <button
            type="button"
            onClick={submitRating}
            disabled={loading}
            className="rounded bg-indigo-600 px-4 py-2 text-white disabled:opacity-60"
          >
            {loading ? "Saving..." : "Submit rating"}
          </button>
        </section>
      )}
      {!item && !loading && (
        <button type="button" onClick={loadNext} className="rounded border px-4 py-2">
          Refresh queue
        </button>
      )}
    </main>
  );
}
