from itertools import combinations

from pydantic import Field

from Aspire_Agents.contracts import Role
from Aspire_Global_RAG.scenario import Contract

from .constraints import assessment
from .contracts import Conflict
from .verification import Verdict


class Dispute(Contract):
    left: Role
    right: Role
    issue: str = Field(min_length=3, max_length=450)


class Findings(Contract):
    verdicts: list[Verdict] = Field(default_factory=list, max_length=20)
    disputes: list[Dispute] = Field(max_length=6)


def identify(positions, findings):
    conflicts = {}

    def add(left, right, kind, issue, key=None):
        a, b = positions[left], positions[right]
        cid = f"{left}-{right}-{kind}" + (f"-{key}" if key else "")
        value = Conflict(
            left=left,
            right=right,
            kind=kind,
            issue=issue,
            left_statement=a["constraints"][key] if key else a["reason"],
            right_statement=b["constraints"][key] if key else b["reason"],
            refs=list(dict.fromkeys(a["refs"] + b["refs"])),
        )
        conflicts[cid] = value.model_dump()

    for left, right in combinations(sorted(positions), 2):
        a, b = positions[left], positions[right]
        if a["stance"] != b["stance"]:
            add(left, right, "stance", f"{a['stance']} versus {b['stance']}")
        for key, value in a["constraints"].items():
            if assessment(value) != assessment(b["constraints"][key]):
                add(
                    left,
                    right,
                    "constraint",
                    f"Different feasibility assessments for {key}",
                    key,
                )
    for d in findings.disputes:
        left, right = sorted((d.left, d.right))
        if left == right or left not in positions or right not in positions:
            raise ValueError("Invalid conflict participants")
        add(left, right, "reasoning", d.issue)
    return conflicts
