"use client";

// Controller: owns state, calls the model (lib/api), and picks what the views show.
import { FormEvent, useCallback, useEffect, useState } from "react";

import IngredientForm from "@/components/IngredientForm";
import MealList from "@/components/MealList";
import ResultsView from "@/components/ResultsView";
import ReviewQueue from "@/components/ReviewQueue";
import {
  confirmItem,
  createMeal,
  deleteMeal,
  listAllergenGroups,
  listMeals,
  listReview,
  normalizeIngredients,
  rejectItem,
  searchIngredients,
} from "@/lib/api";
import type {
  AllergenGroup,
  ConfirmPayload,
  Meal,
  NormalizeResult,
  ReviewItem,
} from "@/lib/types";

export default function Home() {
  const [dish, setDish] = useState("");
  const [ingredients, setIngredients] = useState("");
  const [eatenAt, setEatenAt] = useState("");
  const [preview, setPreview] = useState<NormalizeResult | null>(null);
  const [meals, setMeals] = useState<Meal[]>([]);
  const [review, setReview] = useState<ReviewItem[]>([]);
  const [groups, setGroups] = useState<AllergenGroup[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([listMeals(), listReview(), listAllergenGroups()])
      .then(([m, r, g]) => {
        if (cancelled) return;
        setMeals(m);
        setReview(r);
        setGroups(g);
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, []);

  // Confirming a mapping can change older meals too, so reload both lists together.
  const refreshMealsAndReview = useCallback(async () => {
    const [m, r] = await Promise.all([listMeals(), listReview()]);
    setMeals(m);
    setReview(r);
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const onPreview = () =>
    run(async () => {
      setPreview(await normalizeIngredients(dish, ingredients));
    });

  const onSave = (e: FormEvent) => {
    e.preventDefault();
    return run(async () => {
      await createMeal(dish, ingredients, eatenAt);
      await refreshMealsAndReview();
      setDish("");
      setIngredients("");
      setEatenAt("");
      setPreview(null);
    });
  };

  const onDelete = (id: number) =>
    run(async () => {
      await deleteMeal(id);
      await refreshMealsAndReview();
    });

  const onConfirm = (id: number, payload: ConfirmPayload) =>
    run(async () => {
      const res = await confirmItem(id, payload);
      await refreshMealsAndReview();
      setNotice(
        `Saved: “${res.alias}” now means ${res.canonical}.` +
          (res.also_fixed > 0
            ? ` Also fixed ${res.also_fixed} other ingredient${res.also_fixed > 1 ? "s" : ""} in your meals.`
            : ""),
      );
    });

  const onReject = (id: number) =>
    run(async () => {
      await rejectItem(id);
      setReview(await listReview());
    });

  return (
    <main className="mx-auto w-full max-w-3xl p-6 space-y-8">
      <header>
        <h1 className="text-2xl font-bold">AllerLog</h1>
        <p className="text-sm text-zinc-500">
          Log what you ate. Similar ingredient names are grouped into one ingredient and its
          allergen group.
        </p>
      </header>

      <IngredientForm
        dish={dish}
        ingredients={ingredients}
        eatenAt={eatenAt}
        busy={busy}
        onDishChange={setDish}
        onIngredientsChange={setIngredients}
        onEatenAtChange={setEatenAt}
        onPreview={onPreview}
        onSave={onSave}
      />

      {error && (
        <p role="alert" className="rounded bg-red-100 p-3 text-sm text-red-800">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded bg-green-100 p-3 text-sm text-green-800">
          {notice}
        </p>
      )}

      {preview && <ResultsView result={preview} />}

      <ReviewQueue
        items={review}
        groups={groups}
        busy={busy}
        onConfirm={onConfirm}
        onReject={onReject}
        onSearch={searchIngredients}
      />

      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Your meals</h2>
        <MealList meals={meals} onDelete={onDelete} />
      </section>
    </main>
  );
}
