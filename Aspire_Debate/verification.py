"""Check saved M6 claims and each revised argument against role-local sources."""

import json
import re
from typing import Literal

from pydantic import Field

from Aspire_Global_RAG.scenario import Contract


class Verdict(Contract):
    claim: str
    status: Literal["supported", "unsupported", "unverified"]
    source: str = ""
    quote: str = Field(default="", max_length=320)


def evidence(data, positions):
    claims = {}
    excerpts = {}
    for role, p in positions.items():
        refs = data["positions"][role]["refs"]
        items = p.get("claims", [])
        if not items:
            items = [{"text": p["reason"], "refs": p["refs"]}]
        for i, item in enumerate(items, 1):
            aliases = []
            for ref in item["refs"]:
                key = f"{role}-S{refs.index(ref) + 1}"
                source = data["sources"][role][ref]
                excerpts[key] = str(
                    source.get("text") or json.dumps(source, ensure_ascii=False)
                )[:950]
                aliases.append(key)
            claims[f"{role}-{i}"] = {"text": item["text"], "sources": aliases}
    return {"claims": claims, "excerpts": excerpts}


def numbers(text):
    return set(re.findall(r"(?<!\w)[+-]?\d+(?:\.\d+)?%?", text.replace(",", "")))


def assess(bundle, verdicts):
    results = {}
    for key, claim in bundle["claims"].items():
        matching = [v for v in verdicts if v.claim == key]
        record = {**claim, "status": "unverified"}
        results[key] = record
        if len(matching) != 1:
            continue
        verdict = matching[0]
        if verdict.source not in claim["sources"] or len(verdict.quote) < 8:
            continue
        if verdict.quote not in bundle["excerpts"][verdict.source]:
            continue
        if verdict.status == "supported" and numbers(claim["text"]) - numbers(
            verdict.quote
        ):
            continue
        record.update(status=verdict.status, source=verdict.source, quote=verdict.quote)
    return results
