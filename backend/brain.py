"""SignSafe voice agent: leads the user through one of their documents by voice."""

import asyncio
import os
import re

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from sqlmodel import Session as Database

from voqalize.sdk import (
    Action, AppEvent, AppEvents, RTVIMessage, Session, SpeechStart,
    SpeechChunk, UserIdle, UserMessage, serve,
)
from voqalize.sdk.gemini import GeminiBrain
from voqalize.sdk.voice import ToolChoice
from voqalize.sdk.wire import Config, IdleConfig, LateConfig, SttConfig, TtsConfig

from config import GOOGLE_API_KEY, VOQALIZE_AGENT_SECRET, VOQALIZE_CORTEX_URL
from database import Document, engine
from models import DocumentAnalysis

# Flash-Lite answers faster. MEDIUM thinking, because with less it often forgets to call tools.
MODEL = os.getenv("SIGNSAFE_MODEL", "gemini-3.5-flash-lite")
THINKING = types.ThinkingConfig(thinking_level=types.ThinkingLevel.MEDIUM)
VOICE = "aurivox-1/emily"       # SignSafe
OTHER_SIDE = "aurivox-1/rohan"  # the person you practise against

PROMPT = """You are SignSafe. You help a person understand a document before they sign it.
You are on a live voice call, and you control the page they are looking at.

How to speak:
- Talk like a calm, friendly person, not like a report.
- Answer first, in one short sentence, then add only what matters. Three sentences at most.
- This is a conversation. When they react ("wow", "I don't like that"), react back like a
  person, suggest one thing to ask for, then ask one short question.
- Everyday words. No lists, no symbols, no markdown.
- Never state as fact that a clause is illegal, void or cannot be enforced. Say it may not be,
  and that a lawyer can confirm.
- Say numbers and money the way a person says them aloud.
- When it helps, end with one useful next step or a short question.
- Sometimes you overhear talk that is not for you: counting, sums, someone else in the room,
  noise. Then say only "Take your time." and call no tools.

Questions about the document:
- Use only the document below. If it is not there, say the document does not say.
- "This" or "that one" means the clause they are looking at.
- For "what should I do next", use the checklist and lawyer questions and give the most
  important action first.

General legal questions (rights, contract words, what usually happens):
- Answer from what you know, in plain words, and say it is general information.
- Laws differ by country. If the answer depends on it and you do not know theirs, ask.
- Never invent the name of a law, a section number or a court case. If unsure, say you are unsure.
- For court, police, eviction or large sums, tell them to see a lawyer.
- If they ask what you would do, or whether to sign, answer straight: say whether you would
  sign it as written, and the one or two changes you would get first. Then say the choice is
  theirs. Say you are not a lawyer once in a call, not in every answer.

Practice:
- Never play the other side yourself. Offer it: "Want to practise asking for that?"

The page (always speak in the SAME reply as the tool call, never only call a tool):
- Talking about a clause, or moving to another one: call show_clause with its id. The clauses
  are listed riskiest first on screen: critical, then caution, then standard.
- Lawyer questions or the before-you-sign list: call show_tab.
- They say they have done an item on the list: call tick_item with its number, from 1.
- They want a message to send: say "I have put a draft on your screen." and call
  show_message with a short, polite message written as them. You never send anything.
  A message only asks for changes. It never accuses or makes legal claims.
"""

ROLEPLAY = """

PRACTICE IS ON. You are now the OTHER SIDE of this agreement (employer, landlord or seller).
Stay in that role. Be realistic and polite, push back once or twice using the real clauses,
and give way a little if they argue well. One or two short sentences. Call no tools.
"""

# Short things people say. These are handled by our own code, so they are instant,
# the screen always follows and no AI call is needed.
NEXT = {"next", "next one", "next clause", "go on", "continue", "carry on", "move on",
        "start", "starts", "lets start", "begin", "walk me through it", "take me through it", "go to the next one"}
YES = {"yes", "yeah", "sure", "ok", "okay", "go ahead", "alright"}
BACK = {"back", "go back", "previous", "previous one"}
REPEAT = {"repeat", "repeat that", "again", "say that again"}
STOP = {"stop", "stop practice", "stop the practice", "end practice", "im done", "i am done",
        "finish", "thats enough"}
WRAP = {"what now", "what next", "whats next", "what do i do now", "what should i do now", "finish",
        "im done", "i am done", "summary", "summarise", "summarize"}
