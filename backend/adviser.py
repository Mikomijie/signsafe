"""The adviser people talk to: brain.py, plus other languages and more ways of asking.

Run this one:  python adviser.py
"""

import asyncio
import re

from google import genai
from voqalize.sdk import Action, RequestRejected, Session, SpeechChunk, serve
from voqalize.sdk.voice import ToolChoice
from voqalize.sdk.wire import AckConfig, Config, LateConfig, SttConfig, TtsConfig

from brain import (
    ENDS_NEXT, MOVE_ON, NEXT, SIMPLER, VOICE, ClauseNumber, Draft, EndCall, ShowClause,
    ShowMessage, ShowTab, SignSafeBrain, TabName, agreed, command,
)
from config import GOOGLE_API_KEY, VOQALIZE_AGENT_SECRET, VOQALIZE_CORTEX_URL

INDIAN_VOICE = "aurivox-1/aditya"

# name: (language tag, how people say the name, what to say while thinking)
LANGUAGES = {
    "English": ("en", ("english", "अंग्रेज़ी", "अंग्रेजी", "इंग्लिश"), "One moment."),
    "Hindi": ("hi", ("hindi", "हिंदी", "हिन्दी"), "एक पल।"),
    "Tamil": ("ta", ("tamil", "தமிழ்"), "ஒரு நிமிடம்."),
    "Kannada": ("kn", ("kannada", "ಕನ್ನಡ"), "ಒಂದು ಕ್ಷಣ."),
    "Marathi": ("mr", ("marathi", "मराठी"), "एक क्षण."),
}
ASKING = re.compile(r"speak|talk|switch|change|use|continue|explain|say|language|\bin\b|बोल|भाषा")
OTHER_LANGUAGE = re.compile(r"\b(yoruba|hausa|igbo|pidgin|french|spanish|arabic|bengali|telugu)\b|"
                            r"\b(another|other|change( the)?) language\b")
NEXT_WORDS = re.compile("अगला|अगले|आगला|आगे")
# "message likho", heard in Hindi or in English letters
HINDI_WRITE = re.compile(r"(message|massage|मैसेज|मेसेज|संदेश|ईमेल).*(लिख|बना|\bli(kh|ko|co|ku))|"
                         r"(लिख|बना).*(मैसेज|मेसेज|संदेश|ईमेल)")

# "help me write a message I can send them", "draft an email"
WRITE_ASK = re.compile(r"\b(write|draft|compose|prepare|type)\b.*\b(message|email|mail|letter|it)\b")
# "I can't see the texts or the writing"
SEE_AGAIN = re.compile(r"\b(see|show|open|where)\b.*\b(message|draft|email|letter|writing|text|texts)\b")
ADVICE = re.compile(r"\b(one ?liner|one line|your advice|any advice|give me advice|i need advice|"
                    r"advise me|what do you advise|should i sign|would you sign)\b")

def language_asked_for(raw: str, current: str) -> str | None:
    """The language they asked to switch to, if it is not the one we are speaking."""
    for name, (tag, spellings, _) in LANGUAGES.items():
        if tag != current and any(s in raw for s in spellings):
            if len(raw.split()) <= 3 or ASKING.search(raw):
                return name
    return None


class SetFace(Action):
    """The face on the page should match the voice: "emily" or "aditya"."""
    face: str


