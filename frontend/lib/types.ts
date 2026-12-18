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
