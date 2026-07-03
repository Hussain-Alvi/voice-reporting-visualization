# Report Console — Text-to-Report MVP

A working prototype of the text-based reporting pipeline from the MVP scope
document, with voice removed for now:

```
User text query → Groq LLM (report matching + filter extraction)
                → predefined SQL query execution
                → Groq LLM (report summary)
                → Plotly chart + table + summary in the browser
```

The LLM never writes or sees raw SQL — it only picks a `report_id` from an
approved catalog and extracts filter values. This matches the "no
unrestricted NL-to-SQL" requirement in section 5 and 8 of the scope doc.

## What's included

- **`backend/reports.py`** — the report catalog. Each entry has a fixed,
  pre-approved SQL template with named parameters (`:date_from`, `:region`,
  etc.) and a list of `allowed_filters`. **This is where you plug in your
  own predefined SQL queries** — one entry per report, 60–70 for the full
  scope.
- **`backend/llm.py`** — Groq wrapper. One call matches the query to a
  `report_id` and extracts filters (constrained to that report's
  `allowed_filters` only); a second call summarizes the resulting data.
- **`backend/database.py`** — demo SQLite database with ~120 days of
  synthetic banking data (transactions, complaints, sales) so the pipeline
  is runnable out of the box. **Replace `get_connection()` with your real
  read-only reporting DB connection** (Postgres/MySQL/SQL Server/etc.) —
  everything else only depends on standard DB-API cursor behavior.
- **`backend/main.py`** — FastAPI app: `/api/reports` (catalog),
  `/api/ask` (full pipeline), serves the frontend.
- **`frontend/index.html`** — single-page UI: text input, example queries,
  report catalog viewer, result table, Plotly chart, AI summary panel.

5 sample reports are wired up end to end (Daily Transaction Summary,
Monthly Branch Performance, Pending Complaints, Top Products by Revenue,
Failed Transactions by Channel, Revenue Trend) — enough to demo the full
flow and see the pattern for adding the rest.

## Setup

```bash
cd backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

export GROQ_API_KEY=your_key_here
# optional, defaults to llama-3.3-70b-versatile:
export GROQ_MODEL=llama-3.3-70b-versatile

uvicorn main:app --reload --port 8000
```

Open **http://127.0.0.1:8000** in a browser. The demo database is built
automatically on first run (`backend/demo.db`).

## Connecting your real data

1. **Database** — edit `get_connection()` in `database.py` to connect to
   your reporting DB/replica (e.g. `psycopg2.connect(...)` for Postgres).
   Note: sqlite3 uses `:name` style named parameters natively; some
   drivers (psycopg2, mysql-connector) use `%(name)s` instead — adjust the
   placeholder syntax in your SQL templates to match your driver, or use
   `sqlalchemy` with `text()` to keep `:name` syntax across databases.
2. **Reports** — add entries to the `REPORTS` list in `reports.py`: your
   `report_id`, `report_name`, `description`, `allowed_filters`, and your
   existing predefined SQL query with named placeholders for each filter.
   The catalog is auto-included in the LLM's routing prompt, so new
   reports become askable immediately — no other code changes needed.
3. **Groq model** — `llama-3.3-70b-versatile` is a solid default for
   matching/summarization. For higher-volume production use, consider a
   smaller/faster Groq model (e.g. an 8B variant) for the routing call and
   keep a larger model for summarization, since routing is a simpler task.

## Notes on scope vs. the full MVP doc

Implemented: text input (voice intentionally out per your instruction),
report matching, filter extraction, predefined SQL execution, table +
Plotly chart output, AI summary, report catalog view.

Not yet implemented (see section 15 of the original scope doc and beyond):
user login/role-based access, admin screen for managing report
definitions, query/access logging and audit trail, sensitive-field
masking, CSV download, spoken (TTS) response, Docker packaging. These are
straightforward additions on top of this architecture — happy to build
any of them next.
