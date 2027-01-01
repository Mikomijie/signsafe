"""SignSafe API server."""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlmodel import Session, func, select

from analyzer import analyze_document, extract_text_from_pdf
from auth import require_login, router as auth_router
from config import FRONTEND_URL, MAX_FILE_SIZE, PORT, UPLOAD_DIR
from database import Document, User, create_tables, get_session
from models import DocumentAnalysis, RiskSummary
from voice import router as voice_router

app = FastAPI(title="SignSafe API", version="0.1.0")

# Allow the frontend to talk to this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

create_tables()
app.include_router(auth_router)  # sign up, log in, me
app.include_router(voice_router)  # start a voice call

# Make sure the upload folder exists
Path(UPLOAD_DIR).mkdir(exist_ok=True)


class TextData(BaseModel):
    text: str = Field(max_length=200_000)


class DocumentSummary(BaseModel):
    """One row in the "Your documents" list."""
    analysis_id: str
    title: str
    created_at: datetime
    risk_summary: RiskSummary


async def run_analysis(text: str) -> DocumentAnalysis:
    """Ask the AI, and turn any failure into a readable message."""
    try:
        return await analyze_document(text)
    except Exception as err:
        print(f"Analysis failed: {err!r}")
        raise HTTPException(502, "We could not check this document. Please try again.")


def check_limit(session: Session, user: User):
    """Stop one person, or a crowd of new accounts, using up the AI quota."""
    day_ago = datetime.now(timezone.utc) - timedelta(days=1)
    recent = select(func.count()).select_from(Document).where(Document.created_at > day_ago)
    if session.exec(recent.where(Document.user_id == user.id)).one() >= 10:
        raise HTTPException(429, "You have reached today's limit of 10 documents.")
    if session.exec(recent).one() >= 100:
        raise HTTPException(429, "SignSafe is very busy today. Please try again tomorrow.")


def save_document(session: Session, user: User, title: str, analysis: DocumentAnalysis):
    """Keep the result under the person who uploaded it."""
    session.add(Document(
        user_id=user.id,
        analysis_id=analysis.analysis_id,
        title=title[:120],
        result_json=analysis.model_dump_json(),
    ))
    session.commit()


@app.get("/")
def root():
    """Health check: confirms the server is alive."""
    return {"name": "SignSafe API", "status": "running", "version": "0.1.0"}


@app.post("/api/analyze", response_model=DocumentAnalysis)
async def analyze(
    file: UploadFile = File(...),
    user: User = Depends(require_login),
    session: Session = Depends(get_session),
):
    """Upload a PDF and get clause-by-clause analysis back."""
    check_limit(session, user)
    name = file.filename or "document.pdf"
    if Path(name).suffix.lower() != ".pdf":
        raise HTTPException(400, "Please upload a PDF file.")

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(400, "File too large. Maximum 10MB.")

    # Save to disk only long enough to read it
    file_path = Path(UPLOAD_DIR) / f"{os.urandom(8).hex()}.pdf"
    try:
        file_path.write_bytes(content)
        try:
            text = extract_text_from_pdf(str(file_path))
        except Exception:
            raise HTTPException(
                400, "We could not read text in this PDF. Scanned pictures don't work yet."
            )
    finally:
        file_path.unlink(missing_ok=True)

    analysis = await run_analysis(text)
    save_document(session, user, name, analysis)
    return analysis


@app.post("/api/analyze-text", response_model=DocumentAnalysis)
async def analyze_text(
    data: TextData,
    user: User = Depends(require_login),
    session: Session = Depends(get_session),
):
    """Analyze pasted text directly, no file upload needed."""
    check_limit(session, user)
    text = data.text.strip()
    if len(text) < 50:
        raise HTTPException(400, "Text too short. Paste at least a few paragraphs.")

    analysis = await run_analysis(text)
    save_document(session, user, "Pasted text", analysis)
    return analysis


@app.get("/api/documents", response_model=list[DocumentSummary])
def my_documents(
    user: User = Depends(require_login),
    session: Session = Depends(get_session),
):
    """The logged-in person's documents, newest first."""
    rows = session.exec(
        select(Document).where(Document.user_id == user.id).order_by(Document.id.desc())
    ).all()
    return [
        DocumentSummary(
            analysis_id=row.analysis_id,
            title=row.title,
            created_at=row.created_at,
            risk_summary=DocumentAnalysis.model_validate_json(row.result_json).risk_summary,
        )
        for row in rows
    ]


@app.get("/api/analysis/{analysis_id}", response_model=DocumentAnalysis)
def get_analysis(
    analysis_id: str,
    user: User = Depends(require_login),
    session: Session = Depends(get_session),
):
    """Open one saved result. People can only open their own."""
    row = session.exec(
        select(Document).where(
            Document.analysis_id == analysis_id, Document.user_id == user.id
        )
    ).first()
    if row is None:
        raise HTTPException(404, "Document not found.")
    return DocumentAnalysis.model_validate_json(row.result_json)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=PORT, reload=True)