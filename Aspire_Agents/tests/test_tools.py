import json

import pytest

from Aspire_Agents import finance, library, retrieve
from Aspire_Agents.adapter import packets
from Aspire_Global_RAG.scenario import ROLES


def fixture():
    return {
        "scenario": {
            "scenario_id": "case",
            "title": "Bakery trial",
            "description": "Test this bakery shift against monthly fixed costs in a small city.",
            "assumptions": [
                {
                    "id": "p",
                    "label": "Selling Price",
                    "currency": "PKR",
                    "unit": "box",
                    "value": 600,
                },
                {
                    "id": "c",
                    "label": "Cost per Unit",
                    "currency": "PKR",
                    "unit": "box",
                    "value": 380,
                },
                {
                    "id": "f",
                    "label": "Monthly Operating Costs",
                    "currency": "PKR",
                    "value": 96000,
                },
            ],
        },
        "evidence": [
            {"id": "past", "background": True, "text": "Historical observation"}
        ],
        "agent_contexts": {r: {"evidence_refs": ["past"]} for r in ROLES},
        "quality": {"limited_evidence": True, "confidence_cap": 0.6},
    }


def test_arithmetic():
    p = packets(fixture())["finance"]
    finance.calculate(p)
    assert [c["value"] for c in p.calculations] == ["220", "36.6667", "437"]
    assert p.calculations[-1]["input_ids"] == ["p", "c", "f"]
    assert not p.evidence and p.context[0]["id"] == "past" and p.cap == 0.6


@pytest.mark.parametrize("value,currency,expected", [(600, "PKR", 2), (100, "USD", 0)])
def test_invalid_break_even(value, currency, expected):
    p = packets(fixture())["finance"]
    p.scenario.assumptions[1].value = value
    p.scenario.assumptions[1].currency = currency
    finance.calculate(p)
    assert len(p.calculations) == expected and p.missing


def test_reference_checks():
    out = fixture()
    out["agent_contexts"]["finance"]["evidence_refs"] = ["missing"]
    with pytest.raises(ValueError):
        packets(out)


def test_role_index(tmp_path):
    rows = []
    for role, book in library.BOOKS.items():
        key = role + "-01"
        (tmp_path / (book + ".md")).write_text(
            f'<a id="{key}"></a>\n## Title\nInstructions'
        )
        rows.append(
            {
                "agent_role": role,
                "version": "1.0",
                "retrievable": True,
                "page": 1,
                "section_id": key,
                "title": "Title",
            }
        )
    index = tmp_path / "sections.json"
    index.write_text(json.dumps(rows))
    assert len(library.sections(tmp_path)) == 4
    rows[0]["agent_role"] = "finance"
    index.write_text(json.dumps(rows))
    with pytest.raises(ValueError):
        library.sections(tmp_path)


def test_benchmark_selection(tmp_path):
    csv = tmp_path / "sample.csv"
    csv.write_text(
        "Domain,Geography,Metric,Period,Value,Locator\nFood,Pakistan,Net margin,2021,4,A2\nFood,Global,Net margin,2021,5,A3\n"
    )
    (row,) = finance.lookup("Food", "Pakistan", "Net margin", "2021", path=csv)
    assert row["Locator"] == "A2" and row["Value"] == "4"


def test_cross_role_rejected(monkeypatch):
    import asyncio

    import httpx

    async def bad(*args, **kw):
        return httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost"),
            json={
                r: [
                    {
                        "agent_role": "ceo",
                        "version": "1.0",
                        "id": "ceo-01",
                        "text": "Test",
                    }
                ]
                for r in ROLES
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", bad)
    ps = packets(fixture())
    asyncio.run(retrieve.enrich(ps))
    assert all(not p.methods and p.limitations for p in ps.values())
