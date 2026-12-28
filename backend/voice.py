"""SignSafe voice: start a call about one of the user's documents."""

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from auth import require_login
from config import VOQALIZE_AGENT_ID, VOQALIZE_AGENT_SECRET
from database import Document, User, get_session

SESSIONS_URL = "https://signal.voqalize.com/api/v1/sessions.connect"

router = APIRouter(prefix="/api/call", tags=["voice"])


@router.post("/{analysis_id}")
async def start_call(
    analysis_id: str,
    user: User = Depends(require_login),
    session: Session = Depends(get_session),
):
    """Ask Voqalize for a call. Our secret key never leaves the server."""
    row = session.exec(
        select(Document).where(
            Document.analysis_id == analysis_id, Document.user_id == user.id
        )
    ).first()
    if row is None:
        raise HTTPException(404, "Document not found.")
    if not VOQALIZE_AGENT_ID or not VOQALIZE_AGENT_SECRET:
        raise HTTPException(500, "Voice is not set up yet.")

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                SESSIONS_URL,
                headers={"Authorization": f"Bearer {VOQALIZE_AGENT_SECRET}"},
                # only an id goes to Voqalize, never the document itself
                json={"agent_id": VOQALIZE_AGENT_ID, "init": {"document_id": row.id}},
            )
    except httpx.HTTPError as err:
        print(f"Call failed: {err!r}")
        raise HTTPException(502, "Could not reach the voice service. Try again.")

    if response.status_code != 200:
        print(f"Call failed: {response.status_code} {response.text[:300]}")
        raise HTTPException(502, "Could not start the call. Try again.")

    return response.json()  # passed to the page unchanged