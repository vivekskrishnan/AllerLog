// View: the "Needs review" panel. Purely presentational; renders one card per pending item.
import ReviewCard from "@/components/ReviewCard";
import type { AllergenGroup, ConfirmPayload, IngredientOption, ReviewItem } from "@/lib/types";

type Props = {
  items: ReviewItem[];
  groups: AllergenGroup[];
  busy: boolean;
  onConfirm: (id: number, payload: ConfirmPayload) => void;
  onReject: (id: number) => void;
  onSearch: (q: string) => Promise<IngredientOption[]>;
};

export default function ReviewQueue({ items, ...rest }: Props) {
  if (items.length === 0) return null;
  return (
    <section className="space-y-3">
      <h2 className="flex items-center gap-2 text-lg font-semibold">
        Needs review
        <span className="rounded-full bg-amber-200 px-2 text-sm text-amber-900">{items.length}</span>
      </h2>
      <p className="text-sm text-zinc-500">
        These ingredients aren&rsquo;t counted yet. Confirm a match and it&rsquo;s remembered, and
        older meals with the same text are fixed too.
      </p>
      <ul className="space-y-2">
        {items.map((it) => (
          <ReviewCard key={it.id} item={it} {...rest} />
        ))}
      </ul>
    </section>
  );
}
