// View: ranked trigger table for one level (allergen groups or ingredients). Presentational.
import type { FeatureResult, Verdict } from "@/lib/types";

const VERDICT: Record<Verdict, { label: string; style: string }> = {
  likely_trigger: { label: "likely trigger", style: "bg-red-100 text-red-800" },
  possible: { label: "possible", style: "bg-amber-100 text-amber-800" },
  unlikely: { label: "unlikely", style: "bg-green-100 text-green-800" },
  insufficient_data: { label: "not enough data", style: "bg-zinc-100 text-zinc-600" },
};

const pct = (x: number) => `${Math.round(x * 100)}%`;

export default function InsightsTable({ rows, title }: { rows: FeatureResult[]; title: string }) {
  if (rows.length === 0) return null;
  return (
    <section className="space-y-2">
      <h2 className="text-lg font-semibold">{title}</h2>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-zinc-300 text-zinc-500">
            <tr>
              <th className="py-2">Food</th>
              <th>Verdict</th>
              <th title="Estimated chance a reaction follows eating it, after accounting for the other foods in the same meals">
                Reaction chance
              </th>
              <th>Eaten</th>
              <th title="Times eaten that were followed by a reaction 30 min to 6 h later">
                Followed by reaction
              </th>
              <th title="Reaction rate when eaten divided by the rate when not eaten">Lift</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const v = VERDICT[r.verdict];
              return (
                <tr key={r.name} className="border-b border-zinc-200 align-top">
                  <td className="py-2">
                    <span className="font-medium">{r.name}</span>
                    {r.eaten_with.length > 0 && (
                      <span className="block text-xs text-zinc-500">
                        always eaten with {r.eaten_with.join(", ")}, so they can&apos;t be told apart
                      </span>
                    )}
                  </td>
                  <td>
                    <span className={`rounded px-2 py-0.5 text-xs ${v.style}`}>{v.label}</span>
                    {r.confidence && (
                      <span className="ml-1 text-xs text-zinc-500">{r.confidence} confidence</span>
                    )}
                  </td>
                  <td>{r.verdict === "insufficient_data" ? "—" : pct(r.reaction_probability)}</td>
                  <td>{r.exposures}×</td>
                  <td>
                    {r.reactions_following} ({pct(r.rate)})
                  </td>
                  <td>{r.lift ?? "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
