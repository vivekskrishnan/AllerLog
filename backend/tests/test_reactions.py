from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db import Base, make_engine
from app.models import Reaction, Symptom, reaction_logging
from app.models.errors import NotFound
from app.models.reaction_logging import ReactionError
from app.seed import SYMPTOMS, seed


def ids(session, *names):
    return [session.query(Symptom).filter_by(name=n).one().id for n in names]


def sym(client, *names):
    by_name = {s["name"]: s["id"] for s in client.get("/api/symptoms").json()}
    return [by_name[n] for n in names]


def make(client, symptoms=("hives",), severity=3, **extra):
    return client.post("/api/reactions", json={"symptom_ids": sym(client, *symptoms), "severity": severity, **extra})


def iso(dt):
    return dt.isoformat()


# ---- model-level rules ------------------------------------------------------

def test_create_stores_reaction_with_sorted_symptoms(session):
    r = reaction_logging.create_reaction(session, ids(session, "vomiting", "hives", "nausea"), 4, notes="  after lunch ")
    assert r.severity == 4 and r.notes == "after lunch"
    assert [s.name for s in r.symptoms] == ["hives", "nausea", "vomiting"]


def test_blank_notes_become_none(session):
    r = reaction_logging.create_reaction(session, ids(session, "hives"), 2, notes="   ")
    assert r.notes is None


def test_occurred_at_defaults_to_now(session):
    from app.models.timing import utcnow
    before = utcnow()
    r = reaction_logging.create_reaction(session, ids(session, "hives"), 2)
    assert before <= r.occurred_at <= utcnow()


def test_aware_time_converted_to_utc(session):
    tz = timezone(timedelta(hours=5))
    local = datetime.now(tz) - timedelta(hours=1)
    r = reaction_logging.create_reaction(session, ids(session, "hives"), 2, occurred_at=local)
    assert r.occurred_at == local.astimezone(timezone.utc).replace(tzinfo=None)


def test_future_time_rejected(session):  # BR-13
    with pytest.raises(ReactionError, match="Reaction time can't be in the future"):
        reaction_logging.create_reaction(session, ids(session, "hives"), 2,
                                         occurred_at=datetime.now(timezone.utc) + timedelta(hours=2))
    assert session.query(Reaction).count() == 0


def test_small_clock_skew_tolerated(session):
    reaction_logging.create_reaction(session, ids(session, "hives"), 2,
                                     occurred_at=datetime.now(timezone.utc) + timedelta(seconds=20))


@pytest.mark.parametrize("severity", [0, 6, -1, 100])
def test_severity_out_of_range(session, severity):  # BR-12
    with pytest.raises(ReactionError, match="between 1"):
        reaction_logging.create_reaction(session, ids(session, "hives"), severity)
    assert session.query(Reaction).count() == 0


def test_needs_at_least_one_symptom(session):
    with pytest.raises(ReactionError, match="at least one symptom"):
        reaction_logging.create_reaction(session, [], 3)


def test_duplicate_symptom_rejected(session):
    hives = ids(session, "hives")[0]
    with pytest.raises(ReactionError, match="only be listed once"):
        reaction_logging.create_reaction(session, [hives, hives], 3)


def test_unknown_symptom_is_not_found(session):
    with pytest.raises(NotFound):
        reaction_logging.create_reaction(session, ids(session, "hives") + [9999], 3)
    assert session.query(Reaction).count() == 0


def test_notes_length_limit(session):
    with pytest.raises(ReactionError, match="at most 500"):
        reaction_logging.create_reaction(session, ids(session, "hives"), 3, notes="x" * 501)


@pytest.mark.parametrize("severity,flag", [(1, False), (4, False), (5, True)])
def test_medical_attention_flag(session, severity, flag):  # BR-14
    r = reaction_logging.create_reaction(session, ids(session, "hives"), severity)
    assert reaction_logging.needs_medical_attention(r) is flag


def test_severity_check_constraint_in_database(session):
    session.add(Reaction(occurred_at=datetime(2026, 1, 1), severity=9))
    with pytest.raises(IntegrityError):
        session.commit()


def test_delete_removes_links_but_keeps_symptoms(session):
    r = reaction_logging.create_reaction(session, ids(session, "hives", "nausea"), 3)
    assert session.execute(text("SELECT COUNT(*) FROM reaction_symptoms")).scalar() == 2
    assert reaction_logging.delete_reaction(session, r.id) is True
    assert session.execute(text("SELECT COUNT(*) FROM reaction_symptoms")).scalar() == 0
    assert session.query(Symptom).count() == len(SYMPTOMS)
    assert reaction_logging.delete_reaction(session, r.id) is False


