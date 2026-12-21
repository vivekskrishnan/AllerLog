"use client";

// View: one pending ingredient. Local state is UI-only (which panel is open, search text);
// the actual actions are callbacks owned by the controller.
import { useRef, useState } from "react";

import type { AllergenGroup, ConfirmPayload, IngredientOption, ReviewItem } from "@/lib/types";

type Props = {
  item: ReviewItem;
  groups: AllergenGroup[];
  busy: boolean;
  onConfirm: (id: number, payload: ConfirmPayload) => void;
  onReject: (id: number) => void;
  onSearch: (q: string) => Promise<IngredientOption[]>;
};

const label = (o: IngredientOption) =>
  `${o.name}${o.is_derivative ? " (derivative)" : ""} · ${o.allergen_group ?? "no group"}`;

export default function ReviewCard({ item, groups, busy, onConfirm, onReject, onSearch }: Props) {
  const suggested = item.status === "suggested" && (item.suggestion || item.proposal);
  const [picking, setPicking] = useState(!suggested);
  const [q, setQ] = useState("");
  const [results, setResults] = useState<IngredientOption[]>([]);
  const [newName, setNewName] = useState(item.raw);
  const [newGroup, setNewGroup] = useState("");
  const latest = useRef(0);

  async function search(value: string) {
    setQ(value);
    const ticket = ++latest.current; // ignore out-of-order responses
    const found = await onSearch(value).catch(() => []);
    if (ticket === latest.current) setResults(found);
  }

  return (
    <li className="rounded border border-amber-300 bg-amber-50 p-3 text-zinc-900">
      <p className="text-sm">
        <span className="font-medium">&ldquo;{item.raw}&rdquo;</span>{" "}
        <span className="text-zinc-600">
          in {item.meal_name} · {new Date(item.eaten_at).toLocaleDateString()}
        </span>
      </p>

      {suggested && !picking && (
        <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
          {item.proposal ? (
            <span>
              Create new ingredient <b>{item.proposal.name}</b>
              {item.proposal.is_derivative && " (derivative)"}{" "}
              {item.proposal.allergen_group ? (
                <>
                  in group <b>{item.proposal.allergen_group}</b>
                  {!groups.some((g) => g.name === item.proposal!.allergen_group) && " (new group)"}
                </>
              ) : (
                "with no allergen group"
              )}
              ?
            </span>
          ) : (
            <span>
              Did you mean <b>{item.suggestion!.name}</b>
              {item.suggestion!.allergen_group && ` (${item.suggestion!.allergen_group})`}?
            </span>
          )}
          <button
            disabled={busy}
            onClick={() => onConfirm(item.id, {})}
            className="rounded bg-green-700 px-2 py-1 text-white disabled:opacity-40"
          >
            {item.proposal ? "Create" : "Confirm"}
          </button>
          <button
            disabled={busy}
            onClick={() => onReject(item.id)}
            className="rounded border border-zinc-400 px-2 py-1 disabled:opacity-40"
          >
            Not it
          </button>
          <button onClick={() => setPicking(true)} className="text-xs underline">
            choose a different ingredient
          </button>
        </div>
      )}

      {picking && (
        <div className="mt-3 space-y-3 text-sm">
          <div>
            <input
              value={q}
              onChange={(e) => search(e.target.value)}
              onFocus={() => results.length === 0 && search(q)}
              placeholder="Search existing ingredients…"
              aria-label={`Search ingredients for ${item.raw}`}
              className="w-full rounded border border-zinc-300 bg-white p-1.5"
            />
            {results.length > 0 && (
              <ul className="mt-1 divide-y divide-zinc-200 rounded border border-zinc-200 bg-white">
                {results.map((o) => (
                  <li key={o.id}>
                    <button
                      disabled={busy}
                      onClick={() => onConfirm(item.id, { canonical_id: o.id })}
                      className="w-full p-1.5 text-left hover:bg-zinc-100 disabled:opacity-40"
                    >
                      {label(o)}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="space-y-1.5 border-t border-amber-200 pt-2">
            <p className="text-xs text-zinc-600">Not in the list? Create it:</p>
            <div className="flex flex-wrap gap-2">
              <input
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                maxLength={100}
                aria-label={`New ingredient name for ${item.raw}`}
                className="min-w-40 flex-1 rounded border border-zinc-300 bg-white p-1.5"
              />
              <select
                value={newGroup}
                onChange={(e) => setNewGroup(e.target.value)}
                aria-label={`Allergen group for ${item.raw}`}
                className="rounded border border-zinc-300 bg-white p-1.5"
              >
                <option value="">no allergen group</option>
                {groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
              <button
                disabled={busy || !newName.trim()}
                onClick={() =>
                  onConfirm(item.id, {
                    new_ingredient: {
                      name: newName,
                      allergen_group_id: newGroup ? Number(newGroup) : null,
                    },
                  })
                }
                className="rounded bg-black px-2 py-1 text-white disabled:opacity-40"
              >
                Create &amp; map
              </button>
            </div>
          </div>

          {suggested && (
            <button onClick={() => setPicking(false)} className="text-xs underline">
              back to suggestion
            </button>
          )}
        </div>
      )}
    </li>
  );
}
