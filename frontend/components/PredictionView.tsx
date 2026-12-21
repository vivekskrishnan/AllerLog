// View: the risk estimate for a meal that has not been eaten yet. Presentational.
import type { Prediction } from "@/lib/types";

const LEVEL: Record<Prediction["level"], string> = {
  low: "bg-green-100 text-green-900",
  elevated: "bg-amber-100 text-amber-900",
  high: "bg-red-100 text-red-900",
};

export default function PredictionView({ p }: { p: Prediction }) {
  return (
    <div className="space-y-2 text-sm">
      <p className={`rounded p-3 ${LEVEL[p.level]}`}>
        <b>{p.level} risk</b>: about {Math.round(p.risk * 100)}% chance of a reaction 30 minutes to 6
        hours after eating this
        {p.drivers.length > 0 && (
          <>
            , driven by{" "}
            {p.drivers.map((d) => `${d.name} (${Math.round(d.probability * 100)}%)`).join(", ")}
          </>
        )}
        .
      </p>
      {p.no_data.length > 0 && (
        <p className="rounded bg-zinc-100 p-3 text-zinc-700">
          Never eaten before, so the risk is unknown (not safe): {p.no_data.join(", ")}.
        </p>
      )}
      {p.unresolved.length > 0 && (
        <p className="rounded bg-amber-100 p-3 text-amber-900">
          Not recognised and not counted as safe: {p.unresolved.join(", ")}.
        </p>
      )}
      <p className="text-xs text-zinc-500">
        Based on {p.based_on_meals} logged meals. {p.disclaimer}
      </p>
    </div>
  );
}
