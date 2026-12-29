"""Pydantic models — the shape of every piece of data in SignSafe."""
from __future__ import annotations
from pydantic import BaseModel, Field
from enum import Enum


# --- Risk levels ---

class Severity(str, Enum):
    critical = "critical"    # could cost you money, rights, or freedom
    caution = "caution"      # unusual or needs clarification
    standard = "standard"    # normal, fair, expected


# --- Document analysis pieces ---

class Clause(BaseModel):
    """One clause from the document, analyzed."""
    id: int                           # clause number (1, 2, 3...)
    title: str                        # short name like "Termination clause"
    original_text: str                # exact words from the document
    plain_english: str                # what it actually means
    severity: Severity                # how risky is this clause
    red_flags: list[str] = []         # specific concerns
    questions_for_lawyer: list[str] = []  # what to ask a professional
    suggestion: str = ""              # what to ask the other side to change


class RiskSummary(BaseModel):
    """Overall risk count across all clauses."""
    critical: int = 0
    caution: int = 0
    standard: int = 0
    overall: str = "low"   # "low" | "medium" | "high"


class ChecklistItem(BaseModel):
    """One thing the user should verify before signing."""
    item: str                         # e.g. "Confirm the property survey number matches"
    status: str = "verify"            # "verify" | "ok" | "missing"


class GlossaryEntry(BaseModel):
    """A legal term and its plain English meaning."""
    term: str
    definition: str


class DocumentAnalysis(BaseModel):
    """The full analysis result — everything the frontend needs to render."""
    analysis_id: str                  # unique ID for this analysis
    document_type: str = "unknown"    # what kind of document is this
    summary: str = ""                 # 2-3 sentence overview
    clauses: list[Clause] = []        # every clause, analyzed
    risk_summary: RiskSummary = Field(default_factory=RiskSummary)
    checklist: list[ChecklistItem] = []
    glossary: list[GlossaryEntry] = []