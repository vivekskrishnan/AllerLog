r"""Fill a SEPARATE demo database with simulated meals and reactions (planted trigger: soy).

    .venv\Scripts\python demo_data.py
    $env:ALLERLOG_DB_URL = "sqlite:///./demo.db"; .venv\Scripts\python -m uvicorn app.main:app

Never touches allerlog.db and never deletes anything: it refuses to run if demo.db already
exists (delete that file yourself to regenerate). demo.db is gitignored (*.db).
"""
import os
import sys
from pathlib import Path

DB = "sqlite:///./demo.db"
os.environ["ALLERLOG_DB_URL"] = DB  # must be set before app.db is imported

from sqlalchemy.orm import Session  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.models import Meal, MealIngredient  # noqa: E402
from app.models.normalizer import normalize  # noqa: E402
from app.models.reaction import Reaction, Symptom  # noqa: E402
from app.models.simulation import Scenario, simulate  # noqa: E402
from app.seed import seed  # noqa: E402

# Simulation features are group names; log a real ingredient for each.
INGREDIENT = {"tree nut": "almond", "shellfish": "shrimp", "sesame": "sesame seed"}


def populate(session: Session, seed_no: int = 7):
    """Add simulated meals and reactions. Only ever adds rows."""
    sim = simulate(Scenario("demo", {"soy": 0.75}, days=75), seed_no)
    seed(session)
    symptoms = list(session.query(Symptom).filter(Symptom.name.in_(["hives", "nausea", "itching"])))
    for m in sim.meals:
        meal = Meal(name="Dinner", eaten_at=m.at)
        for food in sorted(m.groups):
            raw = INGREDIENT.get(food, food)
            r = normalize(raw, session)
            meal.ingredients.append(MealIngredient(
                raw_text=raw, canonical_id=r.canonical.id if r.canonical else None,
                status=r.status, confidence=r.confidence))
        session.add(meal)
    for r in sim.reactions:
        session.add(Reaction(occurred_at=r.at, severity=r.severity,
                             symptoms=symptoms[: 1 + r.severity % 3]))
    session.commit()
    return sim


def main(seed_no: int = 7) -> None:
    if not str(engine.url.database).endswith("demo.db"):
        sys.exit(f"Refusing to run: expected demo.db, got {engine.url}")
    if Path("demo.db").exists():
        sys.exit("demo.db already exists. Delete it yourself if you want a fresh one.")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as session:
        sim = populate(session, seed_no)
    print(f"demo.db ready: {len(sim.meals)} meals, {len(sim.reactions)} reactions, trigger: soy")


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
