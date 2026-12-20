// View: saved reactions, newest first. Purely presentational.
import MedicalNotice from "@/components/MedicalNotice";
import type { Reaction } from "@/lib/types";

type Props = { reactions: Reaction[]; onDelete: (id: number) => void };

const badge = (severity: number) =>
  severity >= 4 ? "bg-red-100 text-red-800" : severity >= 3 ? "bg-amber-100 text-amber-800" : "bg-green-100 text-green-800";

export default function ReactionList({ reactions, onDelete }: Props) {
  if (reactions.length === 0) {
    return <p className="text-sm text-zinc-500">No reactions saved yet.</p>;
  }
  return (
    <ul className="space-y-3">
      {reactions.map((r) => (
        <li key={r.id} className="rounded border border-zinc-200 p-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="text-sm font-medium">
                {new Date(r.occurred_at).toLocaleString()}{" "}
                <span className={`ml-1 rounded px-2 py-0.5 text-xs ${badge(r.severity)}`}>
                  severity {r.severity}
                </span>
              </p>
            </div>
            <button
              onClick={() => onDelete(r.id)}
              aria-label={`Delete reaction from ${new Date(r.occurred_at).toLocaleString()}`}
              className="text-sm text-red-700 hover:underline"
            >
              Delete
            </button>
          </div>
          <div className="mt-2 flex flex-wrap gap-1">
            {r.symptoms.map((s) => (
              <span key={s.id} className="rounded bg-zinc-200 px-2 py-0.5 text-xs text-zinc-900">
                {s.name}
              </span>
            ))}
          </div>
          {r.notes && <p className="mt-2 text-sm text-zinc-600">{r.notes}</p>}
          {r.needs_medical_attention && (
            <div className="mt-2">
              <MedicalNotice />
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
