// Model (frontend): the only place that talks to the backend.
import type { NormalizeResult } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

export async function normalizeIngredients(
  dishName: string,
  ingredients: string,
): Promise<NormalizeResult> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/normalize`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dish_name: dishName, ingredients }),
    });
  } catch {
    throw new ApiError(`Could not reach the API at ${API_URL}. Is the backend running?`);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    throw new ApiError(
      typeof detail === "string"
        ? detail
        : "Please enter a dish name and at least one ingredient.",
    );
  }
  return res.json();
}
