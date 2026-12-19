import os

from Aspire_Global_RAG import config

WEIGHTS = {"ceo": 0.30, "finance": 0.30, "marketing": 0.20, "product": 0.20}
SCORES = {"proceed": 1, "pilot": 0.5, "investigate": 0, "defer": -0.5, "reject": -1}
VERSION = "srs2-debate-v1"


def settings():
    rounds = os.getenv("DEBATE_MAX_ROUNDS", "2")
    mode = os.getenv("DEBATE_LLM_MODE", "free")
    if rounds not in ("1", "2", "3") or mode not in ("free", "fallback", "paid"):
        raise ValueError("Check DEBATE_MAX_ROUNDS (1..3) and DEBATE_LLM_MODE")
    return {
        "max_rounds": int(rounds),
        "mode": mode,
        "weights": WEIGHTS.copy(),
        "prompt": VERSION,
        "evaluation": config.EVALUATION_MODE,
    }


ACTIVE = settings()
