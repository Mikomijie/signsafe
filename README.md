# SignSafe

**Understand a legal document before you sign it, by talking to it.**

Upload a contract, lease, job offer or loan agreement. SignSafe explains each clause in simple words, shows what is risky, tells you what to ask for, and lets you practise asking. A voice agent leads the whole session and moves the page for you.

SignSafe explains documents. It is not a lawyer.

Built for the Developers Assemble hackathon by Voqalize and communityX.

---

## Contents

1. [The problem](#the-problem)
2. [What you can do](#what-you-can-do)
3. [Talking to SignSafe](#talking-to-signsafe)
4. [How Voqalize is used](#how-voqalize-is-used)
5. [How it works](#how-it-works)
6. [Tech stack](#tech-stack)
7. [Project layout](#project-layout)
8. [Run it on your computer](#run-it-on-your-computer)
9. [Settings](#settings)
10. [API](#api)
11. [Privacy and security](#privacy-and-security)
12. [Current limits](#current-limits)
13. [Troubleshooting](#troubleshooting)

---

## The problem

People sign agreements they do not understand. The wording is hard, a lawyer costs money, and by the time a penalty or a bond matters, the signature is already on the page.

SignSafe turns that wording into plain language and then helps with the next step: what to ask the other side to change, and how to say it.

## What you can do

- **Upload a PDF** (up to 10 MB) or paste the text.
- **Read each clause in simple words**, riskiest first, marked Serious, To check or Fine.
- **See the legal wording** behind any explanation.
- **See what to ask for** on risky and unclear clauses.
- **Talk it through** by voice, or type if you cannot speak.
- **Tap instead of talking**: Explain it simpler, What would you do, Let me practise, Write the message.
- **Follow along**: the page shows the clause being discussed and lights up the part being read.
- **Track progress** through the clauses.
- **Practise the conversation** with a second voice that plays the other side.
- **Get a draft message** to copy or open in WhatsApp. SignSafe never sends it for you.
- **Check the list** of things to verify before signing.
- **Download** the report as a PDF and the conversation as text.
- **Come back later**: your results are saved under your account.

## Talking to SignSafe

The call starts after you upload. Speak normally. These are examples, not fixed commands.

| You say | What happens |
|---|---|
| "Start with the riskiest" | It opens the first serious clause and explains it |
| "Next" or "go back" | The page moves with you |
| "Show me the bond one" | It jumps to that clause |
| "Explain it simpler" | It says it again in easier words |
| "What would you do?" | It gives its view and the changes to ask for |
| "Wait" or "let me write that down" | It waits until you are ready |
| "Let me practise" | Another voice plays the other side |
| "Stop" | Practice ends and you get feedback |
| "Write the message" | A draft appears on the page |
| "What should I ask a lawyer?" | It opens the lawyer questions |
| "Download the report" | The print window opens so you can save a PDF |
| "Goodbye" | It says goodbye and ends the call |

SignSafe does not move to the next clause by itself. You decide when.

## How Voqalize is used

Voqalize is the centre of the app, not an add-on. The agent logic (the "brain") is our own Python program, connected to Voqalize with its agent SDK.

| Voqalize feature | How SignSafe uses it |
|---|---|
| Self-hosted brain | `backend/brain.py` decides every reply |
| Speech to text and text to speech | The whole session can be done by voice |
| Actions sent to the page | Show a clause, open a tab, tick an item, show a draft, download, end the call |
| Events sent from the page | The agent knows which clause you tapped, so "this one" makes sense |
| Tool calling | The model can move the page while it answers |
| Voice switching | A different voice plays the other side in practice |
| Idle handling | It stays quiet while you read or write, then checks in |
| Late reply filler | It says it is still checking if an answer is slow |
| Session data | Only the document id is passed when a call starts |
| Live transcript | Words appear on screen and drive the highlighting |

Common requests such as "next" are answered by our own code, so they are fast and the page always follows. Open questions go to Gemini.

## How it works

```
  Browser (React)
      |
      |  1. upload PDF, log in, open results
      v
  API (FastAPI)  ------>  Gemini: splits the document into clauses
      |                   OpenRouter: backup if Gemini is busy
      |  2. saves the result, asks Voqalize for a call
      v
  Voqalize  <----- voice ----->  Browser
      ^
      |  3. words in, replies and page actions out
      v
  Brain (brain.py)  ------>  Gemini: answers open questions
```

1. The PDF is read, then deleted. Gemini returns clauses, risk levels, suggestions, lawyer questions and a checklist.
2. The page asks our API to start a call. The secret key stays on the server.
3. The brain loads your saved result and leads the conversation.

If the main Gemini model is busy, the analyser tries a second Gemini model, then OpenRouter.

## Tech stack

| Part | Technology |
|---|---|
| Web app | React, TypeScript, Vite, plain CSS |
| Voice in the browser | Pipecat client with the Voqalize transport |
| API | Python, FastAPI |
| Database | SQLite through SQLModel |
| Accounts | Argon2 password hashing, signed login tokens (JWT) |
| Voice agent | Voqalize Agent SDK |
| AI models | Google Gemini, with OpenRouter as backup for analysis |
| PDF reading | PyPDF2 |

## Project layout

```
signsafe/
  backend/
    main.py          API: upload, saved documents, results
    auth.py          sign up, log in
    voice.py         starts a Voqalize call
    brain.py         the voice agent
    analyzer.py      turns a document into clauses
    models.py        shapes of the data
    database.py      tables
    config.py        reads the settings
    requirements.txt
    .env.example
  frontend/
    public/          logo
    src/
      api.ts         talks to the API
      App.tsx        picks the page
      components/    landing, login, upload, documents, results, voice
```

## Run it on your computer

### You need

- Python 3.12 or newer
- Node.js 20.19 or newer (or 22.12 or newer)
- A Google Gemini API key from https://aistudio.google.com/apikey
- A Voqalize account with a **self-hosted** agent: its agent id and secret key
- An OpenRouter key (only used as a backup)

### 1. Get the code

```bash
git clone https://github.com/Mikomijie/signsafe.git
cd signsafe
```

### 2. Set up the backend

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env` (see [Settings](#settings)). Never commit this file.

### 3. Set up the web app

```bash
cd frontend
npm install
```

### 4. Run three terminals

```bash
# Terminal 1: the API
cd backend
python -m uvicorn main:app --reload

# Terminal 2: the voice agent
cd backend
python brain.py

# Terminal 3: the web app
cd frontend
npm run dev
```

Wait until terminal 2 says it is connected, then open http://localhost:5173, create an account and upload a PDF.

## Settings

Backend, in `backend/.env`:

| Name | Needed | What it is |
|---|---|---|
| `GOOGLE_API_KEY` | Yes | Gemini key |
| `VOQALIZE_AGENT_ID` | Yes | Id of your Voqalize agent |
| `VOQALIZE_AGENT_SECRET` | Yes | Secret key of that agent |
| `VOQALIZE_CORTEX_URL` | Yes | `wss://cortex.prod.voqalize.com/agent` |
| `JWT_SECRET` | Yes | A long random text used to sign logins |
| `OPENROUTER_API_KEY` | Backup | OpenRouter key |
| `FRONTEND_URL` | When hosted | Address of the web app |
| `DATABASE_URL` | No | Defaults to `sqlite:///signsafe.db` |
| `PORT` | No | Defaults to 8000 |
| `SIGNSAFE_MODEL` | No | Model used by the voice agent |
| `SIGNSAFE_ANALYSIS_MODEL` | No | Main model used to analyse documents |

Make a `JWT_SECRET` with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Web app: set `VITE_API_URL` if the API is not on http://localhost:8000.

## API

All routes except the health check, sign up and log in need a login token.

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Health check |
| POST | `/api/auth/signup` | Create an account |
| POST | `/api/auth/login` | Log in |
| GET | `/api/auth/me` | Who is logged in |
| POST | `/api/analyze` | Analyse a PDF |
| POST | `/api/analyze-text` | Analyse pasted text |
| GET | `/api/documents` | Your saved documents |
| GET | `/api/analysis/{analysis_id}` | One saved result |
| POST | `/api/call/{analysis_id}` | Start a voice call |

## Privacy and security

- The uploaded PDF is deleted as soon as its text has been read.
- The results are saved, including short quotes from each clause.
- Document text is sent to Google Gemini, and to OpenRouter if the backup is used.
- During a call, what you say and what SignSafe says pass through Voqalize.
- Passwords are stored as Argon2 hashes, never as plain text.
- Each person can only open their own documents.
- API keys stay on the server.

Do not upload a document you are not allowed to share with these services.

## Current limits

- Scanned pictures of documents cannot be read. The PDF must contain text.
- Only about the first 30,000 characters and up to 12 clauses are analysed.
- The page and the message are in English. The voice also speaks Hindi, Tamil, Kannada and Marathi.
- Ticked checklist items are not saved after you leave the page.
- The number of calls at the same time depends on your Voqalize plan.
- The AI can be wrong. Check important points with a lawyer.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Could not import module "main"` | Run the command from inside `backend` |
| Voice does not start | Check that `python brain.py` is running and connected |
| "Could not reach the voice service" | Check your internet, then read the `Call failed` line in terminal 1 |
| Analysis is slow or fails | The AI model may be busy. Try again after a minute |
| No microphone | Allow it in the browser, or type your question |