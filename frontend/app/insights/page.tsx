"use client";

// Controller for the insights page: loads the analysis, runs "what if I eat this" predictions.
import { FormEvent, useEffect, useState } from "react";

import InsightsTable from "@/components/InsightsTable";
import PredictionView from "@/components/PredictionView";
import { getAnalysis, predictMeal } from "@/lib/api";
import type { Analysis, Prediction } from "@/lib/types";

export default function InsightsPage() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [busy, setBusy] = useState(false);
  const [showIngredients, setShowIngredients] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getAnalysis()
      .then((a) => !cancelled && setAnalysis(a))
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, []);

  async function onPredict(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setPrediction(await predictMeal(text));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto w-full max-w-3xl space-y-6 p-6">
      <header>
        <h1 className="text-2xl font-bold">Insights</h1>
        <p className="text-sm text-zinc-500">
          Which foods are most likely behind your reactions, and how risky a meal looks. These are
          patterns in your log, not a diagnosis.
        </p>
      </header>

      {error && (
        <p role="alert" className="rounded bg-red-100 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      {!analysis && !error && <p className="text-sm text-zinc-500">Analysing…</p>}

      {analysis && (
        <>
          <p className="text-sm text-zinc-600">
            {analysis.summary.meals} meals and {analysis.summary.reactions} reactions over{" "}
            {analysis.summary.observed_days} days.
            {analysis.summary.pending_meals > 0 &&
              ` ${analysis.summary.pending_meals} meals are left out until their ingredients are reviewed.`}
          </p>

          {!analysis.summary.ready ? (
            <p className="rounded bg-zinc-100 p-3 text-sm text-zinc-700">
              Not enough data yet. Log at least a few meals and two reactions, and keep logging: the
              more you log, the more reliable this gets.
            </p>
          ) : (
            <>
              <InsightsTable rows={analysis.groups} title="Likely triggers" />
              <button
                onClick={() => setShowIngredients((s) => !s)}
                className="text-sm underline"
              >
                {showIngredients ? "Hide" : "Show"} individual ingredients
              </button>
              {showIngredients && (
                <InsightsTable rows={analysis.ingredients} title="By ingredient" />
              )}
            </>
          )}

          <section className="space-y-2 border-t border-zinc-200 pt-4">
            <h2 className="text-lg font-semibold">Check a meal before eating it</h2>
            <form onSubmit={onPredict} className="flex gap-2">
              <input
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="rice, chicken, peanut sauce"
                aria-label="Ingredients to check"
                className="flex-1 rounded border border-zinc-300 p-2 text-sm"
              />
              <button
                disabled={busy || !text.trim()}
                className="rounded bg-black px-3 py-2 text-sm text-white disabled:opacity-40"
              >
                Check
              </button>
            </form>
            {prediction && <PredictionView p={prediction} />}
          </section>
          <p className="text-xs text-zinc-500">{analysis.disclaimer}</p>
        </>
      )}
    </main>
  );
}
