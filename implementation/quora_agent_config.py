#!/usr/bin/env python3
"""
Quora Answer Agent Configuration

Environment variables needed in .env:
    QUORA_EMAIL=your_quora_email
    QUORA_PASSWORD=your_quora_password
    NEON_DATABASE_URL=your_database_url
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ============================================================
# QUORA CREDENTIALS
# ============================================================
QUORA_EMAIL = os.getenv("QUORA_EMAIL", "")
QUORA_PASSWORD = os.getenv("QUORA_PASSWORD", "")

# ============================================================
# BRAND/BUSINESS INFO (customize for your brand)
# ============================================================
BRAND_NAME = os.getenv("BRAND_NAME", "AgenticOS")
BRAND_DESCRIPTION = os.getenv("BRAND_DESCRIPTION", "AI automation platform")
BRAND_URL = os.getenv("BRAND_URL", "https://agenticos.com")

# Topics to search for questions (customize these)
SEARCH_TOPICS = [
    "AI automation",
    "business automation",
    "cold email outreach",
    "lead generation",
    "sales automation",
    "AI agents",
    "marketing automation",
    "startup tools",
]

# ============================================================
# RATE LIMITING (be conservative to avoid bans)
# ============================================================
DELAY_BETWEEN_ANSWERS = int(os.getenv("QUORA_DELAY_BETWEEN_ANSWERS", 300))  # 5 minutes
DELAY_BETWEEN_SEARCHES = int(os.getenv("QUORA_DELAY_BETWEEN_SEARCHES", 60))  # 1 minute
MAX_ANSWERS_PER_DAY = int(os.getenv("QUORA_MAX_ANSWERS_PER_DAY", 5))  # Conservative
BATCH_SIZE = int(os.getenv("QUORA_BATCH_SIZE", 3))

# ============================================================
# BROWSER SETTINGS
# ============================================================
HEADLESS = os.getenv("QUORA_HEADLESS", "false").lower() == "true"
SLOW_MO = int(os.getenv("QUORA_SLOW_MO", 100))

# ============================================================
# FILE PATHS
# ============================================================
BASE_DIR = Path(__file__).parent
SESSION_FILE = str(BASE_DIR / "quora_session.json")
ANSWERS_LOG_FILE = str(BASE_DIR / "quora_answers_log.csv")

# ============================================================
# URLS
# ============================================================
QUORA_BASE_URL = "https://www.quora.com"
QUORA_LOGIN_URL = "https://www.quora.com/"
QUORA_SEARCH_URL = "https://www.quora.com/search?q="

# ============================================================
# DATABASE
# ============================================================
DATABASE_URL = os.getenv("NEON_DATABASE_URL") or os.getenv("DATABASE_URL", "")

# ============================================================
# ANSWER TEMPLATES (AI will customize these)
# ============================================================
ANSWER_STYLE = """
Write helpful, informative answers that:
1. Actually answer the question thoroughly
2. Provide real value and actionable insights
3. Mention {brand_name} naturally IF relevant (don't force it)
4. Sound like a knowledgeable human, not a bot
5. Use formatting (bullet points, paragraphs) for readability
6. Be 150-400 words - comprehensive but not overwhelming
"""

def validate_config():
    """Validate required configuration."""
    errors = []
    
    if not QUORA_EMAIL:
        errors.append("QUORA_EMAIL not set in .env")
    if not QUORA_PASSWORD:
        errors.append("QUORA_PASSWORD not set in .env")
    
    if errors:
        raise ValueError("\n".join(errors))

def print_config():
    """Print current configuration (masking sensitive data)."""
    print("\n" + "=" * 60)
    print("🔍 Quora Answer Agent Configuration")
    print("=" * 60)
    print(f"   Email: {QUORA_EMAIL[:3]}***" if QUORA_EMAIL else "   Email: NOT SET")
    print(f"   Brand: {BRAND_NAME}")
    print(f"   Topics: {len(SEARCH_TOPICS)} configured")
    print(f"   Delay between answers: {DELAY_BETWEEN_ANSWERS}s")
    print(f"   Max answers/day: {MAX_ANSWERS_PER_DAY}")
    print(f"   Headless: {HEADLESS}")
    print(f"   Session: {SESSION_FILE}")
    print("=" * 60 + "\n")

