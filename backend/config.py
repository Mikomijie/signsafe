"""SignSafe configuration — reads .env and exports settings."""

import os
from dotenv import load_dotenv

load_dotenv()

# Document Analysis (OpenRouter)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_MODEL = "openrouter/auto"

# Voice Brain (Google Gemini — free from aistudio.google.com)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

# Voqalize Agent (from app.voqalize.com agent credentials)
VOQALIZE_AGENT_SECRET = os.getenv("VOQALIZE_AGENT_SECRET", "")
VOQALIZE_CORTEX_URL = os.getenv("VOQALIZE_CORTEX_URL", "")

# Server
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))