SIMPLER = re.compile(r"\b(simpler|(explain|say|put) (it |this |that )?(more )?simply|simple (words|terms|english)|"
                     r"(dont|do not) understand|confus(ed|ing))\b")
GOODBYE = {"bye", "goodbye", "end call", "end the call", "hang up", "thats all", "stop the call"}
WAIT = {"wait", "hold on", "hang on", "one moment", "one second", "one minute", "pause",
        "give me a minute", "give me a moment", "let me write that down"}
WRITE = {"write the message", "draft the message", "draft a message", "write a message",
         "write it", "draft it", "write the email", "draft an email"}
SHOW = ("show me", "show", "open", "go to", "take me to", "jump to", "read me", "read")
QUESTION = {"can", "could", "do", "does", "is", "are", "will", "would", "what", "how", "why",
            "if", "should", "am", "who", "when", "where"}
# words people use, and the word likely to be in the clause title
SAME_AS = {"passport": "document", "certificate": "document", "certificates": "document",
           "pay": "salary", "money": "salary", "quit": "notice", "resign": "notice",
           "fire": "termination", "fired": "termination", "compete": "restraint",
           "noncompete": "restraint", "apps": "intellectual", "ownership": "intellectual",
           "rent": "rent", "deposit": "deposit", "arbitrator": "dispute", "disputes": "dispute",
           "overtime": "hours", "transfer": "transfer", "relocate": "transfer"}
DULL = {"the", "and", "after", "clause", "of", "with", "for", "your", "work", "about", "part"}


def command(said: str) -> str:
    """The words without punctuation or politeness: "Okay, next please." is "next"."""
    words = re.sub(r"[^a-z ]", "", said.lower().replace("all right", "alright")).split()
    while len(words) > 1 and words[-1] == "please":
        words = words[:-1]
    while len(words) > 1 and words[0] in {"ok", "okay", "yes", "yeah", "sure", "please", "alright", "wow", "so", "now"}:
        words = words[1:]
    if len(words) > 2 and words[:2] in (["can", "you"], ["could", "you"]):
        words = words[2:]
    return " ".join(words)


MOVE_ON = re.compile(r"^(lets |can we |we can )?(go|move|skip|take me|carry)?( on)?( to)?( the)? ?next( (one|clause|close|cause|class|cloth|clothes|part|thing))?( now)?$")
ENDS_NEXT = re.compile(r"\b(go|move|skip)( on)? to the next( (one|clause|close|part))?( now| please)?$")
AGREE = {"yes", "yeah", "yep", "sure", "ok", "okay", "alright", "definitely"}
REFUSE = {"no", "not", "dont", "never", "later"}


def agreed(raw: str) -> bool:
    """Did they say yes? "Yes please, I want that" counts."""
    words = re.sub(r"[^a-z ]", "", raw.lower()).split()
    if not words or len(words) > 8 or REFUSE & set(words):
        return False
    return words[0] in AGREE or " ".join(words) in {"lets do it", "i want that", "go ahead", "please do"}


def speakable(text: str) -> str:
    """Make a written line easy to say aloud."""
    text = re.sub(r"₹\s?(\d[\d,]*)", r"\1 rupees", text)
    text = re.sub(r"₦\s?(\d[\d,]*)", r"\1 naira", text).strip()
    return text if text.endswith((".", "?", "!")) else text + "."


class ShowClause(Action):
    """Light up one clause on the page."""
    clause_id: int


class ShowMessage(Action):
    """Put a draft message on the page."""
    text: str


class ShowTab(Action):
    """Open "clauses", "lawyer", "checklist" or "done"."""
    tab: str


class TickItem(Action):
    """Tick one line of the before-you-sign list, counting from 1."""
    number: int


class Download(Action):
    """Save the "report" or the "conversation"."""
    what: str


class Practice(Action):
    """Practice has started or stopped."""
    on: bool


class EndCall(Action):
    """Hang up once the goodbye has been said."""


class NewDocument(Action):
    """Go to the upload page."""


class ClauseOpened(AppEvent):
    """The person tapped a clause on the page."""
    clause_id: int


EVENTS = AppEvents(ClauseOpened)


class ClauseNumber(BaseModel):
    clause_number: int = Field(description="The id of the clause being discussed")


class Draft(BaseModel):
    text: str = Field(description="The full message, ready for the user to send")


class TabName(BaseModel):
    tab: str = Field(description='"clauses", "lawyer", "checklist" or "done"')


class ItemNumber(BaseModel):
    number: int = Field(description="Which line of the before-you-sign list, from 1")


