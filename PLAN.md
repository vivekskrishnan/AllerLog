# AllerLog: Project Plan

Full-stack allergy logging app. Users log meals and reactions; the app analyzes them to pinpoint potential allergen triggers.

**Stack:** Python 3.12, FastAPI, SQLAlchemy, SQLite, Next.js (TypeScript), Gemini API (`google-genai`) for AI features.
**Layout:** monorepo, `backend/` and `frontend/`.
**Goal for today:** base functionality plus some AI tinkering. Not polished; internship-ready.

> Not medical advice. This tool surfaces statistical patterns, not diagnoses.

---

## Architecture: MVC

| Layer | Backend (`backend/app/`) | Frontend (`frontend/`) |
|---|---|---|
| **Model**: data and business logic | `models/`: ORM tables (`ingredient.py`) and domain logic (`normalizer.py`, `text.py`); `seed.py`, `db.py` | `lib/`: `api.ts` (the only code that calls the backend), `types.ts` |
| **View**: how data is presented | `views/`: Pydantic request/response shapes and presenters that turn model results into JSON | `components/`: presentational React components (no business logic) |
| **Controller**: request handling | `controllers/`: thin FastAPI routers. Validate input, call the model, return a view | `app/page.tsx`: owns state, calls `lib/api`, chooses which views to render |

Rules of the layering:
- Controllers contain no business logic. If a rule from the Business Rules section is being enforced, it lives in `models/`.
- Models never import from `controllers/` or `views/`.
- Views only format; they do not query the database.
- `main.py` is wiring only (lifespan, CORS, router registration).
- New feature = new model file, new view file, new controller file (plus a page and components on the frontend).

---

## Phases

### Phase 0: Setup (~20 min)
- Monorepo with `backend/` (venv; fastapi, uvicorn, sqlalchemy, pydantic, pytest, rapidfuzz) and `frontend/` (Next.js, TypeScript, Tailwind).
- `.gitignore`: venv, `.env`, `*.db`, `node_modules`, `.next`.
- Health-check endpoint reachable from the frontend (CORS configured).

### Phase 1: Ingredient normalization pipeline (start here)
The foundation. Analysis is only as good as the ingredient grouping, since "soy lecithin" and "soybean oil" must count as exposure to the same thing. See the full spec below.
- Seed data: allergen groups, canonical ingredients, aliases.
- Deterministic normalizer (clean, exact alias match, fuzzy match, unresolved queue).
- Unit tests driven by a table of input to expected output.
- LLM fallback is stubbed behind an interface and implemented in Phase 5.

### Phase 2: Data model and API (~1.5 hr)
- Tables: `meals`, `meal_ingredients`, `reactions` (plus the ingredient tables from Phase 1).
- CRUD endpoints for meals and reactions; ingredient search/autocomplete.
- Meal creation runs raw ingredient text through the normalizer.
- Seed script generating fake data with a planted trigger plus noise, so analysis can be tested.
- pytest coverage on endpoints.

### Phase 3: Frontend core (~2 hr)
- Log page: meal form (free-text ingredients, normalized preview) and reaction form (symptoms, severity 1-5, time).
- Timeline page: meals and reactions interleaved chronologically.
- Edit/delete. Plain styling.
- Review queue for unresolved ingredients (user picks a canonical match or creates one).

### Phase 4: Statistical analysis, no AI (~1.5 hr)
- Per allergen group and per canonical ingredient: exposures, reactions within the window, reaction rate, baseline rate, lift, confidence flag.
- `GET /api/analysis` plus an Insights page (ranked table or bar chart).
- Test: the planted trigger from the seed data ranks first.

### Phase 5: Gemini integration (~1.5 hr)
- Ingredient extraction: free-text meal ("chicken pad thai") to structured ingredient list (Pydantic structured output).
- Normalizer LLM fallback: classify unresolved terms into an existing canonical ingredient or propose a new one.
- Insight summary: send Phase 4 stats to Gemini for a plain-language summary, confounders, and elimination-diet suggestions.
- Graceful degradation when rate-limited or the key is missing.
- Free-tier note: prompts may be used by Google for model improvement. Use seed/fake data for demos.

