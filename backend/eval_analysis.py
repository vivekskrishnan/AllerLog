r"""Measure how accurate the analysis is on simulated logs with known planted triggers.

    .venv\\Scripts\\python eval_analysis.py            # 40 fresh seeds per scenario
    .venv\\Scripts\\python eval_analysis.py --seeds 100 --first 1000

Two questions per scenario:
  1. Trigger detection: does it flag exactly the planted triggers (nothing missed, nothing extra)?
  2. Meal prediction: after fitting on the first 70% of the log, can it tell which of the
     remaining meals really caused a reaction? Scored against the simulator's hidden truth.
     `oracle` is the best ANY model could do, because even a real trigger only reacts some of
     the time: it is the honest ceiling for the accuracy column.
"""
import argparse
import math
from datetime import timedelta

from app.models.analysis import RISK_HIGH, analyze, predict
from app.models.simulation import SCENARIOS, simulate


def run(scenario, seed):
    sim = simulate(scenario, seed)

    # 1. detection on the full log
    model = analyze(sim.meals, sim.reactions, "groups", now=sim.end)
    flagged = {f for f, s in model.stats.items() if s.verdict == "likely_trigger"}
    ranked = sorted((s for s in model.stats.values() if s.exposures >= 3),
                    key=lambda s: -s.reaction_probability)
    top1 = bool(ranked) and ranked[0].name in sim.triggers

    # 2. prediction on held-out meals
    split = sim.start + (sim.end - sim.start) * 0.7
    train_m = [m for m in sim.meals if m.at <= split]
    train_r = [r for r in sim.reactions if r.at <= split]
    pm = analyze(train_m, train_r, "groups", now=split)
    tp = fp = tn = fn = otp = ofp = otn = ofn = 0
    for m in (m for m in sim.meals if m.at > split + timedelta(hours=0)):
        truth = sim.caused[m.id]
        pred = predict(pm, set(m.groups)).risk >= RISK_HIGH
        true_p = 1 - math.prod(1 - scenario.triggers.get(f, 0.0) for f in m.groups)
        orc = true_p >= RISK_HIGH
        tp += pred and truth
        fp += pred and not truth
        tn += (not pred) and (not truth)
        fn += (not pred) and truth
        otp += orc and truth
        ofp += orc and not truth
        otn += (not orc) and (not truth)
        ofn += (not orc) and truth
    return flagged, sim.triggers, top1, (tp, fp, tn, fn), (otp, ofp, otn, ofn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=40)
    ap.add_argument("--first", type=int, default=1000)
    args = ap.parse_args()

    print(f"{'scenario':58} {'exact':>6} {'prec':>6} {'recall':>6} {'top1':>6} "
          f"{'acc':>6} {'oracle':>6}")
    tot = {"exact": [], "acc": [], "oracle": []}
    for sc in SCENARIOS:
        exact = tp = fp = fn = top = 0
        a = [0, 0, 0, 0]
        o = [0, 0, 0, 0]
        for seed in range(args.first, args.first + args.seeds):
            flagged, truth, t1, pr, orc = run(sc, seed)
            exact += flagged == truth
            tp += len(flagged & truth)
            fp += len(flagged - truth)
            fn += len(truth - flagged)
            top += t1 if truth else 0
            a = [x + y for x, y in zip(a, pr)]
            o = [x + y for x, y in zip(o, orc)]
        n = args.seeds
        acc = (a[0] + a[2]) / sum(a)
        oracle = (o[0] + o[2]) / sum(o)
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        t1s = f"{top / n:6.0%}" if sc.triggers else "   n/a"
        print(f"{sc.name:58} {exact / n:6.0%} {prec:6.0%} {rec:6.0%} {t1s} {acc:6.1%} {oracle:6.1%}")
        tot["exact"].append(exact / n)
        tot["acc"].append(acc)
        tot["oracle"].append(oracle)
    print(f"\nmean exact-set {sum(tot['exact']) / len(SCENARIOS):.0%}   "
          f"mean accuracy {sum(tot['acc']) / len(SCENARIOS):.1%}   "
          f"mean oracle {sum(tot['oracle']) / len(SCENARIOS):.1%}")


if __name__ == "__main__":
    main()
