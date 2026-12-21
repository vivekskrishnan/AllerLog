// View: saved meals, newest first. Purely presentational.
import type { Meal, MealIngredient } from "@/lib/types";

const CHIP: Record<MealIngredient["status"], string> = {
  resolved: "bg-green-100 text-green-800",
  suggested: "bg-amber-100 text-amber-800",
  unresolved: "bg-red-100 text-red-800",
};

function chipLabel(i: MealIngredient) {
  if (i.status === "unresolved") return `${i.raw} (unrecognized)`;
  if (i.status === "suggested") return `${i.raw} → ${i.is_new_proposal ? "new: " : ""}${i.canonical}? (unconfirmed)`;
  return i.canonical === i.raw.toLowerCase() ? i.raw : `${i.raw} → ${i.canonical}`;
}

type Props = { meals: Meal[]; onDelete: (id: number) => void };

export default function MealList({ meals, onDelete }: Props) {
  if (meals.length === 0) {
    return <p className="text-sm text-zinc-500">No meals saved yet.</p>;
  }
  return (
    <ul className="space-y-3">
      {meals.map((m) => (
        <li key={m.id} className="rounded border border-zinc-200 p-3">
          <div className="flex items-start justify-between gap-3">
            <div>
              <p className="font-medium">{m.name}</p>
              <p className="text-xs text-zinc-500">{new Date(m.eaten_at).toLocaleString()}</p>
            </div>
            <button
              onClick={() => onDelete(m.id)}
              aria-label={`Delete ${m.name}`}
              className="text-sm text-red-700 hover:underline"
            >
              Delete
            </button>
          </div>

          <div className="mt-2 flex flex-wrap gap-1">
            {m.ingredients.map((i) => (
              <span key={i.id} className={`rounded px-2 py-0.5 text-xs ${CHIP[i.status]}`}>
                {chipLabel(i)}
              </span>
            ))}
          </div>

          <p className="mt-2 text-sm">
            Allergen groups:{" "}
            {m.allergen_groups.length ? (
              m.allergen_groups.map((g) => (
                <span key={g} className="mr-1 rounded bg-zinc-200 px-2 py-0.5 text-zinc-900">
                  {g}
                </span>
              ))
            ) : (
              <span className="text-zinc-500">none</span>
            )}
            {m.unresolved_count > 0 && (
              <span className="ml-2 text-amber-700">
                {m.unresolved_count} not counted as safe
              </span>
            )}
          </p>
        </li>
      ))}
    </ul>
  );
}
