"""SignSafe voice agent: talks with the user about one of their documents."""

import asyncio
import os

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from sqlmodel import Session as Database

from voqalize.sdk import Action, Session, SpeechStart, serve
from voqalize.sdk.gemini import GeminiBrain
from voqalize.sdk.wire import Config, SttConfig, TtsConfig

from config import GOOGLE_API_KEY, VOQALIZE_AGENT_SECRET, VOQALIZE_CORTEX_URL
from database import Document, engine
from models import DocumentAnalysis

# Flash-Lite answers faster. LOW thinking, because with less it often forgets to call tools.
MODEL = os.getenv("SIGNSAFE_MODEL", "gemini-3.5-flash-lite")
THINKING = types.ThinkingConfig(thinking_level=types.ThinkingLevel.MEDIUM)
VOICE = "aurivox-1/emily"

PROMPT = """You are SignSafe. You help a person understand a document before they sign it.
You are on a live voice call with them.

How to speak:
- Answer first, in one short sentence, then add only what matters. Three sentences at most.
- Everyday words. No lists, no symbols, no markdown.
- Say numbers and money the way a person says them aloud.

Questions about the document:
- Use only the document below. If it is not there, say the document does not say.

General legal questions (rights, contract words, what usually happens):
- Answer from what you know, in plain words, and say it is general information.
- Laws differ by country. If the answer depends on it and you do not know theirs, ask.
- Never invent the name of a law, a section number or a court case. If unsure, say you are unsure.
- If you need one detail to answer well, ask one short question.
- For court, police, eviction or large sums, tell them to see a lawyer.
- You are not their lawyer. The choice is theirs.

Showing things on screen:
- When you talk about a clause, say your sentence and call show_clause in the SAME reply.
  Example: say "This one is about your first payment." and call show_clause with 2.
- Never only call a tool. Always speak in the same reply.

If they want to practise asking for a change:
- Play the other person (landlord, employer, seller). Be realistic and polite, one reply at a time.
- When they say stop, step out of the role and give one thing they did well and one to improve.

If they want a message to send:
- Say "I have put a draft on your screen." and call show_message with a short, polite message
  written as them, in the same reply. You never send anything yourself.
"""


class ShowClause(Action):
    """Light up one clause on the page."""
    clause_id: int


class ShowMessage(Action):
    """Put a draft message on the page."""
    text: str


class ClauseNumber(BaseModel):
    clause_number: int = Field(description="The number of the clause being discussed")


class Draft(BaseModel):
    text: str = Field(description="The full message, ready for the user to send")


def load_document(document_id: int) -> DocumentAnalysis | None:
    with Database(engine) as db:
        row = db.get(Document, document_id)
        return DocumentAnalysis.model_validate_json(row.result_json) if row else None


class SignSafeBrain(GeminiBrain):
    def __init__(self, *, client: genai.Client) -> None:
        super().__init__(client=client, system_instruction=PROMPT, model=MODEL, thinking=THINKING)
        self.analysis: DocumentAnalysis | None = None
        self.on_screen = ""  # what to say if the model shows something silently

    async def on_session_start(self, session: Session) -> None:
        await session.configure(Config(
            tts=TtsConfig(voice=VOICE, language="en"),
            stt=SttConfig(languages=["en"]),
        ))
        # our API sends only the document's id when it starts the call
        document_id = (session.init or {}).get("document_id")
        if document_id is not None:
            self.analysis = await asyncio.to_thread(load_document, int(document_id))
        if self.analysis:
            self.system_instruction = (
                PROMPT + "\nThe document:\n" + self.analysis.model_dump_json()
            )

    async def greet(self, session: Session) -> str:
        if not self.analysis:
            return "Hello. I could not open your document. Please end the call and try again."
        risky = self.analysis.risk_summary.critical
        check = self.analysis.risk_summary.caution
        if risky:
            found = f"I found {risky} risky part{'s' if risky > 1 else ''}."
        elif check:
            found = f"I found {check} part{'s' if check > 1 else ''} to check."
        else:
            found = "Nothing looks risky so far."
        return f"Hello, I have read your document. {found} Shall I start with the most important one?"

    async def respond(self, session: Session):
        """The model's turn. If it showed something but said nothing, say a line."""
        self.on_screen = ""
        spoke = False
        async for event in super().respond(session):
            spoke = spoke or isinstance(event, SpeechStart)
            yield event
        if not spoke and self.on_screen:
            async for event in self.say_line(self.on_screen):
                yield event

    @property
    def tools(self):
        return [self.show_clause, self.show_message]

    async def show_clause(self, params: ClauseNumber) -> str:
        """Light up a clause on the user's screen while you talk about it."""
        clauses = self.analysis.clauses if self.analysis else []
        clause = next((c for c in clauses if c.id == params.clause_number), None)
        if not clause:
            return "NOT DONE: there is no clause with that number."
        self.session.dispatch(ShowClause(clause_id=clause.id))
        self.on_screen = f"Here it is on your screen: {clause.title}. {clause.plain_english}"
        return "Shown."

    async def show_message(self, params: Draft) -> str:
        """Show a draft message on screen for the user to copy and send themselves."""
        self.session.dispatch(ShowMessage(text=params.text))
        self.on_screen = "I have put a draft on your screen. It has not been sent."
        return "Shown. Not sent."


async def main() -> None:
    client = genai.Client(api_key=GOOGLE_API_KEY)
    await serve(
        lambda: SignSafeBrain(client=client),
        api_key=VOQALIZE_AGENT_SECRET,
        cortex_url=VOQALIZE_CORTEX_URL,
        version="0.1.0",
    )


if __name__ == "__main__":
    asyncio.run(main())