from Aspire_Global_RAG.package import assemble
from Aspire_Global_RAG.scenario import ROLES


def test_cap_and_refs():
    s = dict(
        scope=dict(domain="", geography="Pakistan", issues=[]),
        run="t",
        scenario=dict(scenario_id="1", subdomain="", assumptions=[], constraints=[]),
        hits=[
            dict(
                id="e",
                document_id="d",
                background=False,
                body_words=35,
                geography="Pakistan",
                questions=[0],
                publisher="p",
            )
        ],
        trace=[dict(stage="plan", model_used=False)],
        covered=[0],
        questions=[dict(role="ceo")],
        cutoff="",
        numbers=[],
    )
    result = assemble(s, [])
    assert result["quality"]["confidence_cap"] == 0.6
    for name in ROLES:
        assert result["agent_contexts"][name]["evidence_refs"] == ["e"]
