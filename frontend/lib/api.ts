// Model (frontend): the only place that talks to the backend.
import type {
  Analysis,
  AllergenGroup,
  ConfirmPayload,
  ConfirmResult,
  IngredientOption,
  Meal,
  NormalizeResult,
  Prediction,
  Reaction,
  ReviewItem,
  TimelineEntry,
  Symptom,
} from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

const FALLBACK_MESSAGE = "Please enter a dish name and at least one ingredient.";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError(`Could not reach the API at ${API_URL}. Is the backend running?`);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    throw new ApiError(typeof detail === "string" ? detail : FALLBACK_MESSAGE);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

/** Preview only: nothing is saved. */
export function normalizeIngredients(dishName: string, ingredients: string) {
  return request<NormalizeResult>(
    "/api/normalize",
    json("POST", { dish_name: dishName, ingredients }),
  );
}

/** `eatenAt` is a datetime-local value ("2026-12-18T12:30"); empty means now. */
export function createMeal(dishName: string, ingredients: string, eatenAt: string) {
  return request<Meal>(
    "/api/meals",
    json("POST", {
      dish_name: dishName,
      ingredients,
      eaten_at: eatenAt ? new Date(eatenAt).toISOString() : null,
    }),
  );
}

export function listMeals() {
  return request<Meal[]>("/api/meals");
}

export function deleteMeal(id: number) {
  return request<void>(`/api/meals/${id}`, { method: "DELETE" });
}

export function listReview() {
  return request<ReviewItem[]>("/api/review");
}

export function confirmItem(id: number, payload: ConfirmPayload) {
  return request<ConfirmResult>(`/api/review/${id}/confirm`, json("POST", payload));
}

export function rejectItem(id: number) {
  return request<ReviewItem>(`/api/review/${id}/reject`, { method: "POST" });
}

export function searchIngredients(q: string) {
  return request<IngredientOption[]>(`/api/ingredients?q=${encodeURIComponent(q)}&limit=8`);
}

export function listAllergenGroups() {
  return request<AllergenGroup[]>("/api/allergen-groups");
}

export function listSymptoms() {
  return request<Symptom[]>("/api/symptoms");
}

export function listReactions() {
  return request<Reaction[]>("/api/reactions");
}

/** `occurredAt` is a datetime-local value; empty means now. */
export function createReaction(
  symptomIds: number[],
  severity: number,
  occurredAt: string,
  notes: string,
) {
  return request<Reaction>(
    "/api/reactions",
    json("POST", {
      symptom_ids: symptomIds,
      severity,
      occurred_at: occurredAt ? new Date(occurredAt).toISOString() : null,
      notes: notes.trim() || null,
    }),
  );
}

export function deleteReaction(id: number) {
  return request<void>(`/api/reactions/${id}`, { method: "DELETE" });
}

export function getTimeline() {
  return request<TimelineEntry[]>("/api/timeline");
}

export function getAnalysis() {
  return request<Analysis>("/api/analysis");
}

export function predictMeal(ingredients: string) {
  return request<Prediction>("/api/analysis/predict", json("POST", { ingredients }));
}
