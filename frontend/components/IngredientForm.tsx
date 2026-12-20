// View: the input spaces. Holds no logic; the controller owns state and actions.
import { FormEvent } from "react";

type Props = {
  dish: string;
  ingredients: string;
  eatenAt: string;
  busy: boolean;
  onDishChange: (v: string) => void;
  onIngredientsChange: (v: string) => void;
  onEatenAtChange: (v: string) => void;
  onPreview: () => void;
  onSave: (e: FormEvent) => void;
};

export default function IngredientForm(p: Props) {
  const empty = !p.dish.trim() || !p.ingredients.trim();
  return (
    <form onSubmit={p.onSave} className="space-y-4">
      <label className="block">
        <span className="text-sm font-medium">Dish name</span>
        <input
          value={p.dish}
          onChange={(e) => p.onDishChange(e.target.value)}
          maxLength={100}
          placeholder="e.g. Pad Thai"
          className="mt-1 w-full rounded border border-zinc-300 bg-transparent p-2"
        />
      </label>
      <label className="block">
        <span className="text-sm font-medium">
          Ingredients <span className="text-zinc-500">(separated by commas)</span>
        </span>
        <textarea
          value={p.ingredients}
          onChange={(e) => p.onIngredientsChange(e.target.value)}
          rows={4}
          maxLength={2000}
          placeholder="e.g. rice noodles, 2 eggs, soy lecithin, peanuts, shrimp"
          className="mt-1 w-full rounded border border-zinc-300 bg-transparent p-2"
        />
      </label>
      <label className="block">
        <span className="text-sm font-medium">
          When did you eat it? <span className="text-zinc-500">(leave blank for now)</span>
        </span>
        <input
          type="datetime-local"
          value={p.eatenAt}
          onChange={(e) => p.onEatenAtChange(e.target.value)}
          className="mt-1 rounded border border-zinc-300 bg-transparent p-2"
        />
      </label>
      <div className="flex gap-3">
        <button
          type="button"
          onClick={p.onPreview}
          disabled={p.busy || empty}
          className="rounded border border-zinc-400 px-4 py-2 disabled:opacity-40"
        >
          Preview
        </button>
        <button
          type="submit"
          disabled={p.busy || empty}
          className="rounded bg-black px-4 py-2 text-white disabled:opacity-40 dark:bg-white dark:text-black"
        >
          {p.busy ? "Working…" : "Save meal"}
        </button>
      </div>
    </form>
  );
}
