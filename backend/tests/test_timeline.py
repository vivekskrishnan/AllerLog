from datetime import datetime, timedelta, timezone

import pytest

from app.models import Meal, Reaction, Symptom, timeline
from app.models.timeline import TimelineError
from app.models.timing import in_exposure_window

T0 = datetime(2026, 1, 10, 12, 0)  # naive UTC, as stored


def add_meal(session, name, at):
    m = Meal(name=name, eaten_at=at)
    session.add(m)
    session.commit()
    return m


def add_reaction(session, at, severity=3):
    hives = session.query(Symptom).filter_by(name="hives").one()
    r = Reaction(occurred_at=at, severity=severity, symptoms=[hives])
    session.add(r)
    session.commit()
    return r


# ---- exposure window (BR-15) ------------------------------------------------

@pytest.mark.parametrize("minutes,expected", [
    (29, False), (30, True), (180, True), (360, True), (361, False), (-10, False),
])
def test_window_boundaries(minutes, expected):
    assert in_exposure_window(T0, T0 + timedelta(minutes=minutes)) is expected


# ---- model ------------------------------------------------------------------

def test_empty_timeline(session):
    assert timeline.build_timeline(session) == []


def test_meals_and_reactions_interleave_newest_first(session):
    m1 = add_meal(session, "breakfast", T0)
    r1 = add_reaction(session, T0 + timedelta(hours=1))
    m2 = add_meal(session, "lunch", T0 + timedelta(hours=3))
    entries = timeline.build_timeline(session)
    assert [(e.kind, (e.meal or e.reaction).id) for e in entries] == [
        ("meal", m2.id), ("reaction", r1.id), ("meal", m1.id),
    ]


def test_reaction_lists_candidate_meals_most_recent_first(session):
    early = add_meal(session, "early", T0)
    late = add_meal(session, "late", T0 + timedelta(hours=2))
    add_reaction(session, T0 + timedelta(hours=4))
    reaction = next(e for e in timeline.build_timeline(session) if e.kind == "reaction")
    assert reaction.candidate_meal_ids == (late.id, early.id)


def test_meal_outside_window_is_not_a_candidate(session):
    add_meal(session, "too recent", T0 + timedelta(hours=7, minutes=40))  # 20 min before
    add_meal(session, "too old", T0)  # 8 h before
    add_reaction(session, T0 + timedelta(hours=8))
    reaction = next(e for e in timeline.build_timeline(session) if e.kind == "reaction")
    assert reaction.candidate_meal_ids == ()


def test_reaction_with_no_meals_is_allowed(session):  # BR-13
    add_reaction(session, T0)
    (entry,) = timeline.build_timeline(session)
    assert entry.kind == "reaction" and entry.candidate_meal_ids == ()


def test_range_filters_entries_but_keeps_earlier_candidates(session):
    meal = add_meal(session, "before range", T0)
    add_reaction(session, T0 + timedelta(hours=2))
    entries = timeline.build_timeline(session, start=T0 + timedelta(hours=1))
    assert [e.kind for e in entries] == ["reaction"]  # the meal itself is outside the range
    assert entries[0].candidate_meal_ids == (meal.id,)  # but it is still the candidate


def test_end_filter(session):
    add_meal(session, "a", T0)
    add_meal(session, "b", T0 + timedelta(hours=5))
    entries = timeline.build_timeline(session, end=T0 + timedelta(hours=1))
    assert [e.meal.name for e in entries] == ["a"]


def test_limit_keeps_newest(session):
    for i in range(5):
        add_meal(session, f"m{i}", T0 + timedelta(hours=i))
    entries = timeline.build_timeline(session, limit=2)
    assert [e.meal.name for e in entries] == ["m4", "m3"]


def test_aware_start_is_converted_to_utc(session):
    add_meal(session, "x", T0)
    tz = timezone(timedelta(hours=5))
    start = (T0 + timedelta(minutes=1)).replace(tzinfo=timezone.utc).astimezone(tz)
    assert timeline.build_timeline(session, start=start) == []


def test_start_after_end_rejected(session):
    with pytest.raises(TimelineError):
        timeline.build_timeline(session, start=T0 + timedelta(hours=1), end=T0)


# ---- API --------------------------------------------------------------------

def test_api_timeline_shape(client):
    sid = client.get("/api/symptoms").json()[0]["id"]
    now = datetime.now(timezone.utc)
    client.post("/api/meals", json={
        "dish_name": "Toast", "ingredients": "bread, butter",
        "eaten_at": (now - timedelta(hours=2)).isoformat(),
    })
    client.post("/api/reactions", json={"symptom_ids": [sid], "severity": 5, "occurred_at": now.isoformat()})
    body = client.get("/api/timeline").json()
    assert [e["kind"] for e in body] == ["reaction", "meal"]
    reaction, meal = body
    assert reaction["reaction"]["needs_medical_attention"] is True
    assert reaction["candidate_meal_ids"] == [meal["meal"]["id"]]
    assert meal["meal"]["name"] == "Toast" and meal["reaction"] is None
    assert reaction["at"].endswith("Z")


def test_api_rejects_bad_range_and_limit(client):
    r = client.get("/api/timeline", params={"start": "2026-02-01T00:00:00Z", "end": "2026-01-01T00:00:00Z"})
    assert r.status_code == 422 and "before" in r.json()["detail"]
    assert client.get("/api/timeline", params={"limit": 0}).status_code == 422
