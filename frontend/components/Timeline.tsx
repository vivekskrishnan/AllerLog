// View: meals and reactions interleaved by time, grouped by day. Purely presentational.
// Selecting a reaction highlights the meals that came 0.5-6 h before it (BR-15).
import MedicalNotice from "@/components/MedicalNotice";
import type { Meal, Reaction, TimelineEntry } from "@/lib/types";

type Props = {
  entries: TimelineEntry[];
  selectedReactionId: number | null;
  onSelectReaction: (id: number | null) => void;
  onDeleteMeal: (id: number) => void;
  onDeleteReaction: (id: number) => void;
};

const time = (iso: string) =>
  new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
const day = (iso: string) =>
  new Date(iso).toLocaleDateString([], { weekday: "long", month: "short", day: "numeric", year: "numeric" });

const severityBadge = (s: number) =>
  s >= 4 ? "bg-red-100 text-red-800" : s >= 3 ? "bg-amber-100 text-amber-800" : "bg-green-100 text-green-800";

function MealCard({ meal, highlighted, onDelete }: { meal: Meal; highlighted: boolean; onDelete: () => void }) {
  return (
    <div
      className={`rounded border p-3 ${highlighted ? "border-amber-500 bg-amber-50 ring-2 ring-amber-300" : "border-zinc-200"}`}
    >
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm">
          <span className="text-zinc-500">{time(meal.eaten_at)}</span>{" "}
          <span className="font-medium">🍽 {meal.name}</span>
          {highlighted && <span className="ml-2 text-xs text-amber-800">possible cause</span>}
        </p>
        <button onClick={onDelete} aria-label={`Delete ${meal.name}`} className="text-sm text-red-700 hover:underline">
          Delete
        </button>
      </div>
      <p className="mt-1 text-xs text-zinc-600">{meal.ingredients.map((i) => i.raw).join(", ")}</p>
      <p className="mt-1 text-sm">
        {meal.allergen_groups.length ? (
          meal.allergen_groups.map((g) => (
            <span key={g} className="mr-1 rounded bg-zinc-200 px-2 py-0.5 text-xs text-zinc-900">
              {g}
            </span>
          ))
        ) : (
          <span className="text-xs text-zinc-500">no allergen groups</span>
        )}
        {meal.unresolved_count > 0 && (
          <span className="ml-1 text-xs text-amber-700">{meal.unresolved_count} not counted as safe</span>
        )}
      </p>
    </div>
  );
}

function ReactionCard(props: {
  reaction: Reaction;
  at: string;
  candidateCount: number;
  selected: boolean;
  onSelect: () => void;
  onDelete: () => void;
}) {
  const { reaction: r } = props;
  return (
    <div
      className={`rounded border p-3 ${props.selected ? "border-red-500 ring-2 ring-red-200" : "border-red-200 bg-red-50/40"}`}
    >
      <div className="flex items-start justify-between gap-3">
        <button
          onClick={props.onSelect}
          aria-pressed={props.selected}
          className="text-left text-sm"
          title="Show the meals that came before this reaction"
        >
          <span className="text-zinc-500">{time(props.at)}</span> <span className="font-medium">⚠ Reaction</span>{" "}
          <span className={`ml-1 rounded px-2 py-0.5 text-xs ${severityBadge(r.severity)}`}>severity {r.severity}</span>
          <span className="ml-2 text-xs text-zinc-500">
            {props.candidateCount === 0
              ? "no meals in the 6 h before"
              : `${props.candidateCount} possible meal${props.candidateCount > 1 ? "s" : ""}`}
          </span>
        </button>
        <button
          onClick={props.onDelete}
          aria-label={`Delete reaction at ${time(props.at)}`}
          className="text-sm text-red-700 hover:underline"
        >
          Delete
        </button>
      </div>
      <div className="mt-1 flex flex-wrap gap-1">
        {r.symptoms.map((s) => (
          <span key={s.id} className="rounded bg-zinc-200 px-2 py-0.5 text-xs text-zinc-900">
            {s.name}
          </span>
        ))}
      </div>
      {r.notes && <p className="mt-1 text-sm text-zinc-600">{r.notes}</p>}
      {r.needs_medical_attention && (
        <div className="mt-2">
          <MedicalNotice />
        </div>
      )}
    </div>
  );
}

export default function Timeline(p: Props) {
  if (p.entries.length === 0) {
    return <p className="text-sm text-zinc-500">Nothing logged yet.</p>;
  }

  const selected = p.entries.find((e) => e.kind === "reaction" && e.reaction?.id === p.selectedReactionId);
  const highlighted = new Set(selected?.candidate_meal_ids ?? []);

  // Entries arrive newest first, so groups and rows keep that order.
  const days: { label: string; items: TimelineEntry[] }[] = [];
  for (const e of p.entries) {
    const label = day(e.at);
    const last = days[days.length - 1];
    if (last?.label === label) last.items.push(e);
    else days.push({ label, items: [e] });
  }

  return (
    <div className="space-y-6">
      {days.map((d) => (
        <section key={d.label} className="space-y-2">
          <h3 className="text-sm font-semibold text-zinc-600">{d.label}</h3>
          <ul className="space-y-2 border-l-2 border-zinc-200 pl-3">
            {d.items.map((e) =>
              e.kind === "meal" && e.meal ? (
                <li key={`m${e.meal.id}`}>
                  <MealCard
                    meal={e.meal}
                    highlighted={highlighted.has(e.meal.id)}
                    onDelete={() => p.onDeleteMeal(e.meal!.id)}
                  />
                </li>
              ) : e.reaction ? (
                <li key={`r${e.reaction.id}`}>
                  <ReactionCard
                    reaction={e.reaction}
                    at={e.at}
                    candidateCount={e.candidate_meal_ids.length}
                    selected={e.reaction.id === p.selectedReactionId}
                    onSelect={() => p.onSelectReaction(e.reaction!.id === p.selectedReactionId ? null : e.reaction!.id)}
                    onDelete={() => p.onDeleteReaction(e.reaction!.id)}
                  />
                </li>
              ) : null,
            )}
          </ul>
        </section>
      ))}
    </div>
  );
}
