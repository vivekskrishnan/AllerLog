// View: the reaction form. Holds no logic; the controller owns state and actions.
import { FormEvent } from "react";

import MedicalNotice from "@/components/MedicalNotice";
import type { Symptom } from "@/lib/types";

type Props = {
  symptoms: Symptom[];
  selected: number[];
  severity: number | null;
  occurredAt: string;
  notes: string;
  busy: boolean;
  onToggleSymptom: (id: number) => void;
  onSeverityChange: (n: number) => void;
  onOccurredAtChange: (v: string) => void;
  onNotesChange: (v: string) => void;
  onSubmit: (e: FormEvent) => void;
};

const SEVERITIES = [1, 2, 3, 4, 5];

export default function ReactionForm(p: Props) {
  const incomplete = p.selected.length === 0 || p.severity === null;
  return (
    <form onSubmit={p.onSubmit} className="space-y-5">
      <fieldset>
        <legend className="text-sm font-medium">Symptoms</legend>
        <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-3">
          {p.symptoms.map((s) => (
            <label key={s.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={p.selected.includes(s.id)}
                onChange={() => p.onToggleSymptom(s.id)}
              />
              {s.name}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="text-sm font-medium">Severity</legend>
        <div role="radiogroup" aria-label="Severity" className="mt-2 flex items-center gap-2">
          <span className="text-xs text-zinc-500">mild</span>
          {SEVERITIES.map((n) => (
            <button
              key={n}
              type="button"
              role="radio"
              aria-checked={p.severity === n}
              onClick={() => p.onSeverityChange(n)}
              className={`h-9 w-9 rounded border text-sm ${
                p.severity === n
                  ? "border-black bg-black text-white dark:border-white dark:bg-white dark:text-black"
                  : "border-zinc-300"
              }`}
            >
              {n}
            </button>
          ))}
          <span className="text-xs text-zinc-500">severe</span>
        </div>
      </fieldset>

      {p.severity === 5 && <MedicalNotice />}

      <label className="block">
        <span className="text-sm font-medium">
          When did symptoms start? <span className="text-zinc-500">(leave blank for now)</span>
        </span>
        <input
          type="datetime-local"
          value={p.occurredAt}
          onChange={(e) => p.onOccurredAtChange(e.target.value)}
          className="mt-1 block rounded border border-zinc-300 bg-transparent p-2"
        />
      </label>

      <label className="block">
        <span className="text-sm font-medium">
          Notes <span className="text-zinc-500">(optional)</span>
        </span>
        <textarea
          value={p.notes}
          onChange={(e) => p.onNotesChange(e.target.value)}
          rows={3}
          maxLength={500}
          className="mt-1 w-full rounded border border-zinc-300 bg-transparent p-2"
        />
      </label>

      <button
        type="submit"
        disabled={p.busy || incomplete}
        className="rounded bg-black px-4 py-2 text-white disabled:opacity-40 dark:bg-white dark:text-black"
      >
        {p.busy ? "Saving…" : "Save reaction"}
      </button>
      {incomplete && (
        <span className="ml-3 text-xs text-zinc-500">Choose at least one symptom and a severity.</span>
      )}
    </form>
  );
}
