from Aspire_Debate.limits import evaluate_limits
from Aspire_Debate.verification import Verdict, assess


def test_cited_text_and_numbers():
    bundle = {
        "claims": {"a": {"text": "Demand rose 10%", "sources": ["S1"]}},
        "excerpts": {"S1": "Demand rose 8%"},
    }
    verdict = Verdict(
        claim="a", status="supported", source="S1", quote="Demand rose 8%"
    )
    assert assess(bundle, [verdict])["a"]["status"] == "unverified"
    verdict.status = "unsupported"
    assert assess(bundle, [verdict])["a"]["status"] == "unsupported"
    verdict.quote = "Invented quotation"
    assert assess(bundle, [verdict])["a"]["status"] == "unverified"


def test_comparable_limits():
    data = {
        "assumptions": [
            {"label": "Investment cost", "currency": "PKR", "value": 11},
            {"label": "Planned launch date", "value": "2027-04-03"},
            {"label": "Expected Profit Margin", "unit": "%", "value": 15},
        ],
        "constraints": [
            {
                "id": "b",
                "label": "Maximum Investment Budget",
                "currency": "PKR",
                "value": 10,
            },
            {"id": "d", "label": "Launch Deadline", "value": "2027-04-01"},
            {
                "id": "m",
                "label": "Minimum Acceptable Profit Margin",
                "unit": "%",
                "value": 14,
            },
        ],
    }
    assert [d["status"] for d in evaluate_limits(data).values()] == [
        "violated",
        "violated",
        "satisfied",
    ]
    data["assumptions"][0]["currency"] = "USD"
    assert evaluate_limits(data)["b"]["status"] == "unverified"
    data["assumptions"] = []
    assert evaluate_limits(data)["b"]["status"] == "unverified"
