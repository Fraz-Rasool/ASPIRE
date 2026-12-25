import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(os.getenv("ASPIRE_ENV", ROOT / "_dev/rag.env"))


def flag(key, default=False):
    value = os.getenv(key, str(default)).lower()
    if value not in ("true", "false"):
        raise ValueError(key)
    return value == "true"


LIVE_MODE = flag("LIVE_MODE")
LLM_MODE = os.getenv("LLM_MODE", "free")
AGENT_LLM_MODE = os.getenv("AGENT_LLM_MODE") or LLM_MODE
if AGENT_LLM_MODE not in {"free","paid","fallback"}:
    raise ValueError("AGENT_LLM_MODE must be free, paid or fallback")
EVALUATION_MODE = flag("EVALUATION_MODE")
PIN = os.getenv("PINNED_MODEL", "")
if LLM_MODE not in {"free", "fallback", "paid"} or (
    EVALUATION_MODE and (LIVE_MODE or not PIN)
):
    raise ValueError(
        "Check LLM_MODE. Evaluation requires frozen mode and a pinned model"
    )
EXTERNAL = LIVE_MODE and not EVALUATION_MODE and flag("EXTERNAL_SEARCH")
DB = os.environ.get("DB_CONNECTION", "")
INGEST = os.getenv("INGEST_URL", "http://127.0.0.1:8000")
VERSION = "live" if LIVE_MODE else "kb_pilot_v6"
MANIFEST = "abe9e51782c906e32646020375ddcd36b3f90c9c8f93eb8ca185197bff93218f"
PROMPT = "scenario-v1"
EVIDENCE_POLICY = "regional-coverage-v4-numeric"
MIN_BODY_WORDS = 30
