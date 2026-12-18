"use client";

// Controller: owns state, calls the model (lib/api), and picks what the views show.
import { FormEvent, useState } from "react";

import IngredientForm from "@/components/IngredientForm";
import ResultsView from "@/components/ResultsView";
import { normalizeIngredients } from "@/lib/api";
import type { NormalizeResult } from "@/lib/types";

export default function Home() {
  const [dish, setDish] = useState("");
  const [ingredients, setIngredients] = useState("");
  const [result, setResult] = useState<NormalizeResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      setResult(await normalizeIngredients(dish, ingredients));
    } catch (err) {
      setResult(null);
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto w-full max-w-3xl p-6 space-y-6">
      <header>
        <h1 className="text-2xl font-bold">AllerLog</h1>
        <p className="text-sm text-zinc-500">
          Enter a dish and its ingredients. Similar names are grouped into one ingredient and its
          allergen group.
        </p>
      </header>

      <IngredientForm
        dish={dish}
        ingredients={ingredients}
        loading={loading}
        onDishChange={setDish}
        onIngredientsChange={setIngredients}
        onSubmit={onSubmit}
      />

      {error && (
        <p role="alert" className="rounded bg-red-100 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      {result && <ResultsView result={result} />}
    </main>
  );
}