class Adviser(SignSafeBrain):
    def __init__(self, *, client: genai.Client) -> None:
        super().__init__(client=client)
        self.language = "en"
        self.language_name = "English"
        self.english_base = self.base
        self.letter = ""     # the last message we wrote
        self.drew = False    # did this turn really put the message on screen?
        self.moved = False   # did the model change the page?

    async def on_session_start(self, session: Session) -> None:
        await super().on_session_start(session)
        self.english_base = self.base + (
            "\nNever say something is on their screen unless you called the tool that puts it there.")
        self.base = self.system_instruction = self.english_base
        # Voqalize's own "Sure, let's do it" clashes with our replies, above all in practice
        config = dict(ack=AckConfig(enabled=False))
        if session.can_late:
            config["late"] = LateConfig(after_ms=6000, text="One moment.")
        await session.configure(Config(**config))

    async def greet(self, session: Session) -> str:
        line = await super().greet(session)
        return line + " I can speak Hindi too, if you prefer." if self.analysis else line

    # ── languages ─────────────────────────────────────────────────

    async def switch(self, session: Session, name: str) -> bool:
        tag, _, wait = LANGUAGES[name]
        english = tag == "en"
        config = dict(
            tts=TtsConfig(voice=VOICE if english else INDIAN_VOICE, language=tag),
            stt=SttConfig(model="audira" if english else "audira-multi",
                          languages=["en"] if english else [tag, "en"], patience=7),
        )
        if session.can_late:
            config["late"] = LateConfig(after_ms=6000, text=wait)
        try:
            await session.configure(Config(**config))
        except RequestRejected as error:
            print(f"Could not switch to {name}: {error}")
            return False
        self.language, self.language_name = tag, name
        session.dispatch(SetFace(face="emily" if english else "aditya"))
        rule = "" if english else (
            f"\nSpeak only {name}, in its own script, in simple everyday words. "
            "Any message you write for them to send stays in English.")
        self.base = self.system_instruction = self.english_base + rule
        return True

    async def speak_in(self, session: Session, name: str):
        if not await self.switch(session, name):
            async for event in self.say("Sorry, I can't switch to that language right now."):
                yield event
        elif name == "English":
            async for event in self.say("Okay, back to English. Say next to carry on."):
                yield event
        else:
            async for event in self.tell(session, f"(From now on speak {name}. In one short "
                                         f"sentence in {name}, say you will, and ask if you should "
                                         "carry on with the document.)"):
                yield event

    async def tell(self, session: Session, note: str):
        """Have the model say something, in whatever language we are speaking."""
        self.append_note(note)
        async for event in self.respond_with(session, tools=ToolChoice.NONE):
            yield event

    # Our ready-made lines are in English, so in other languages the model says them.

    async def present(self, stop: int):
        if self.language == "en" or (stop >= len(self.stops) and self.at < len(self.stops)):
            async for event in super().present(stop):
                yield event
            return
        if stop >= len(self.stops):
            async for event in self.tell(self.session, f"(You have covered every clause. In {self.language_name}, "
                                         "say so and offer to write the message.)"):
                yield event
            return
        self.at, self.waiting = stop, True
        clause = self.looking = self.stops[stop]
        self.session.dispatch(ShowTab(tab="clauses"))
        self.session.dispatch(ShowClause(clause_id=clause.id))
        async for event in self.tell(self.session, f"(Clause {clause.id}, {clause.title}, is now on "
                                     f"screen. In {self.language_name}, say what it means and what to "
                                     "ask for, then ask if they want the next one.)"):
            yield event

    async def wrap_up(self):
        if self.language == "en":
            async for event in super().wrap_up():
                yield event
            return
        self.at, self.waiting, self.offered_draft = len(self.stops), False, True
        self.session.dispatch(ShowTab(tab="done"))
        async for event in self.tell(self.session, f"(That was the last clause. In {self.language_name}, "
                                     "say what to change first and offer to write the message.)"):
            yield event

    async def jump(self, clause):
        if self.language != "en" and clause in self.stops:
            async for event in self.present(self.stops.index(clause)):
                yield event
            return
        async for event in super().jump(clause):
            yield event

    async def start_practice(self, session: Session):
        if self.language != "en" and await self.switch(session, "English"):
            async for event in self.say("Practice is in English for now."):
                yield event
        async for event in super().start_practice(session):
            yield event

    # ── the message ───────────────────────────────────────────────

    async def draft(self) -> str:
        self.letter = await super().draft()
        return self.letter

    async def write_message(self):
        self.drew = True
        if self.language == "en":
            async for event in super().write_message():
                yield event
            return
        text = await self.draft()
        self.session.dispatch(ShowMessage(text=text))
        async for event in self.tell(self.session, f"(The message, in English, is now on their screen. "
                                     f"In {self.language_name}, ask them to read it and send it themselves.)"):
            yield event

    async def show_message(self, params: Draft) -> str:
        """Show a draft message on screen for the user to copy and send themselves."""
        self.letter, self.drew, self.moved = params.text, True, True
        result = await super().show_message(params)
        self.on_screen = ""
        return result

    # The model sometimes moves the page and says nothing. brain.py then just reads the
    # clause out, which does not answer a question. Here we ask it to answer instead.

    async def show_clause(self, params: ClauseNumber) -> str:
        """Light up a clause on the user's screen while you talk about it."""
        result = await super().show_clause(params)
        self.moved, self.on_screen = self.moved or result == "Shown.", ""
        return result

    async def show_tab(self, params: TabName) -> str:
        """Open the lawyer questions or the before-you-sign list. To show a particular
        clause use show_clause instead."""
        result = await super().show_tab(params)
        self.moved, self.on_screen = self.moved or result == "Opened.", ""
        return result

    async def show_again(self, session: Session):
        self.drew = True
        session.dispatch(ShowMessage(text=self.letter))
        if self.language == "en":
            async for event in self.say("Here it is, on your screen."):
                yield event
        else:
            async for event in self.tell(session, "(Their message is on screen again. Tell them briefly.)"):
                yield event

    async def advise(self, session: Session):
        first = " and ".join(c.title.lower() for c in self.stops[:2])
        if self.language == "en":
            async for event in self.say(f"My advice: don't sign it yet. Get {first} changed first. "
                                        "It's your choice, and I'm not a lawyer."):
                yield event
        else:
            async for event in self.tell(session, f"(In {self.language_name}, give your advice in one "
                                         f"sentence: do not sign yet, get {first} changed first.)"):
                yield event

    # ── deciding what to do ───────────────────────────────────────

    def quick_reply(self, session: Session, said: str):
        if self.practising or not self.analysis:
            return super().quick_reply(session, said)
        # "yess", "yeahh" and "yep" are all yes
        self.raw = re.sub(r"\b(yes+|yea+h*|yep|yup)\b", "yes", self.raw, flags=re.I)
        raw, said = self.raw.lower(), command(self.raw)
        words = said.split()
        offered_draft = self.offered_draft

        def answer(reply):
            self.offered = self.offered_draft = False
            return reply

        name = language_asked_for(raw, self.language)
        if name:
            return answer(self.speak_in(session, name))
        if OTHER_LANGUAGE.search(said) and len(words) <= 12:
            return answer(self.say("I can speak English, Hindi, Tamil, Kannada or Marathi. Which one?"))
        if self.letter and len(words) <= 20 and SEE_AGAIN.search(said):
            return answer(self.show_again(session))
        if HINDI_WRITE.search(raw) or (len(words) <= 45 and WRITE_ASK.search(said) and "down" not in words):
            return answer(self.write_message())
        if len(words) <= 40 and ADVICE.search(said):
            return answer(self.advise(session))

        if self.language == "en":
            return super().quick_reply(session, said)
        if offered_draft and (agreed(self.raw) or re.search("हाँ|हां", raw)):
            return answer(self.write_message())
        if said in NEXT or MOVE_ON.match(said) or ENDS_NEXT.search(said) or (
                len(raw.split()) <= 5 and NEXT_WORDS.search(raw)):
            return answer(self.present(self.at + 1))
        if len(words) <= 12 and SIMPLER.search(said):
            return answer(self.explain_simply(session))
        if len(words) <= 9 and re.search(r"\b(practi[sc]e|rehearse)\b", said):
            return answer(self.start_practice(session))
        if said in {"bye", "goodbye", "end call"}:
            session.dispatch(EndCall())
            return answer(self.tell(session, "(Say a short goodbye.)"))
        return answer(None)

    async def respond(self, session: Session):
        """Make sure a question gets an answer, and a promised draft really shows up."""
        self.drew, self.moved, words = False, False, ""
        async for event in super().respond(session):
            if isinstance(event, SpeechChunk):
                words += event.text
            yield event
        if self.moved and not words.strip():
            self.append_note("(The page now shows it. Answer their last words out loud, directly, "
                             f"in {self.language_name}, in one to three short sentences.)")
            async for event in self.respond_with(session, tools=ToolChoice.NONE):
                yield event
        elif not self.drew and re.search(r"draft.*screen|screen.*draft", words, re.I):
            session.dispatch(ShowMessage(text=self.letter or await self.draft()))


async def main() -> None:
    client = genai.Client(api_key=GOOGLE_API_KEY)
    await serve(
        lambda: Adviser(client=client),
        api_key=VOQALIZE_AGENT_SECRET,
        cortex_url=VOQALIZE_CORTEX_URL,
        version="0.2.0",
    )


if __name__ == "__main__":
    asyncio.run(main())