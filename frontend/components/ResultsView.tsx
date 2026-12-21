// View: renders a normalization result. Purely presentational.
import type { Item, NormalizeResult } from "@/lib/types";

const STATUS_STYLE: Record<Item["status"], string> = {
  resolved: "bg-green-100 text-green-800",
  suggested: "bg-amber-100 text-amber-800",
  unresolved: "bg-red-100 text-red-800",
};

export default function ResultsView({ result }: { result: NormalizeResult }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">{result.dish_name}</h2>

      <p className="text-sm">
        Allergen groups found:{" "}
        {result.allergen_groups.length ? (
          result.allergen_groups.map((g) => (
            <span key={g} className="mr-1 rounded bg-zinc-200 px-2 py-0.5 text-zinc-900">
              {g}
            </span>
          ))
        ) : (
          <span className="text-zinc-500">none</span>
        )}
      </p>

      {result.unresolved_count > 0 && (
        <p className="rounded bg-amber-100 p-3 text-sm text-amber-900">
          {result.unresolved_count} ingredient
          {result.unresolved_count > 1 ? "s were" : " was"} not recognized and not counted as
          safe.
        </p>
      )}

      <table className="w-full text-left text-sm">
        <thead className="border-b border-zinc-300 text-zinc-500">
          <tr>
            <th className="py-2">You typed</th>
            <th>Ingredient</th>
            <th>Allergen group</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {result.items.map((it, i) => (
            <tr key={i} className="border-b border-zinc-200 align-top">
              <td className="py-2">{it.raw}</td>
              <td>
                {it.canonical ? (
                  <>
                    {it.status === "suggested" && (
                      <span className="text-zinc-500">
                        {it.is_new_proposal ? "New ingredient: " : "Did you mean "}
                      </span>
                    )}
                    {it.canonical}
                    {it.is_derivative && (
                      <span className="ml-1 text-xs text-zinc-500">(derivative)</span>
                    )}
                  </>
                ) : (
                  <span className="text-zinc-500">—</span>
                )}
              </td>
              <td>{it.status === "unresolved" ? "—" : (it.allergen_group ?? "none")}</td>
              <td>
                <span className={`rounded px-2 py-0.5 text-xs ${STATUS_STYLE[it.status]}`}>
                  {it.status}
                </span>
                {it.source !== "none" && (
                  <span className="ml-2 text-xs text-zinc-500">
                    {it.source} · {Math.round(it.confidence * 100)}%
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