### Phase 6: Wrap-up (if time)
README with architecture diagram and screenshots, Docker Compose, optional auth, deployment.

---

## Ingredient Normalization Pipeline

### Goal
Map any raw ingredient string a user types to one **canonical ingredient**, and map each canonical ingredient to at most one **allergen group**. Example: `soy lecithin`, `soya lecithin`, `lecithin (soy)`, `soybean oil` all resolve to canonical `soy` (or a derivative of it) and allergen group `soy`.

### Three-level model
```
raw text  ->  canonical ingredient  ->  allergen group
"Soy Lecithin"   soy lecithin            soy
"whey protein"   whey                    milk
"chicken"        chicken                 (none)
```
- **Allergen group:** a top-level trigger category (see Business Rules). Analysis runs at this level and at the canonical level.
- **Canonical ingredient:** the normalized unit of exposure. May belong to a group or to none.
- **Alias:** a raw string known to mean a canonical ingredient.

### Pipeline stages
Each stage runs only if the previous one did not resolve the input.

1. **Clean**
   - Lowercase, trim, collapse whitespace.
   - Strip punctuation, quantities and units ("2 tbsp"), and parenthetical notes that are not allergen info.
   - Pull allergen info out of parentheses: `lecithin (soy)` becomes `soy lecithin`.
   - Singularize ("peanuts" becomes "peanut"). Normalize spelling variants ("soya", "soybean", "soy bean").
2. **Exact alias match:** look up the cleaned string in `ingredient_aliases`. Confidence 1.0.
3. **Token/derivative rules:** if the string contains a known allergen keyword or derivative term (e.g. `casein`, `whey`, `ghee`, `albumen`), resolve per the derivative table. Confidence 0.95.
4. **Fuzzy match:** `rapidfuzz` against all aliases. Accept at score >= 90 automatically (confidence = score/100). Scores 75-89 are *suggestions* that need user confirmation. Below 75 is unresolved.
5. **LLM fallback (Phase 5):** Gemini classifies against the list of canonical ingredients. Results are marked `source=llm` and need user confirmation before being saved as an alias.
6. **Unresolved queue:** store the raw string with status `unresolved`. The user resolves it in the UI.

### Data model
| Table | Columns |
|---|---|
| `allergen_groups` | `id`, `name` (unique), `description` |
| `canonical_ingredients` | `id`, `name` (unique), `allergen_group_id` (nullable FK), `is_derivative` (bool) |
| `ingredient_aliases` | `id`, `alias` (unique, cleaned form), `canonical_id` FK, `source` (`seed`/`fuzzy`/`llm`/`user`), `confidence`, `confirmed` (bool) |
| `meal_ingredients` | `id`, `meal_id` FK, `raw_text`, `canonical_id` (nullable FK), `status` (`resolved`/`suggested`/`unresolved`), `confidence` |

Always keep `raw_text` so normalization can be re-run when aliases improve.

### Interface
```python
@dataclass
class NormalizationResult:
    raw: str
    cleaned: str
    canonical_id: int | None
    allergen_group_id: int | None
    status: Literal["resolved", "suggested", "unresolved"]
    confidence: float
    source: Literal["exact", "rule", "fuzzy", "llm", "none"]

def normalize(raw: str, session) -> NormalizationResult: ...
```
The pipeline is pure and deterministic through stage 4, which makes it easy to test.

### Seed examples (test table)
| Input | Canonical | Group |
|---|---|---|
| `Soy Lecithin` | soy lecithin | soy |
| `soya lecithin` | soy lecithin | soy |
| `lecithin (soy)` | soy lecithin | soy |
| `soybean oil` | soybean oil | soy |
| `edamame` | soy | soy |
| `whey protein` | whey | milk |
| `casein` | casein | milk |
| `ghee` | ghee | milk |
| `egg whites` / `albumen` | egg | egg |
| `peanut butter` | peanut | peanut |
| `almond milk` | almond | tree nut |
| `semolina` / `durum` | wheat | wheat |
| `tahini` | sesame | sesame |
| `shrimp` / `prawns` | shrimp | shellfish |
| `chicken` | chicken | (none) |

