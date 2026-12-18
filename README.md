# AllerLog

Allergy logging app: log meals and reactions, then find likely allergen triggers. See [PLAN.md](PLAN.md).

## Run (one command)

    npm install            # first time only, from the repo root
    npm run dev

Starts the API (http://localhost:8000, docs at /docs) and the web app (http://localhost:3000) together.
`Ctrl+C` stops both.

Tests: `npm test`

The SQLite DB (`backend/allerlog.db`) is created and seeded on first start.
The `dev:api` script uses Windows paths (`.venv\Scripts`).
