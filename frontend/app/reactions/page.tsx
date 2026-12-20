"use client";

// Controller for the reactions page: owns state, calls lib/api, picks what the views show.
import { FormEvent, useEffect, useState } from "react";

import MedicalNotice from "@/components/MedicalNotice";
import ReactionForm from "@/components/ReactionForm";
import ReactionList from "@/components/ReactionList";
import { createReaction, deleteReaction, listReactions, listSymptoms } from "@/lib/api";
import type { Reaction, Symptom } from "@/lib/types";

export default function ReactionsPage() {
  const [symptoms, setSymptoms] = useState<Symptom[]>([]);
  const [reactions, setReactions] = useState<Reaction[]>([]);
  const [selected, setSelected] = useState<number[]>([]);
  const [severity, setSeverity] = useState<number | null>(null);
  const [occurredAt, setOccurredAt] = useState("");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [savedSevere, setSavedSevere] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([listSymptoms(), listReactions()])
      .then(([s, r]) => {
        if (cancelled) return;
        setSymptoms(s);
        setReactions(r);
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    setSavedSevere(false);
    try {
      await action();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const toggleSymptom = (id: number) =>
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (severity === null) return;
    return run(async () => {
      const saved = await createReaction(selected, severity, occurredAt, notes);
      setReactions(await listReactions());
      setSavedSevere(saved.needs_medical_attention);
      setSelected([]);
      setSeverity(null);
      setOccurredAt("");
      setNotes("");
    });
  };

  const onDelete = (id: number) =>
    run(async () => {
      await deleteReaction(id);
      setReactions((prev) => prev.filter((r) => r.id !== id));
    });

  return (
    <main className="mx-auto w-full max-w-3xl p-6 space-y-8">
      <header>
        <h1 className="text-2xl font-bold">Reactions</h1>
        <p className="text-sm text-zinc-500">
          Log symptoms when they happen. The analysis later looks at which meals came shortly before.
        </p>
      </header>

      <ReactionForm
        symptoms={symptoms}
        selected={selected}
        severity={severity}
        occurredAt={occurredAt}
        notes={notes}
        busy={busy}
        onToggleSymptom={toggleSymptom}
        onSeverityChange={setSeverity}
        onOccurredAtChange={setOccurredAt}
        onNotesChange={setNotes}
        onSubmit={onSubmit}
      />

      {error && (
        <p role="alert" className="rounded bg-red-100 p-3 text-sm text-red-800">
          {error}
        </p>
      )}
      {savedSevere && <MedicalNotice />}

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Your reactions</h2>
        <ReactionList reactions={reactions} onDelete={onDelete} />
      </section>
    </main>
  );
}
