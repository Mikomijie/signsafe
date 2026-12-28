"""SignSafe API server."""
import os
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from config import PORT, UPLOAD_DIR, MAX_FILE_SIZE, ALLOWED_EXTENSIONS, FRONTEND_URL
from analyzer import extract_text_from_pdf, analyze_document
from models import DocumentAnalysis
from database import create_tables  # NEW
from auth import router as auth_router  # NEW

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
app.include_router(auth_router)  # NEW: sign up, log in, me

# In-memory cache of analyses
analyses: dict[str, DocumentAnalysis] = {}

# Make sure the upload folder exists
Path(UPLOAD_DIR).mkdir(exist_ok=True)


@app.get("/")
def root():
    """Health check: confirms the server is alive."""
    return {"name": "SignSafe API", "status": "running", "version": "0.1.0"}


@app.post("/api/analyze", response_model=DocumentAnalysis)
async def analyze(file: UploadFile = File(...)):
    """Upload a PDF and get clause-by-clause analysis back."""

    # Check file type
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"File type {ext} not supported. Use PDF, PNG, JPG, or WEBP.")

    # Save to disk temporarily
    file_path = Path(UPLOAD_DIR) / f"{os.urandom(8).hex()}{ext}"
    try:
        content = await file.read()
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(400, "File too large. Maximum 10MB.")
        with open(file_path, "wb") as f:
            f.write(content)

        # Extract text from PDF
        if ext == ".pdf":
            text = extract_text_from_pdf(str(file_path))
        else:
            raise HTTPException(400, "Image analysis coming soon. Please upload a PDF for now.")

        # Send to AI for analysis
        analysis = await analyze_document(text)

        # Cache the result so it can be fetched again
        analyses[analysis.analysis_id] = analysis

        return analysis

    finally:
        # Always delete the uploaded file
        if file_path.exists():
            file_path.unlink()


@app.get("/api/analysis/{analysis_id}", response_model=DocumentAnalysis)
def get_analysis(analysis_id: str):
    """Fetch a previous analysis by its ID."""
    if analysis_id not in analyses:
        raise HTTPException(404, "Analysis not found. It may have expired.")
    return analyses[analysis_id]


@app.post("/api/analyze-text", response_model=DocumentAnalysis)
async def analyze_text(body: dict):
    """Analyze pasted text directly, no file upload needed."""
    text = body.get("text", "").strip()
    if len(text) < 50:
        raise HTTPException(400, "Text too short. Paste at least a few paragraphs.")
    analysis = await analyze_document(text)
    analyses[analysis.analysis_id] = analysis
    return analysis


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=PORT, reload=True)