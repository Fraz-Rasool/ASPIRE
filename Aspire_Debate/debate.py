import asyncio
import re

from Aspire_Agents.runner import money

from . import prompts, targeting, verification
from .contracts import Revision
from .contradictions import Findings, identify


class Debate:
    def __init__(self, job, ask, save, events):
        self.data = job["inputs"]
        self.limit = job["policy"]["max_rounds"]
        self.ask = ask
        self.save = save
        self.saved = {(e["round"], e["stage"]): e["payload"] for e in events}

    def snapshot(self, positions):
        return {
            "proposal": self.data["proposal"],
            "scope": self.data["scenario"]["geography"],
            "positions": {
                r: {
                    k: p[k]
                    for k in ("stance", "reason", "objection", "constraints", "limited")
                }
                for r, p in positions.items()
            },
        }

    async def check(self, n, positions):
        if (n, "check") in self.saved:
            return self.saved[n, "check"]
        bundle = verification.evidence(self.data, positions)
        verdicts = []
        error = None
        try:
            raw = await self.ask(
                n,
                "check",
                prompts.messages(prompts.CHECK, {**self.snapshot(positions), **bundle}),
                0,
            )
            findings = Findings.model_validate_json(raw)
            conflicts = identify(positions, findings)
            verdicts = findings.verdicts
        except (ValueError, RuntimeError, TimeoutError, TypeError) as exc:
            error = type(exc).__name__
            conflicts = identify(positions, Findings(disputes=[]))
        result = {
            "conflicts": conflicts,
            "detection_error": error,
            "claim_checks": verification.assess(bundle, verdicts),
        }
        result["groups"] = targeting.group_issues(
            positions, result, self.data["scenario"]
        )
        await self.save(n, "check", result)
        return result

    async def revise(self, n, role, positions, check):
        if (n, role) in self.saved:
            return self.saved[n, role]
        old = positions[role]
        if role not in targeting.targets(check, positions):
            kept = {**old, "source": "unchanged", "addressed": []}
            await self.save(n, role, kept)
            return kept
        issues = {
            k: v["issue"]
            for k, v in check["conflicts"].items()
            if role in (v.get("left", role), v.get("right", role))
        }
        if check.get("groups"):
            issues = {
                k: v["issue"]
                for k, v in check["groups"].items()
                if role in v["roles"] and not v["needs"]
            }
        if not issues:
            issues = {
                "verification": "Verification or a prior reply was unavailable. Compare your recommendation with peers and flag unresolved issues."
            }
        sources = self.data["sources"][role]
        # A rebuttal cannot erase a role's access to its other original citations.
        original = self.data["positions"][role]
        allowed = {f"S{i}": ref for i, ref in enumerate(original["refs"], 1)}
        facts = {
            k: str(sources[ref].get("text") or sources[ref])[:420]
            for k, ref in allowed.items()
        }
        data = {
            **self.snapshot(positions),
            "role": role,
            "original_recommendation": original["reason"],
            "metric": original.get("metric"),
            "trigger": original.get("trigger"),
            "issues": issues,
            "claim_checks": {
                key: value
                for key, value in check.get("claim_checks", {}).items()
                if key.startswith(role + "-")
            },
            "pending_evidence": [
                v["needs"] for v in check.get("groups", {}).values() if v["needs"]
            ],
            "sources": facts,
            "constraints": self.data["scenario"]["constraints"],
            "assumptions": self.data["scenario"]["assumptions"],
            "gaps": old["gaps"][:5],
        }
        messages = prompts.messages(prompts.REVISE, data)
        result = None
        for attempt in range(2):
            raw = ""
            try:
                raw = await self.ask(n, role, messages, attempt)
                reply = Revision.model_validate_json(raw)
                if (
                    set(reply.addressed) - issues.keys()
                    or set(reply.refs) - allowed.keys()
                    or set(
                        re.findall(r"\bS[0-9]+\b", reply.reason + " " + reply.objection)
                    )
                    - set(reply.refs)
                    or (allowed and not reply.refs)
                ):
                    raise ValueError(
                        "Copy source IDs from sources and conflict IDs from issues"
                    )
                if old["limited"] and reply.stance == "proceed":
                    raise ValueError("Respect limited evidence")
                if list(money(reply.reason + " " + reply.objection)):
                    raise ValueError("Keep monetary amounts in the saved evidence only")
                result = {
                    **old,
                    "source": "revision",
                    "claims": [],
                    "stance": reply.stance,
                    "reason": reply.reason,
                    "objection": reply.objection,
                    "refs": [allowed[k] for k in dict.fromkeys(reply.refs)],
                    "addressed": reply.addressed,
                    "error": None,
                }
                break
            except ValueError:
                error = "InvalidRevision"
                messages = messages + [
                    {"role": "assistant", "content": raw[:2600]},
                    {
                        "role": "user",
                        "content": "Correct the JSON. Match the required shape, use exact IDs, avoid amounts and respect the evidence limit.",
                    },
                ]
            except (RuntimeError, TimeoutError, TypeError) as exc:
                error = type(exc).__name__
                break
        if result is None:
            result = {**old, "source": "carried", "error": error, "addressed": []}
        await self.save(n, role, result)
        return result

    async def round(self, n, positions, check):
        roles = sorted(positions)
        replies = await asyncio.gather(
            *(self.revise(n, r, positions, check) for r in roles)
        )
        return dict(zip(roles, replies))