def test_symptom_seed_idempotent_with_autoflush_off(tmp_path):
    """Regression guard: seeding must work twice using the app's session settings."""
    engine = make_engine(f"sqlite:///{tmp_path / 's.db'}")
    Base.metadata.create_all(engine)
    Make = sessionmaker(bind=engine, autoflush=False)
    for _ in range(2):
        with Make() as s:
            seed(s)
    with Make() as s:
        assert s.query(Symptom).count() == len(SYMPTOMS)


# ---- API --------------------------------------------------------------------

def test_symptoms_endpoint(client):
    names = [s["name"] for s in client.get("/api/symptoms").json()]
    assert names == sorted(SYMPTOMS) and "hives" in names


def test_create_and_list(client):
    res = make(client, ("hives", "itching"), 3, notes="after peanuts?")
    assert res.status_code == 201
    body = res.json()
    assert body["severity"] == 3 and body["notes"] == "after peanuts?"
    assert [s["name"] for s in body["symptoms"]] == ["hives", "itching"]
    assert body["needs_medical_attention"] is False
    assert body["occurred_at"].endswith("Z") or body["occurred_at"].endswith("+00:00")
    listed = client.get("/api/reactions").json()
    assert [r["id"] for r in listed] == [body["id"]]


def test_severity_five_flags_medical_attention(client):
    assert make(client, severity=5).json()["needs_medical_attention"] is True
    assert make(client, severity=4).json()["needs_medical_attention"] is False


def test_list_is_newest_occurrence_first(client):
    now = datetime.now(timezone.utc)
    make(client, severity=1, occurred_at=iso(now - timedelta(hours=5)))
    make(client, severity=2, occurred_at=iso(now - timedelta(hours=9)))
    make(client, severity=3, occurred_at=iso(now - timedelta(hours=1)))
    assert [r["severity"] for r in client.get("/api/reactions").json()] == [3, 1, 2]


def test_offset_time_round_trips_as_utc(client):
    sent = datetime(2026, 12, 17, 12, 0, tzinfo=timezone(timedelta(hours=-8)))
    got = make(client, occurred_at=iso(sent)).json()["occurred_at"]
    assert datetime.fromisoformat(got.replace("Z", "+00:00")) == sent


def test_pagination(client):
    for _ in range(3):
        make(client)
    assert len(client.get("/api/reactions?limit=2").json()) == 2
    assert len(client.get("/api/reactions?limit=2&offset=2").json()) == 1
    assert client.get("/api/reactions?limit=0").status_code == 422
    assert client.get("/api/reactions?limit=201").status_code == 422


def test_validation_errors_have_readable_messages(client):
    hives = sym(client, "hives")
    future = iso(datetime.now(timezone.utc) + timedelta(days=1))
    cases = [
        ({"symptom_ids": hives, "severity": 0}, 422, "between 1"),
        ({"symptom_ids": hives, "severity": 6}, 422, "between 1"),
        ({"symptom_ids": [], "severity": 3}, 422, "at least one symptom"),
        ({"symptom_ids": hives * 2, "severity": 3}, 422, "only be listed once"),
        ({"symptom_ids": hives, "severity": 3, "occurred_at": future}, 422, "future"),
        ({"symptom_ids": hives, "severity": 3, "notes": "x" * 501}, 422, "at most 500"),
        ({"symptom_ids": [9999], "severity": 3}, 404, "not found"),
    ]
    for payload, status, fragment in cases:
        res = client.post("/api/reactions", json=payload)
        assert res.status_code == status, payload
        assert fragment in res.json()["detail"], payload
    assert client.get("/api/reactions").json() == []  # nothing saved


def test_malformed_requests(client):
    for payload in [{}, {"severity": 3}, {"symptom_ids": [1]}, {"symptom_ids": ["a"], "severity": 3},
                    {"symptom_ids": [1], "severity": 3, "occurred_at": "not a date"},
                    {"symptom_ids": list(range(1, 32)), "severity": 3}]:
        assert client.post("/api/reactions", json=payload).status_code == 422, payload


def test_delete(client):
    rid = make(client).json()["id"]
    assert client.delete(f"/api/reactions/{rid}").status_code == 204
    assert client.get("/api/reactions").json() == []
    assert client.delete(f"/api/reactions/{rid}").status_code == 404
