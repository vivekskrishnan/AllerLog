// Model (frontend): shapes of the data the API returns.
export type Status = "resolved" | "suggested" | "unresolved";

export type Item = {
  raw: string;
  cleaned: string;
  status: Status;
  source: string;
  confidence: number;
  canonical: string | null;
  allergen_group: string | null;
  is_derivative: boolean;
};

export type NormalizeResult = {
  dish_name: string;
  items: Item[];
  allergen_groups: string[];
  unresolved_count: number;
};

export type MealIngredient = {
  id: number;
  raw: string;
  canonical: string | null;
  allergen_group: string | null;
  is_derivative: boolean;
  status: Status;
  confidence: number;
};

export type Meal = {
  id: number;
  name: string;
  eaten_at: string; // ISO 8601, UTC
  ingredients: MealIngredient[];
  allergen_groups: string[];
  unresolved_count: number;
};

export type IngredientOption = {
  id: number;
  name: string;
  allergen_group: string | null;
  is_derivative: boolean;
};

export type AllergenGroup = { id: number; name: string };

export type ReviewItem = {
  id: number; // meal_ingredient id
  raw: string;
  status: "suggested" | "unresolved";
  confidence: number;
  suggestion: IngredientOption | null;
  meal_id: number;
  meal_name: string;
  eaten_at: string;
};

/** Empty = accept the current suggestion. Otherwise one of the two fields. */
export type ConfirmPayload = {
  canonical_id?: number;
  new_ingredient?: { name: string; allergen_group_id: number | null };
};

export type ConfirmResult = { alias: string; canonical: string; also_fixed: number };

export type Symptom = { id: number; name: string };

export type Reaction = {
  id: number;
  occurred_at: string; // ISO 8601, UTC
  severity: number; // 1 (mild) to 5 (severe)
  notes: string | null;
  symptoms: Symptom[];
  needs_medical_attention: boolean; // BR-14, decided by the backend
};
