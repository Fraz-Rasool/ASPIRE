"""Frozen pilot review. Unlabelled passages are never counted as correct."""

import argparse
import csv
import json
import time
from pathlib import Path

import httpx

from .config import ROOT


def validate(output):
    evidence = output["evidence"]
    ids = {e["id"] for e in evidence}
    numbers = {o["id"] for o in output["numeric_observations"]}
    assert len(ids) == len(evidence)
    assert all(
        e["origin"] == "ingestion" and e["document_id"] and e["text"] for e in evidence
    )
    assert output["kb_version"] == "kb_pilot_v6"
    assert all(
        o["provenance"]["mapping_status"] == "validated"
        for o in output["numeric_observations"]
    )
    assert all(t["stage"] != "external" for t in output["retrieval_trace"])
    for role in ("ceo", "finance", "marketing", "product"):
        packet = output["agent_contexts"][role]
        assert (
            set(packet["evidence_refs"]) <= ids
            and set(packet["observation_refs"]) <= numbers
        )
        assert packet["constraints"] == output["scenario"]["constraints"]
    if output["quality"]["relevant_chunks"] < 3:
        assert output["quality"]["confidence_cap"] == 0.6


def run(base, target):
    target.mkdir(exist_ok=True, parents=True)
    questions = json.loads(
        (ROOT / "Aspire_Ingestion/review/review_set.json").read_text(
            encoding="utf-8-sig"
        )
    )["questions"]
    with (
        httpx.Client(
            base_url=base + "/api/global-rag/", timeout=30, trust_env=False
        ) as api,
        (target / "review.csv").open("w", encoding="utf-8-sig", newline="") as f,
    ):
        policy = api.get("catalog").raise_for_status().json()["policy"]
        if not policy["evaluation"] or policy["external"] or not policy["pin"]:
            raise ValueError("Start a frozen evaluation server with a pinned model")
        writer = csv.writer(f)
        writer.writerow(
            [
                "question_id",
                "title",
                "publisher",
                "source_url",
                "text",
                "relevant",
                "correct_source",
                "recent_enough",
                "geography_ok",
            ]
        )
        for q in questions:
            data = dict(
                scenario_id=q["id"],
                title=q["text"],
                description="Review the available market evidence for this decision. "
                + q["text"],
                domain=q["domain"],
            )
            file = target / (q["id"] + ".json")
            if file.exists():
                row = json.loads(file.read_text(encoding="utf8"))
                assert row["policy"] == policy
            else:
                rid = api.post("runs", json=data).raise_for_status().json()["run_id"]
                while True:
                    row = api.get("runs/" + rid).raise_for_status().json()
                    if row["status"] in ("complete", "failed"):
                        break
                    time.sleep(1)
                if row["status"] != "complete":
                    raise RuntimeError((rid, row["error"]))
                file.write_text(
                    json.dumps(row, ensure_ascii=False, indent=2), encoding="utf8"
                )
            out = row["output"]
            validate(out)
            if q.get("expect_limited"):
                assert out["quality"]["limited_evidence"]
            for e in out["evidence"]:
                writer.writerow(
                    [
                        q["id"],
                        *[e[k] for k in ["title", "publisher", "source_url", "text"]],
                        "",
                        "",
                        "",
                        "",
                    ]
                )
            f.flush()
            print(
                q["id"],
                len(out["evidence"]),
                out["quality"]["limited_evidence"],
                flush=True,
            )


def score(file):
    with Path(file).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for key in ["relevant", "correct_source", "recent_enough", "geography_ok"]:
        labels = [
            r[key].lower().strip() for r in rows if r[key].lower().strip() in ("y", "n")
        ]
        print(
            key,
            len(labels),
            "of",
            len(rows),
            "reviewed",
            labels.count("y") / len(labels) if labels else "unscored",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8002")
    parser.add_argument("--target", type=Path, default=ROOT / "_dev/review")
    parser.add_argument("--score")
    args = parser.parse_args()
    if args.score:
        score(args.score)
    else:
        run(args.base, args.target)
