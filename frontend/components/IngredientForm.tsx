// View: the two input spaces. Holds no logic; the controller owns state and submit.
import { FormEvent } from "react";

type Props = {
  dish: string;
  ingredients: string;
  loading: boolean;
  onDishChange: (v: string) => void;
  onIngredientsChange: (v: string) => void;
  onSubmit: (e: FormEvent) => void;
};

export default function IngredientForm(p: Props) {
  return (
    <form onSubmit={p.onSubmit} className="space-y-4">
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
      <button
        type="submit"
        disabled={p.loading || !p.dish.trim() || !p.ingredients.trim()}
        className="rounded bg-black px-4 py-2 text-white disabled:opacity-40 dark:bg-white dark:text-black"
      >
        {p.loading ? "Normalizing…" : "Normalize"}
      </button>
    </form>
  );
}
