"use client";

// Controller for the timeline page: owns state, calls lib/api, picks what the views show.
import { useCallback, useEffect, useState } from "react";

import Timeline from "@/components/Timeline";
import { deleteMeal, deleteReaction, getTimeline } from "@/lib/api";
import type { TimelineEntry } from "@/lib/types";

export default function TimelinePage() {
  const [entries, setEntries] = useState<TimelineEntry[]>([]);
  const [selectedReactionId, setSelectedReactionId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    getTimeline()
      .then((t) => !cancelled && setEntries(t))
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, []);

  const reload = useCallback(async () => setEntries(await getTimeline()), []);

  async function run(action: () => Promise<void>) {
    setError(null);
    try {
      await action();
      await reload();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <main className="mx-auto w-full max-w-3xl p-6 space-y-6">
      <header>
        <h1 className="text-2xl font-bold">Timeline</h1>
        <p className="text-sm text-zinc-500">
          Meals and reactions in time order. Select a reaction to highlight the meals eaten 30 minutes
          to 6 hours before it. This shows possible patterns, not causes.
        </p>
      </header>

      {error && (
        <p role="alert" className="rounded bg-red-100 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      {loading ? (
        <p className="text-sm text-zinc-500">Loading…</p>
      ) : (
        <Timeline
          entries={entries}
          selectedReactionId={selectedReactionId}
          onSelectReaction={setSelectedReactionId}
          onDeleteMeal={(id) => run(() => deleteMeal(id))}
          onDeleteReaction={(id) =>
            run(async () => {
              await deleteReaction(id);
              setSelectedReactionId((cur) => (cur === id ? null : cur));
            })
          }
        />
      )}
    </main>
  );
}
