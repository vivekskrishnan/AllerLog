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
  is_new_proposal: boolean; // AI proposes creating this ingredient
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
  is_new_proposal: boolean;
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

/** A new ingredient (and maybe a new group) the AI suggests creating. */
export type Proposal = { name: string; allergen_group: string | null; is_derivative: boolean };

export type ReviewItem = {
  id: number; // meal_ingredient id
  raw: string;
  status: "suggested" | "unresolved";
  confidence: number;
  suggestion: IngredientOption | null;
  proposal: Proposal | null;
  meal_id: number;
  meal_name: string;
  eaten_at: string;
};

/** Empty = accept the current suggestion. Otherwise one of the two fields. */
export type ConfirmPayload = {
  canonical_id?: number;
  new_ingredient?: {
    name: string;
    allergen_group_id?: number | null;
    allergen_group_name?: string | null;
  };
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

/** One row of the timeline: a meal or a reaction, newest first. */
export type TimelineEntry = {
  kind: "meal" | "reaction";
  at: string; // ISO 8601, UTC
  meal: Meal | null; // set when kind === "meal"
  reaction: Reaction | null; // set when kind === "reaction"
  candidate_meal_ids: number[]; // reactions only: meals 0.5-6 h before (BR-15)
};

export type Verdict = "likely_trigger" | "possible" | "unlikely" | "insufficient_data";

export type FeatureResult = {
  name: string;
  verdict: Verdict;
  confidence: "low" | "medium" | "high" | null;
  reaction_probability: number; // model estimate: chance a reaction follows eating it
  exposures: number;
  reactions_following: number;
  rate: number;
  baseline_rate: number;
  lift: number | null;
  mean_severity: number | null;
  q_value: number | null;
  eaten_with: string[];
};

export type Analysis = {
  summary: {
    meals: number;
    reactions: number;
    observed_days: number;
    baseline_reactions_per_week: number;
    pending_meals: number;
    ready: boolean;
  };
  groups: FeatureResult[];
  ingredients: FeatureResult[];
  disclaimer: string;
};

export type Prediction = {
  risk: number;
  level: "low" | "elevated" | "high";
  drivers: { name: string; probability: number }[];
  no_data: string[];
  unresolved: string[];
  background: number;
  based_on_meals: number;
  disclaimer: string;
};