---

## Business Rules

### Allergen groups
BR-1. Groups follow the major allergens (FDA's nine): **milk, egg, fish, shellfish (crustaceans), tree nuts, peanut, wheat, soy, sesame**. Additional groups (e.g. mustard, celery, sulfites, gluten as separate from wheat) may be added as data, not code.

BR-2. An ingredient belongs to **at most one** allergen group. (Cross-contamination and "may contain" labels are out of scope for v1.)

BR-3. Peanut is separate from tree nuts (it is a legume). Do not merge them.

BR-4. Shellfish covers crustaceans (shrimp, crab, lobster). Mollusks (clams, oysters, squid) go in a separate `mollusk` group, because many people react to one and not the other. Keep them separate so analysis can distinguish them.

### Normalization
BR-5. Derivatives map to their source allergen: whey, casein, ghee, butter, and lactose map to milk; albumen and meringue map to egg; semolina, durum, and spelt map to wheat; tahini maps to sesame; lecithin follows its stated source.

BR-6. Highly refined derivatives (e.g. soybean oil, soy lecithin) are mapped to the source group but flagged `is_derivative = true`. Many people tolerate them, so the analysis can optionally exclude or separate derivatives. The default includes them.

BR-7. **False friends are never merged by fuzzy match.** Examples: coconut is not a tree nut for v1 grouping (keep as its own non-grouped canonical, configurable), nutmeg is not a nut, buckwheat is not wheat, cocoa butter and shea butter are not milk, and water chestnut is not a tree nut. These are pinned as explicit aliases so fuzzy matching cannot misassign them.

BR-8. Unresolved ingredients **never silently count as safe**. They are surfaced to the user, and excluded from allergen-group analysis until resolved (the UI shows how many are pending).

BR-9. LLM-proposed or fuzzy-suggested matches (below the auto-accept threshold) require user confirmation before becoming permanent aliases. User confirmation sets `confirmed = true`, which is trusted from then on.

BR-10. Normalization is re-runnable. Changing aliases may re-resolve past `meal_ingredients` from `raw_text`; user-confirmed resolutions are never overwritten.

### Meals and reactions
BR-11. A meal has a timestamp (when eaten), an optional description, and one or more ingredients.

BR-12. A reaction has a timestamp (when symptoms began), one or more symptoms, and a severity from 1 (mild) to 5 (severe, emergency).

BR-13. Timestamps cannot be in the future. Reactions may occur before any logged meal (they simply have no candidate triggers).

BR-14. Severity 5 reactions show an on-screen notice to seek medical care. The app never gives emergency advice beyond that.

### Analysis (Phase 4)
BR-15. **Exposure window:** a reaction is attributed to a meal if it began between 0.5 hr and 6 hr after the meal (configurable defaults).

BR-16. If several meals fall in the window, each candidate allergen group in those meals receives credit. Credit is not split.

BR-17. Metrics per group: exposures (meals containing it), reactions-following (exposures with at least one reaction in the window), reaction rate, baseline rate (meals *without* it followed by a reaction), and lift = rate / baseline.

BR-18. **Minimum data:** a group needs at least 3 exposures to be ranked. Below that it is shown as "insufficient data". Groups with fewer than 5 exposures carry a low-confidence flag.

BR-19. Results are correlations, never diagnoses. UI and LLM output must say so.

### AI (Phase 5)
BR-20. The LLM may extract and classify ingredients and summarize statistics. It must not invent exposures, reactions, or numbers. Its summary is grounded in the analysis output passed to it.

BR-21. AI features degrade gracefully: if the API key is missing or rate-limited, the app still works with manual and deterministic behavior.

BR-22. No personally identifying information is sent to Gemini; only ingredient strings and aggregate statistics.

---

## Open Questions
- Resume bullet: paste it here and cross-check features against it.
- Default window (0.5-6 hr) acceptable, or should it vary by symptom type?
- Coconut: separate non-allergen ingredient (current rule) or tree-nut group?
- Auth: single default user for now; add JWT only if time allows.
