"""SignSafe configuration: reads .env and exports settings."""

import os
from dotenv import load_dotenv

load_dotenv()

# Document analysis (OpenRouter)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = "openrouter/auto"

# Uploads
UPLOAD_DIR = "uploads"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}

# Voice brain (Google Gemini)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")

# Voqalize
VOQALIZE_AGENT_SECRET = os.getenv("VOQALIZE_AGENT_SECRET", "")
VOQALIZE_CORTEX_URL = os.getenv("VOQALIZE_CORTEX_URL", "")
VOQALIZE_AGENT_ID = os.getenv("VOQALIZE_AGENT_ID", "")

# Login and database
JWT_SECRET = os.getenv("JWT_SECRET", "")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///signsafe.db")

# Server
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))