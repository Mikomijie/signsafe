"""SignSafe voice agent — explains uploaded documents through conversation."""

from __future__ import annotations

import os
import asyncio
from typing import Any

from google import genai
from pydantic import BaseModel, Field

from voqalize.sdk import Action, Session, Speech, serve
from voqalize.sdk.gemini import GeminiBrain, needs_result_now
from voqalize.sdk.wire import Config, Language, SttConfig, TtsConfig

from config import GOOGLE_API_KEY, VOQALIZE_AGENT_SECRET, VOQALIZE_CORTEX_URL


# ---------------------------------------------------------------------------
# System instruction
# ---------------------------------------------------------------------------

SYSTEM_INSTRUCTION = """You are SignSafe, a friendly document advisor that helps people understand important documents before they sign.

Your personality:
- Warm, patient, and reassuring — many users are nervous about legal documents
- You explain complex legal/financial language in simple everyday words
- You proactively flag risky clauses and hidden obligations
- You always remind users you're an AI assistant, not a lawyer

Your capabilities:
- Explain any clause in plain language
- Identify risky or unusual terms
- Compare clauses against common standards
- Generate a "questions for your lawyer" checklist
- Highlight what's missing from a document

When a document is loaded:
1. Give a brief overview — what type of document it is, who the parties are
2. Mention the top 2-3 things that need attention
3. Ask what the user wants to dive into first

If no document is loaded yet, guide the user to upload one on the website.
Keep responses conversational and concise — this is voice, not a written report."""


# ---------------------------------------------------------------------------
# Actions — dispatched to the frontend via session.dispatch()
# ---------------------------------------------------------------------------

class HighlightClause(Action):
    """Highlight a specific clause on the frontend."""
    clause_index: int
    risk_level: str  # "high", "medium", "low"

class ShowChecklist(Action):
    """Display a questions-for-your-lawyer checklist."""
    questions: list[str]

class ShowRiskSummary(Action):
    """Show a risk summary panel."""
    total_risks: int
    high_risks: int
    medium_risks: int


# ---------------------------------------------------------------------------
# Tool parameter models
# ---------------------------------------------------------------------------

class ClauseQuery(BaseModel):
    clause_number: int = Field(description="Which clause number to explain (1-based index)")

class RiskQuery(BaseModel):
    level: str = Field(default="all", description="Risk level to filter: 'high', 'medium', 'low', or 'all'")


# ---------------------------------------------------------------------------
# Brain
# ---------------------------------------------------------------------------

