from datetime import date, timedelta
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from database import get_connection, build_demo_database, DB_PATH
from reports import REPORTS, REPORTS_BY_ID
import llm

app = FastAPI(title="Voice Report MVP - Text Reporting API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class AskRequest(BaseModel):
    query: str

@app.on_event("startup")
def startup():
    if not DB_PATH.exists():
        build_demo_database()

@app.get("/api/reports")
def list_reports():
    """Report catalog (screen 11.3 - Report Catalog)."""
    return [
        {k: v for k, v in r.items() if k != "sql"}
        for r in REPORTS
    ]

def _apply_default_filters(report: dict, filters: dict) -> dict:
    """Fill in sensible defaults for any allowed filter the LLM didn't set."""
    filters = dict(filters)
    if "date_from" in report["allowed_filters"] and not filters.get("date_from"):
        filters["date_from"] = (date.today() - timedelta(days=30)).isoformat()
    if "date_to" in report["allowed_filters"] and not filters.get("date_to"):
        filters["date_to"] = date.today().isoformat()
    for f in report["allowed_filters"]:
        if f not in ("date_from", "date_to"):
            filters.setdefault(f, None)
    return filters

def _run_report(report: dict, filters: dict):
    conn = get_connection()
    cur = conn.cursor()
    # sqlite3 supports named params with :name syntax directly
    cur.execute(report["sql"], filters)
    columns = [d[0] for d in cur.description]
    rows = [dict(row) for row in cur.fetchall()]
    conn.close()
    return columns, rows

@app.post("/api/ask")
def ask(req: AskRequest):
    """
    Full pipeline: text query -> LLM match+filter extraction -> run predefined SQL
    -> LLM summary -> return everything the frontend needs (table + chart + summary).
    """
    if not req.query or not req.query.strip():
        raise HTTPException(400, "query is required")

    match = llm.match_report_and_filters(req.query)

    if match.get("clarification_needed") or not match.get("report_id"):
        return {
            "status": "clarification_needed",
            "message": match.get("clarification_question") or "Could you clarify which report you'd like?",
        }

    report = REPORTS_BY_ID.get(match["report_id"])
    if not report:
        return {
            "status": "clarification_needed",
            "message": "I matched an unknown report internally - could you rephrase your request?",
        }

    filters = _apply_default_filters(report, match.get("filters", {}))

    try:
        columns, rows = _run_report(report, filters)
    except Exception as e:
        raise HTTPException(500, f"Error running report query: {e}")

    summary = llm.summarize_report(report["report_name"], filters, columns, rows)

    return {
        "status": "ok",
        "matched_query": req.query,
        "report_id": report["report_id"],
        "report_name": report["report_name"],
        "category": report["category"],
        "chart_type": report["chart_type"],
        "filters_applied": filters,
        "columns": columns,
        "rows": rows,
        "summary": summary,
    }

@app.get("/api/health")
def health():
    return {"status": "ok"}

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

@app.get("/")
def index():
    return FileResponse(FRONTEND_DIR / "index.html")
