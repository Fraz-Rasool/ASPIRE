from Aspire_Global_RAG import graph,planning,needs,package
from Aspire_Global_RAG.scenario import Scenario


def profile(title,geo=""):
    sc=Scenario(title=title,geography=geo,scenario_id="example",
        description="Review this decision based on verifiable and recent evidence.").model_dump()
    return needs.configure(planning.interpret(sc),sc)


def test_new_sector_and_no_private_details():
    s=profile("ClientPrivate solar panels pricing and competition in Islamabad")
    assert {"price","competition"} <= set(s["required"])
    assert len(needs.detailed_queries(s,[]))>=2
    assert "ClientPrivate" not in str(needs.safe_queries(s))
    assert "Islamabad" in str(needs.safe_queries(s))


def test_cost_breakdown():
    s=profile("Bakery costs and competition in Rawalpindi")
    assert {"rent","labour","supplies","cost","competition"}=={x["key"] for x in s["needs"]}
    assert needs.tier(s,dict(geography="Pakistan"),"Rawalpindi stores")=="requested_area"
    assert needs.tier(s,dict(geography="Pakistan"),"Punjab bakeries")=="province"
    assert needs.tier(s,dict(geography="Pakistan"),"Pakistan bakeries")=="country"
    assert needs.tier(s,dict(geography="Unknown"),"shop")=="outside_or_unknown"
    assert needs.related(s,"Wheat flour prices in Pakistan rose.")


def test_generic_security_mentions_do_not_answer_threat_questions():
    scope=profile("Cybersecurity threats for small businesses")
    assert "threats" in scope["required"]
    assert not graph.relevant("Small businesses face costs and cybersecurity concerns.", "", scope)
    assert graph.relevant("Small businesses report cybersecurity threats including phishing.", "", scope)


def test_decomposed_support_cannot_inflate_gate():
    scope=profile("Skincare prices and demand in Pakistan")
    s=dict(scope=scope,questions=[dict(role="ceo",rows=[])],run="test",cutoff="",
           scenario=dict(scenario_id="T",subdomain="",assumptions=[],constraints=[]),
           numbers=[],covered=[0],trace=[dict(stage="plan",model_used=False)])
    s["hits"]=[dict(id=str(i),questions=[0],text="Consumers report high demand for skincare.",title="",
               body_words=50,geography="Pakistan",document_id=str(i),publisher=str(i),background=False) for i in range(3)]
    s["hits"].append(dict(s["hits"][0],id="c",text="The retail price was Rs 300.",context_only=True))
    out=package.assemble(s,[])
    assert graph.needs_more(s) and out["quality"]["limited_evidence"]
    assert {r["key"]:r["status"] for r in out["decision_needs"]}=={"price":"context_only","demand":"supported"}
    assert all("c" not in role["evidence_refs"] for role in out["agent_contexts"].values())
    assert all("c" in role["context_only_refs"] for role in out["agent_contexts"].values())
    assert len(needs.detailed_queries(scope,s["hits"]))==1
    assert not graph.current_evidence(s["hits"][-1])
