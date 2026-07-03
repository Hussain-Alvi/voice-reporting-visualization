"""
Groq LLM layer.

Three jobs only - matching, filter extraction, summarization. The model
never writes or sees raw SQL, and never touches the database directly.
"""
import json
import os
from datetime import date

from groq import Groq
from reports import catalog_for_llm

MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

_client = None


def get_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY environment variable is not set")
        _client = Groq(api_key=api_key)
    return _client


def _today_str() -> str:
    return date.today().isoformat()


def match_report_and_filters(user_query: str) -> dict:
    """
    Single LLM call that both matches the query to a report_id and extracts
    filter values. Returns a dict:
      {
        "report_id": "RPT-001" | null,
        "confidence": "high" | "medium" | "low",
        "filters": {"date_from": "...", "date_to": "...", "region": "...", ...},
        "clarification_needed": bool,
        "clarification_question": str | null
      }
    """
    today = _today_str()
    system_prompt = f"""You are a strict routing layer for a business reporting system.
Today's date is {today}.

You must match the user's request to exactly ONE report from this approved catalog,
and extract only the filter values that are in that report's allowed_filters list.
Never invent a report_id that is not in the catalog. Never invent a filter name that
is not in allowed_filters for the matched report.

CATALOG:
{catalog_for_llm()}

Rules for filters:
- date_from / date_to must be resolved to actual ISO dates (YYYY-MM-DD) based on today's date.
  Examples: "today" -> {today} for both. "this month" -> first day of current month to today.
  "last month" -> first day to last day of previous month. "this week" -> Monday of this week to today.
  "this quarter" -> first day of current quarter to today. If no date is mentioned, default to
  the last 30 days (date_from = 30 days before today, date_to = today).
- region must be one of: Lahore, Karachi, Islamabad, Peshawar, Multan (or omitted if not mentioned).
- channel must be one of: Mobile Banking, ATM, Internet Banking, Branch, POS (or omitted if not mentioned).
- If you truly cannot match any report with reasonable confidence, set report_id to null,
  confidence to "low", clarification_needed to true, and write a short clarification_question.

Respond with ONLY valid JSON, no markdown fences, no preamble, in exactly this shape:
{{
  "report_id": "RPT-XXX or null",
  "confidence": "high|medium|low",
  "filters": {{}},
  "clarification_needed": false,
  "clarification_question": null
}}"""

    client = get_client()
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_query},
        ],
        temperature=0,
        max_tokens=500,
    )
    raw = resp.choices[0].message.content.strip()
    raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {
            "report_id": None,
            "confidence": "low",
            "filters": {},
            "clarification_needed": True,
            "clarification_question": "I couldn't understand that request. Could you rephrase it?",
        }
    return parsed


def summarize_report(report_name: str, filters: dict, columns: list, rows: list) -> str:
    """Generate a short business-friendly summary of report results."""
    client = get_client()
    data_preview = json.dumps(rows[:50], default=str)
    system_prompt = (
        "You are a business report summarizer. Given tabular report data, write a short, "
        "plain-language summary (2-4 sentences) highlighting the key numbers and the most "
        "notable pattern (e.g. highest/lowest category, a trend, an outlier). "
        "Use concrete numbers from the data. Do not invent numbers not present in the data. "
        "Do not use markdown formatting."
    )
    user_prompt = (
        f"Report: {report_name}\n"
        f"Filters applied: {json.dumps(filters)}\n"
        f"Columns: {columns}\n"
        f"Data (JSON rows): {data_preview}"
    )
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=250,
    )
    return resp.choices[0].message.content.strip()
