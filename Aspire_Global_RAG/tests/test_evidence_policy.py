from Aspire_Global_RAG.graph import needs_more
from Aspire_Global_RAG.package import assemble


def case(words):
    hits = [
        dict(
            id=f"e{i}",
            document_id=f"d{i}",
            publisher=f"p{i}",
            background=False,
            geography="Pakistan",
            questions=[0],
            body_words=count,
        )
        for i, count in enumerate(words)
    ]
    return dict(
        run="test",
        scenario=dict(scenario_id="demo", subdomain="", assumptions=[], constraints=[]),
        scope=dict(domain="", geography="Pakistan", issues=[]),
        hits=hits,
        numbers=[],
        covered=[0],
        questions=[dict(role="ceo")],
        cutoff="",
        trace=[dict(stage="plan", model_used=True)],
    )


def test_headlines_and_old_checkpoints_cannot_satisfy_coverage():
    state = case([0, 0, 29])
    state["hits"][0].pop("body_words")
    result = assemble(state, [])
    assert needs_more(state)
    assert result["quality"]["coverage_score"] == 0
    assert result["quality"]["confidence_cap"] == 0.6
    assert all(not role["evidence_refs"] for role in result["agent_contexts"].values())


def test_sufficient_passages_keep_only_countable_references():
    state = case([30, 42, 70, 0])
    result = assemble(state, [])
    assert not needs_more(state)
    assert result["quality"]["limited_evidence"] is False
    assert result["quality"]["relevant_chunks"] == 3
    assert all(
        role["evidence_refs"] == ["e0", "e1", "e2"]
        for role in result["agent_contexts"].values()
    )


def test_multiple_channels_same_publisher():
    s = case([59, 61, 84])
    for i, hit in enumerate(s["hits"]):
        hit["publisher"] = f"Daily example · Section {i}"
    assert needs_more(s)
    assert assemble(s, [])["quality"]["limited_evidence"]