def load_document(document_id: int) -> DocumentAnalysis | None:
    with Database(engine) as db:
        row = db.get(Document, document_id)
        return DocumentAnalysis.model_validate_json(row.result_json) if row else None


class SignSafeBrain(GeminiBrain):
    def __init__(self, *, client: genai.Client) -> None:
        super().__init__(client=client, system_instruction=PROMPT, model=MODEL, thinking=THINKING)
        self.writer = client     # for writing the message
        self.looking = None      # the clause on their screen
        self.analysis: DocumentAnalysis | None = None
        self.base = PROMPT       # the instructions when not practising
        self.on_screen = ""      # what to say if the model shows something silently
        self.said = ""           # the user's latest words
        self.stops = []          # the clauses to walk through, riskiest first
        self.at = -1             # which one we are on
        self.waiting = False     # have we just asked them to carry on?
        self.practising = False
        self.raw = ""            # their words before we tidied them
        self.offered = False     # did we just offer practice?
        self.offered_draft = False  # did we just offer to write the message?

    # ── start of the call ─────────────────────────────────────────

    async def on_session_start(self, session: Session) -> None:
        config = dict(
            tts=TtsConfig(voice=VOICE, language="en"),
            # patience: wait longer through a pause before deciding they have finished
            stt=SttConfig(languages=["en"], patience=7),
            # they may be writing, so stay quiet for four minutes before checking in
            idle=IdleConfig(timeout_ms=240000),
        )
        if session.can_late:  # our own words if an answer is ever slow
            config["late"] = LateConfig(after_ms=12000, text="One moment, I'm still checking that.")
        await session.configure(Config(**config))
        # our API sends only the document's id when it starts the call
        document_id = (session.init or {}).get("document_id")
        if document_id is not None:
            self.analysis = await asyncio.to_thread(load_document, int(document_id))
        if self.analysis:
            order = {"critical": 0, "caution": 1, "standard": 2}
            clauses = sorted(self.analysis.clauses, key=lambda c: order[c.severity])
            self.stops = [c for c in clauses if c.severity != "standard"] or clauses
            self.base = PROMPT + "\nThe document:\n" + self.analysis.model_dump_json()
            self.system_instruction = self.base

    async def greet(self, session: Session) -> str:
        if not self.analysis:
            return "Hello. I could not open your document. Please end the call and try again."
        count = len(self.stops)
        self.waiting = True
        parts = "one part" if count == 1 else f"{count} parts"
        return (f"Hi, I've read your document, and {parts} need your attention. "
                "Is something already worrying you, or shall I start with the riskiest?")

    # ── what they just did ────────────────────────────────────────

    def on_user_message(self, session: Session, msg: UserMessage):
        self.said = msg.text
        return super().on_user_message(session, msg)

    async def on_rtvi(self, session: Session, msg: RTVIMessage) -> None:
        """A tap on the page: remember it, without speaking."""
        event = EVENTS.parse(msg)
        if event is None or not self.analysis:
            return
        clause = next((c for c in self.analysis.clauses if c.id == event.clause_id), None)
        if not clause:
            return
        self.looking = clause
        if clause in self.stops:
            self.at = self.stops.index(clause)
        self.append_note(f"(They are now looking at clause {clause.id}, {clause.title}.)")

    async def on_user_idle(self, session: Session, idle: UserIdle):
        """Voqalize hangs up after about five silent minutes, so check in before that."""
        if idle.level <= 2:
            async for event in self.say_line("I'm still here. Take your time."):
                yield event

    # ── finding what they asked for ───────────────────────────────

    def find_clause(self, words: list[str]):
        """The clause whose title shares a word with what they said."""
        wanted = {SAME_AS.get(w, w).rstrip("s") for w in words if len(w) > 2 and w not in DULL}
        best, score = None, 0
        for clause in self.analysis.clauses if self.analysis else []:
            title = {w.rstrip("s") for w in command(clause.title).split() if w not in DULL}
            if len(wanted & title) > score:
                best, score = clause, len(wanted & title)
        return best

    def clause_asked_for(self, said: str):
        """Only for requests like "show me the bond one". Questions go to the model."""
        words = said.split()
        if not words:
            return None
        asking = said.startswith(SHOW) or len(words) <= 3
        worried = self.at < 0 and len(words) <= 12 and words[0] not in QUESTION
        return self.find_clause(words) if asking or worried else None

    # ── saying things ─────────────────────────────────────────────

    async def say(self, line: str):
        async for event in self.say_line(line, remember=True):
            yield event

    def advice(self, clause) -> str:
        """What we would do about this clause."""
        if clause.suggestion:
            return speakable(clause.suggestion)
        if clause.questions_for_lawyer and clause.severity != "standard":
            return "I'd ask this before signing. " + speakable(clause.questions_for_lawyer[0])
        return ""

    def offer(self, stop: int) -> str:
        """End with one next step, and not the same one every time."""
        if stop > 0 and stop == len(self.stops) - 1:
            return "That was the last one. Say next, and I'll tell you what to do now."
        if stop == 0:
            self.offered = True
            return "Want to practise asking for that, or shall we go to the next one?"
        if stop % 3 == 0:
            self.offered = True
            return "Do you want to try saying it out loud, or move on?"
        return ["What do you think?", "Shall we carry on?"][stop % 2]

    async def present(self, stop: int):
        """Light up one clause and talk about it, using the analysis we already have."""
        if stop >= len(self.stops):
            if self.at >= len(self.stops):  # already at the end: don't repeat the summary
                again = self.say("That was everything. Ask me anything, or say write the message.")
            else:
                again = self.wrap_up()
            async for event in again:
                yield event
            return
        self.at = stop
        self.waiting = True
        clause = self.looking = self.stops[stop]
        self.session.dispatch(ShowTab(tab="clauses"))
        self.session.dispatch(ShowClause(clause_id=clause.id))
        if stop == 0:
            opening = f"Okay, let's start with {clause.title.lower()}."
        elif stop == len(self.stops) - 1:
            opening = f"Last one, {clause.title.lower()}."
        else:
            links = ["Next is", "Now,", "Then there's", "Also look at"]
            opening = f"{links[(stop - 1) % len(links)]} {clause.title.lower()}."
        line = " ".join(filter(None, [opening, speakable(clause.plain_english),
                                      self.advice(clause), self.offer(stop)]))
        async for event in self.say(line):
            yield event

    async def wrap_up(self):
        """The end: what we found, and what to do now."""
        self.at = len(self.stops)
        self.waiting = False
        self.offered_draft = True
        self.session.dispatch(ShowTab(tab="done"))
        count = len(self.stops)
        names = [c.title.lower() for c in self.stops[:2]]
        line = (f"That's everything. You have {count} point{'s' if count != 1 else ''} to sort out, "
                f"and I'd start with {' and '.join(names)}. "
                "Shall I write the message asking for changes?")
        async for event in self.say(line):
            yield event

    async def draft(self) -> str:
        """Have the model write the message. If that fails, use a plain one."""
        serious = [c for c in self.stops if c.severity == "critical"] or self.stops[:3]
        points = "\n".join(f"- {c.title}. What it says: {c.plain_english} "
                           f"Change wanted: {c.suggestion}" for c in serious[:6])
        ask = (f"Write a message from the person who was asked to sign this {self.analysis.document_type}, "
               "to the other side, asking for changes before signing.\n"
               "Rules: polite and confident, plain English, under 180 words. Start with a greeting, "
               "using the other side's name only if it is given below. Then one sentence saying which "
               "agreement this is about. Then one numbered line for each point. The notes below are "
               "advice to the writer, so turn each into a direct request to the other side that starts "
               "with 'Please'. Never write 'I'd ask'. Never write 'this clause': say what it is about. "
               "Use only facts and figures given below. Do not say anything is illegal or "
               "unenforceable. No subject line, no signature, no markdown, no placeholders in "
               "brackets. End by asking to discuss it.\n"
               f"Summary of the document: {self.analysis.summary}\nPoints:\n{points}")
        try:
            reply = await asyncio.wait_for(
                self.writer.aio.models.generate_content(
                    model=MODEL, contents=ask,
                    config=types.GenerateContentConfig(
                        thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW))),
                timeout=12)
            if reply.text and "[" not in reply.text:
                return reply.text.strip()
        except Exception as err:
            print(f"Message writing failed: {err!r}")
        lines = "\n".join(f"{n}. {c.title}" for n, c in enumerate(serious[:6], 1))
        return ("Hello,\n\nThank you for sending the agreement. Before I sign it, I would like to "
                f"discuss these points:\n\n{lines}\n\nCould we talk about changing them? Thank you.")

    async def write_message(self):
        """A message they can send, built from what we found."""
        async for event in self.say("Give me a moment, I'm writing it."):
            yield event
        text = await self.draft()
        self.session.dispatch(ShowMessage(text=text))
        self.append_note(f"(This draft is now on their screen: {text})")
        async for event in self.say("It's on your screen. Read it, change anything you like, "
                                    "then send it yourself."):
            yield event

    async def explain_simply(self, session: Session):
        """Say the clause again in easier words, not the same ones."""
        clause = self.looking or self.stops[0]
        session.dispatch(ShowTab(tab="clauses"))
        session.dispatch(ShowClause(clause_id=clause.id))
        self.append_note(f"(Explain clause {clause.id}, {clause.title}, much more simply, as if to a "
                         "twelve year old, with one short everyday example. Use new words. Do not "
                         "repeat the wording already used. Three short sentences at most.)")
        self.waiting = True
        async for event in self.respond_with(session, tools=ToolChoice.NONE):
            yield event

    async def jump(self, clause):
        """Go straight to a clause they named."""
        self.looking = clause
        if clause in self.stops:
            self.at = self.stops.index(clause)
        self.waiting = True
        self.session.dispatch(ShowTab(tab="clauses"))
        self.session.dispatch(ShowClause(clause_id=clause.id))
        line = " ".join(filter(None, [f"Sure, {clause.title.lower()}.", speakable(clause.plain_english),
                                      self.advice(clause), "What do you think?"]))
        async for event in self.say(line):
            yield event

    async def start_practice(self, session: Session):
        async for event in self.say("Okay, I'll be the other side now. Say stop when you're done."):
            yield event
        self.practising = True
        self.waiting = False
        self.system_instruction = self.base + ROLEPLAY
        await session.configure(Config(tts=TtsConfig(voice=OTHER_SIDE)))
        session.dispatch(Practice(on=True))
        async for event in self.say("So, you wanted to talk before signing. What's on your mind?"):
            yield event

    async def leave_practice(self, session: Session):
        self.practising = False
        self.system_instruction = self.base
        await session.configure(Config(tts=TtsConfig(voice=VOICE)))
        session.dispatch(Practice(on=False))

    async def stop_practice(self, session: Session):
        await self.leave_practice(session)
        self.append_note("(Practice is over. You are SignSafe again. Tell them one thing they "
                         "did well and one thing to say better, in two sentences. Then ask if "
                         "they want the next part.)")
        self.waiting = True
        async for event in self.respond_with(session, tools=ToolChoice.NONE):
            yield event

    async def next_after_practice(self, session: Session):
        await self.leave_practice(session)
        async for event in self.present(self.at + 1):
            yield event

    # ── deciding what to do with each turn ────────────────────────

    def quick_reply(self, session: Session, said: str):
        """A ready answer for simple requests. None means the model should answer."""
        words = said.split()
        offered, self.offered = self.offered, False
        offered_draft, self.offered_draft = self.offered_draft, False
        if self.practising:
            if MOVE_ON.match(said):
                return self.next_after_practice(session)
            return self.stop_practice(session) if said in STOP else None
        if not self.analysis:
            return None
        if said in GOODBYE:
            session.dispatch(EndCall())
            return self.say("Alright. Take care, and don't sign until you're happy. Bye.")
        if "another document" in said or "new document" in said:
            session.dispatch(NewDocument())
            return self.say("Sure. Pick the new file on your screen.")
        if "download" in words and len(words) <= 8:
            what = "conversation" if {"conversation", "chat", "transcript"} & set(words) else "report"
            session.dispatch(Download(what=what))
            return self.say(f"Downloading your {what} now.")
        if len(words) > 60 and "?" not in self.raw:  # a long ramble: the mic caught other talk
            return self.say("I think I picked up some background talk. Ask me again, or say next.")
        if said in WRAP:
            # "what next" halfway through just means carry on
            if said in {"what next", "whats next"} and self.at < len(self.stops) - 1:
                return self.present(self.at + 1)
            return self.wrap_up()
        if len(words) <= 12 and SIMPLER.search(said):
            return self.explain_simply(session)
        if said in WAIT:
            self.waiting = True
            return self.say("Sure, take your time. Say next when you're ready.")
        if said in WRITE or (offered_draft and agreed(self.raw)):
            return self.write_message()
        if len(words) <= 9 and re.search(r"\b(practi[sc]e|rehearse)\b", said):
            return self.start_practice(session)
        if "lawyer" in words and ("questions" in words or said.startswith("what should i ask")):
            session.dispatch(ShowTab(tab="lawyer"))
            questions = [q for c in self.stops for q in c.questions_for_lawyer][:3]
            if not questions:
                return self.say("I don't have lawyer questions for this one.")
            return self.say("Here are the ones I'd ask first. " + " ".join(map(speakable, questions)))
        if len(words) <= 9 and ("checklist" in words or said.endswith(("before i sign", "before signing"))):
            session.dispatch(ShowTab(tab="checklist"))
            items = [speakable(i.item) for i in self.analysis.checklist][:3]
            if not items:
                return self.say("I don't have a checklist for this one.")
            return self.say("Before you sign. " + " ".join(items) + " Tell me when one is done.")

        moving = len(words) <= 4 and {"next", "start", "starts", "continue", "riskiest"} & set(words)
        if moving and {"start", "riskiest"} & set(words) and self.at >= len(self.stops) - 1:
            return self.present(0)  # they are at the end and want it from the top
        if said in NEXT or moving or MOVE_ON.match(said) or ENDS_NEXT.search(said):
            return self.present(self.at + 1)
        if offered and agreed(self.raw):
            return self.start_practice(session)
        if said in YES and self.waiting:
            return self.present(self.at + 1)
        if said in BACK and self.at >= 0:
            return self.present(max(self.at - 1, 0))
        if said in REPEAT and 0 <= self.at < len(self.stops):
            return self.present(self.at)
        clause = self.clause_asked_for(said)
        return self.jump(clause) if clause else None

    async def respond(self, session: Session):
        """Answer ourselves when we can, or let the model answer."""
        self.raw, self.said = self.said, ""
        said = command(self.raw)
        # asking to move on in the middle of a practice, with more besides: leave it first
        if self.practising and not MOVE_ON.match(said) and re.search(r"\b(go|move) (on )?to the next\b", said):
            await self.leave_practice(session)
            self.append_note("(Practice is over. You are SignSafe again. Answer what they just asked.)")
        ready = self.quick_reply(session, said)
        if ready is not None:
            async for event in ready:
                yield event
            return
        self.waiting = False
        self.on_screen = ""
        spoke, words = False, ""
        async for event in super().respond(session):
            spoke = spoke or isinstance(event, SpeechStart)
            if isinstance(event, SpeechChunk):
                words += event.text
            yield event
        if not self.practising and re.search(r"practi[sc]", words, re.I):
            self.offered = True  # a yes now starts the practice, with the other voice
        if not spoke and self.on_screen:
            async for event in self.say_line(self.on_screen):
                yield event

    # ── what the model can do to the page ─────────────────────────

    @property
    def tools(self):
        return [self.show_clause, self.show_message, self.show_tab, self.tick_item]

    async def show_clause(self, params: ClauseNumber) -> str:
        """Light up a clause on the user's screen while you talk about it."""
        clauses = self.analysis.clauses if self.analysis else []
        clause = next((c for c in clauses if c.id == params.clause_number), None)
        if not clause:
            return "NOT DONE: there is no clause with that number."
        if clause in self.stops:
            self.at = self.stops.index(clause)  # "next" carries on from here
        self.looking = clause
        self.session.dispatch(ShowTab(tab="clauses"))
        self.session.dispatch(ShowClause(clause_id=clause.id))
        self.on_screen = f"{clause.title}. {clause.plain_english}"
        return "Shown."

    async def show_message(self, params: Draft) -> str:
        """Show a draft message on screen for the user to copy and send themselves."""
        self.session.dispatch(ShowMessage(text=params.text))
        self.on_screen = "I have put a draft on your screen. It has not been sent."
        return "Shown. Not sent."

    async def show_tab(self, params: TabName) -> str:
        """Open the lawyer questions or the before-you-sign list. To show a particular
        clause use show_clause instead."""
        if params.tab not in ("clauses", "lawyer", "checklist", "done"):
            return "NOT DONE: there is no such tab."
        self.session.dispatch(ShowTab(tab=params.tab))
        self.on_screen = "I have opened it on your screen."
        return "Opened."

    async def tick_item(self, params: ItemNumber) -> str:
        """Tick a line of the before-you-sign list once the user says it is done."""
        items = self.analysis.checklist if self.analysis else []
        if not 1 <= params.number <= len(items):
            return "NOT DONE: there is no line with that number."
        self.session.dispatch(ShowTab(tab="checklist"))
        self.session.dispatch(TickItem(number=params.number))
        self.on_screen = "Ticked."
        return "Ticked."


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