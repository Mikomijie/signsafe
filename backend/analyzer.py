"""Document analysis pipeline: PDF → extract text → send to OpenRouter → structured clauses."""
import httpx
import json
import uuid
from PyPDF2 import PdfReader
from config import OPENROUTER_API_KEY, OPENROUTER_API_URL, OPENROUTER_MODEL
from models import (
    DocumentAnalysis, Clause, RiskSummary,
    ChecklistItem, GlossaryEntry, Severity
)


def extract_text_from_pdf(file_path: str) -> str:
    """Pull all readable text out of a PDF, page by page."""
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n\n"
    if len(text.strip()) < 50:
        raise ValueError(
            "Could not extract enough text from this document. "
            "It may be a scanned image — try uploading a clearer copy."
        )
    return text.strip()


# This is what we tell the AI to do with the document text
SYSTEM_PROMPT = """You are SignSafe, an expert legal document analyzer. You read contracts, deeds, leases, employment letters, loan agreements, and property documents from any country.

Your job:
1. Identify what type of document this is
2. Break it into individual clauses
3. For each clause: give a plain English explanation, assess risk severity, flag red flags, and suggest questions for a lawyer
4. Produce a verification checklist of things the user should verify before signing
5. Create a glossary of legal terms used

Risk severity levels:
- "critical": Clauses that could cause serious financial loss, legal liability, or loss of rights. Things like hidden penalties, one-sided termination, waiver of legal rights, unlimited liability.
- "caution": Clauses that are unusual, potentially unfavorable, or need clarification. Things like vague terms, automatic renewals, restrictive covenants.
- "standard": Normal, expected clauses that are fair and balanced.

Keep the reply short enough to finish:
- At most 12 clauses, the most important ones first
- "original_text": only the key sentence, at most 40 words
- "plain_english": at most 2 short sentences
- At most 2 red_flags and 2 questions per clause
- At most 6 checklist items and 6 glossary terms

Respond ONLY with valid JSON matching this exact structure:
{
  "document_type": "sale_deed | lease | tenancy_agreement | employment_contract | loan_agreement | power_of_attorney | partnership_deed | other",
  "summary": "2-3 sentence summary of what this document is and its key terms",
  "clauses": [
    {
      "id": 1,
      "title": "Short clause title",
      "original_text": "The exact text from the document",
      "plain_english": "What this actually means in simple language anyone can understand",
      "severity": "critical | caution | standard",
      "red_flags": ["Any specific concerns about this clause"],
      "questions_for_lawyer": ["Questions the user should ask a lawyer about this"]
    }
  ],
  "checklist": [
    {"item": "Thing to verify before signing", "status": "verify"}
  ],
  "glossary": [
    {"term": "Legal term used", "definition": "What it means in plain English"}
  ]
}"""


async def ask_ai(text: str) -> dict:
    """Ask OpenRouter once and return the JSON it wrote."""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            OPENROUTER_API_URL,
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://signsafe.vercel.app",
                "X-Title": "SignSafe"
            },
            json={
                "model": OPENROUTER_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"Analyze this document:\n\n{text}"}
                ],
                "max_tokens": 12000,
                "temperature": 0.1
            }
        )

    if response.status_code != 200:
        raise ValueError(f"AI service error {response.status_code}: {response.text[:300]}")

    content = response.json()["choices"][0]["message"].get("content")
    if not content:
        raise ValueError("The AI sent back no text.")

    # Keep only the JSON part, even if the AI added words or ``` around it
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("The AI did not reply with JSON.")
    return json.loads(content[start:end + 1])


def build_analysis(result: dict) -> DocumentAnalysis:
    """Turn the AI's JSON into our own shape."""
    clauses = []
    for number, c in enumerate(result.get("clauses", []), start=1):
        clauses.append(Clause(
            id=number,
            title=c["title"],
            original_text=c.get("original_text", ""),
            plain_english=c["plain_english"],
            severity=Severity(str(c["severity"]).strip().lower()),
            red_flags=c.get("red_flags") or [],
            questions_for_lawyer=c.get("questions_for_lawyer") or []
        ))
    if not clauses:
        raise ValueError("The AI found no clauses.")

    # Count risk levels and decide overall rating
    critical = sum(1 for c in clauses if c.severity == Severity.critical)
    caution = sum(1 for c in clauses if c.severity == Severity.caution)
    standard = sum(1 for c in clauses if c.severity == Severity.standard)
    overall = "high" if critical >= 2 else "medium" if critical >= 1 or caution >= 3 else "low"

    return DocumentAnalysis(
        analysis_id=str(uuid.uuid4())[:8],
        document_type=result.get("document_type", "unknown"),
        summary=result.get("summary", ""),
        clauses=clauses,
        risk_summary=RiskSummary(
            critical=critical, caution=caution,
            standard=standard, overall=overall
        ),
        checklist=[ChecklistItem(**item) for item in result.get("checklist", [])],
        glossary=[GlossaryEntry(**entry) for entry in result.get("glossary", [])]
    )


async def analyze_document(text: str) -> DocumentAnalysis:
    """Analyze the text. Free models sometimes fail, so try up to 3 times."""
    # Trim very long documents so the AI responds quickly
    if len(text) > 30000:
        text = text[:30000] + "\n\n[Document truncated — showing first ~30,000 characters]"

    last_error: Exception = ValueError("No attempt made.")
    for attempt in range(1, 4):
        try:
            return build_analysis(await ask_ai(text))
        except Exception as err:
            last_error = err
            print(f"Attempt {attempt} failed: {err!r}")
    raise last_error