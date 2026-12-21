import pytest

from app.models.normalizer import normalize


@pytest.mark.parametrize("raw,canonical,group", [
    ("Soy Lecithin", "soy lecithin", "soy"),
    ("soya lecithin", "soy lecithin", "soy"),
    ("lecithin (soy)", "soy lecithin", "soy"),
    ("soybean oil", "soybean oil", "soy"),
    ("edamame", "soy", "soy"),
    ("whey protein", "whey", "milk"),
    ("casein", "casein", "milk"),
    ("ghee", "ghee", "milk"),
    ("egg whites", "egg", "egg"),
    ("albumen", "egg", "egg"),
    ("peanut butter", "peanut", "peanut"),
    ("almond milk", "almond", "tree nut"),
    ("semolina", "wheat", "wheat"),
    ("durum", "wheat", "wheat"),
    ("tahini", "sesame", "sesame"),
    ("shrimp", "shrimp", "shellfish"),
    ("prawns", "shrimp", "shellfish"),
    ("oysters", "oyster", "mollusk"),
    ("chicken", "chicken", None),
    ("2 tbsp fresh butter", "butter", "milk"),
])
def test_plan_table(session, raw, canonical, group):
    r = normalize(raw, session)
    assert r.status == "resolved"
    assert r.canonical.name == canonical
    assert r.allergen_group_name == group


def test_exact_source(session):
    r = normalize("Soy Lecithin", session)
    assert (r.source, r.confidence) == ("exact", 1.0)
    assert r.canonical.is_derivative is True


def test_rule_stage_handles_unseen_derivative(session):
    r = normalize("whey protein isolate", session)
    assert r.source == "rule" and r.canonical.name == "whey"
    r = normalize("sodium caseinate powder", session)
    assert r.canonical.name == "casein"


def test_fuzzy_auto_accepts_typo(session):
    r = normalize("mozzarela", session)
    assert r.status == "resolved" and r.source == "fuzzy"
    assert r.canonical.name == "cheese"
    assert r.confidence >= 0.9


def test_fuzzy_mid_confidence_is_suggestion_only(session):
    r = normalize("lecithin", session)  # lecithin alone does not say its source
    assert r.status == "suggested" and r.source == "fuzzy"
    assert r.canonical.name == "soy lecithin"
    assert 0.75 <= r.confidence < 0.9


@pytest.mark.parametrize("raw,canonical", [
    ("coconut milk", "coconut"),   # not milk
    ("nutmeg", "nutmeg"),          # not a nut
    ("buckwheat", "buckwheat"),    # not wheat
    ("cocoa butter", "cocoa butter"),  # not milk
    ("shea butter", "shea butter"),
    ("water chestnut", "water chestnut"),
])
def test_false_friends_stay_ungrouped(session, raw, canonical):
    r = normalize(raw, session)
    assert r.canonical.name == canonical
    assert r.allergen_group_name is None


def test_unknown_is_unresolved_not_safe(session):
    r = normalize("dragonfruit zest", session)
    assert r.status == "unresolved" and r.canonical is None and r.confidence == 0.0


def test_empty_input_unresolved(session):
    assert normalize("   ", session).status == "unresolved"


def test_short_strings_skip_fuzzy(session):
    assert normalize("xyz", session).status == "unresolved"


# --- Stage 5: LLM fallback -------------------------------------------------

from app.models import llm  # noqa: E402


def test_llm_is_off_by_default(session, monkeypatch):
    monkeypatch.setattr(llm, "classify_ingredient", lambda *a: pytest.fail("LLM called"))
    assert normalize("zzzqx paste", session).status == "unresolved"


def test_llm_guess_is_only_a_suggestion(session, monkeypatch):
    monkeypatch.setattr(llm, "classify_ingredient", lambda c, names, groups=None: llm.LlmGuess(0.85, canonical="peanut"))
    r = normalize("zzqx paste", session, use_llm=True)
    assert (r.status, r.source, r.allergen_group_name) == ("suggested", "llm", "peanut")


def test_llm_low_confidence_or_none_stays_unresolved(session, monkeypatch):
    monkeypatch.setattr(llm, "classify_ingredient", lambda c, names, groups=None: llm.LlmGuess(0.3, canonical="peanut"))
    assert normalize("zzqx paste", session, use_llm=True).status == "unresolved"
    monkeypatch.setattr(llm, "classify_ingredient", lambda c, names, groups=None: None)
    assert normalize("zzqx paste", session, use_llm=True).status == "unresolved"


def test_llm_does_not_run_when_earlier_stage_resolves(session, monkeypatch):
    monkeypatch.setattr(llm, "classify_ingredient", lambda *a: pytest.fail("LLM called"))
    assert normalize("whey protein", session, use_llm=True).status == "resolved"


def test_llm_disabled_without_key(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    assert llm.classify_ingredient("zzqx paste", ["peanut"]) is None