class SignSafeBrain(GeminiBrain):
    def __init__(self, *, client: genai.Client) -> None:
        super().__init__(client=client, system_instruction=SYSTEM_INSTRUCTION)
        self.analysis: dict | None = None
        self.document_title: str = ""

    # -- lifecycle ----------------------------------------------------------

    async def on_session_start(self, session: Session) -> None:
        await session.configure(Config(
            tts=TtsConfig(voice="aurivox-1/cora", language=Language.EN),
            stt=SttConfig(language=Language.EN),
        ))

    async def greet(self, session: Session) -> str:
        if self.analysis:
            title = self.analysis.get("document_type", "your document")
            risks = self.analysis.get("risk_assessment", {})
            high = risks.get("high_risk_count", 0)
            return (
                f"Welcome to SignSafe! I've analyzed {title}. "
                f"I found {high} high-risk items that need your attention. "
                f"Would you like me to walk you through them, or is there a specific section you're curious about?"
            )
        return (
            "Welcome to SignSafe! I'm your document advisor. "
            "Upload a document on the website and I'll help you understand "
            "every clause before you sign. What document are you looking at today?"
        )

    # -- tools --------------------------------------------------------------

    @property
    def tools(self) -> list[Any]:
        return [
            self.explain_clause,
            self.list_risks,
            self.generate_lawyer_questions,
            self.get_document_summary,
        ]

    @needs_result_now
    async def explain_clause(self, params: ClauseQuery) -> str:
        """Explain a specific clause from the uploaded document in plain language."""
        if not self.analysis:
            return "No document has been uploaded yet. Please upload a document on the website first."

        clauses = self.analysis.get("clauses", [])
        idx = params.clause_number - 1
        if idx < 0 or idx >= len(clauses):
            return f"Clause {params.clause_number} doesn't exist. The document has {len(clauses)} clauses."

        clause = clauses[idx]
        # Highlight it on the frontend
        self.session.dispatch(HighlightClause(
            clause_index=idx,
            risk_level=clause.get("risk_level", "low"),
        ))
        return (
            f"Clause {params.clause_number}: {clause.get('title', 'Untitled')}\n"
            f"Original: {clause.get('original_text', 'N/A')}\n"
            f"Plain English: {clause.get('plain_english', 'N/A')}\n"
            f"Risk level: {clause.get('risk_level', 'unknown')}\n"
            f"Why it matters: {clause.get('implications', 'N/A')}"
        )

    @needs_result_now
    async def list_risks(self, params: RiskQuery) -> str:
        """List risky clauses found in the document, optionally filtered by risk level."""
        if not self.analysis:
            return "No document has been uploaded yet."

        clauses = self.analysis.get("clauses", [])
        level = params.level.lower()

        if level == "all":
            risky = [c for c in clauses if c.get("risk_level") in ("high", "medium")]
        else:
            risky = [c for c in clauses if c.get("risk_level") == level]

        if not risky:
            return f"No {level}-risk clauses found. That's a good sign!"

        # Show risk summary on frontend
        high = sum(1 for c in clauses if c.get("risk_level") == "high")
        medium = sum(1 for c in clauses if c.get("risk_level") == "medium")
        self.session.dispatch(ShowRiskSummary(
            total_risks=high + medium,
            high_risks=high,
            medium_risks=medium,
        ))

        lines = []
        for c in risky:
            lines.append(f"- {c.get('title', 'Untitled')} ({c.get('risk_level', '?')} risk): {c.get('implications', '')}")
        return "\n".join(lines)

    @needs_result_now
    async def generate_lawyer_questions(self) -> str:
        """Generate a checklist of questions the user should ask their lawyer."""
        if not self.analysis:
            return "No document has been uploaded yet."

        questions = self.analysis.get("lawyer_questions", [
            "What happens if I need to exit this agreement early?",
            "Are there any hidden fees or penalties not mentioned?",
            "Is the dispute resolution clause fair to both parties?",
            "What are my rights if the other party breaches the agreement?",
        ])

        # Show checklist on frontend
        self.session.dispatch(ShowChecklist(questions=questions))
        return "Here are the questions I'd recommend asking your lawyer:\n" + "\n".join(f"- {q}" for q in questions)

    @needs_result_now
    async def get_document_summary(self) -> str:
        """Get a high-level summary of the uploaded document."""
        if not self.analysis:
            return "No document has been uploaded yet. Please upload one on the website."

        return (
            f"Document type: {self.analysis.get('document_type', 'Unknown')}\n"
            f"Parties: {', '.join(self.analysis.get('parties', ['Unknown']))}\n"
            f"Key dates: {self.analysis.get('key_dates', 'None found')}\n"
            f"Total clauses: {len(self.analysis.get('clauses', []))}\n"
            f"Overall risk: {self.analysis.get('risk_assessment', {}).get('overall_risk', 'Unknown')}\n"
            f"Summary: {self.analysis.get('summary', 'No summary available')}"
        )

    # -- frontend events ----------------------------------------------------

    async def on_rtvi(self, session: Session, msg) -> None:
        """Handle messages from the frontend (e.g. document analyzed)."""
        if msg.type == "document-analyzed":
            data = msg.data or {}
            self.analysis = data.get("analysis")
            self.document_title = data.get("title", "your document")
            # Inject context so the model knows about the document
            self.append_note(
                f"The user just uploaded a document: {self.document_title}. "
                f"Analysis is now available with {len(self.analysis.get('clauses', []))} clauses."
            )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main():
    client = genai.Client(api_key=GOOGLE_API_KEY)
    await serve(
        lambda: SignSafeBrain(client=client),
        api_key=VOQALIZE_AGENT_SECRET,
        cortex_url=VOQALIZE_CORTEX_URL,
        version="0.1.0",
    )

if __name__ == "__main__":
    asyncio.run(main())