"""Synthetic holdout scenarios reserved for release testing."""

import json
import time

import httpx

from Aspire_Global_RAG.config import ROOT

CASES = [
    ("Cosmetics", "Test a fragrance-free shampoo refill kiosk in Karachi"),
    (
        "Cosmetics",
        "Decide whether a Pakistani nail salon should retail imported nail gels",
    ),
    ("Technology", "Assess adoption of cloud attendance software by schools in Lahore"),
    ("Technology", "Price refurbished laptops for university students in Pakistan"),
    (
        "Food and Beverages",
        "Compare demand for lactose-free milk in Islamabad supermarkets",
    ),
    (
        "Food and Beverages",
        "Evaluate dried mango exports by a small Pakistani processor",
    ),
]
BASE = "http://127.0.0.1:8001/api"
REVIEW = ROOT / "_dev" / "agents" / "review"


def generate():
    REVIEW.mkdir(parents=True, exist_ok=True)
    with httpx.Client(base_url=BASE + "/global-rag/", timeout=45, trust_env=False) as c:
        assert c.get("catalog").json()["policy"]["mode"] == "free"
        for i, (domain, title) in enumerate(CASES, 1):
            key = f"holdout-{i}"
            scenario = {
                "scenario_id": key,
                "domain": domain,
                "geography": "Pakistan",
                "title": title,
                "description": f"{title}. Compare a limited trial against delaying the launch. Identify local costs, demand and operational risks.",
                "assumptions": [
                    {
                        "id": "p",
                        "label": "Selling Price",
                        "value": 1200,
                        "currency": "PKR",
                        "unit": "pack",
                    },
                    {
                        "id": "c",
                        "label": "Cost per Unit",
                        "value": 780,
                        "currency": "PKR",
                        "unit": "pack",
                    },
                    {
                        "id": "f",
                        "label": "Monthly Operating Costs",
                        "value": 42000,
                        "currency": "PKR",
                        "period": "month",
                    },
                ]
                if i == 6
                else [],
                "constraints": [
                    {
                        "id": "budget",
                        "label": "Maximum Investment Budget",
                        "value": 500000,
                        "currency": "PKR",
                    }
                ],
            }
            job = (
                c.post(
                    "runs",
                    headers={"Idempotency-Key": "agent-v1-" + key},
                    json=scenario,
                )
                .raise_for_status()
                .json()
            )
            while True:
                row = c.get("runs/" + job["run_id"]).raise_for_status().json()
                if row["status"] not in ("queued", "running"):
                    break
                time.sleep(3)
            print(key, row["status"], flush=True)
            (REVIEW / (key + ".json")).write_text(json.dumps(row), encoding="utf8")


if __name__ == "__main__":
    generate()
