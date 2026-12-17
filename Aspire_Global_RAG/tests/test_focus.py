import pytest
from Aspire_Global_RAG import graph, planning, external
from Aspire_Global_RAG.focus import missing
from Aspire_Global_RAG.scenario import Scenario


def scope(title):
    return planning.interpret(
        Scenario(
            title=title,
            scenario_id="topic",
            description="Assess evidence for the proposed business decision in this market.",
        ).model_dump()
    )


@pytest.mark.parametrize(
    "query,good,bad",
    [
        (
            "Handset prices and launches in Pakistan",
            "New smartphone launched at Rs 25000",
            "Button phone pairs with smartphones",
        ),
        (
            "Mercury in skin creams",
            "Tests found mercury in whitening creams",
            "Local beauty cream market grew",
        ),
        (
            "Restaurant hygiene inspections",
            "Restaurants fined for unsafe food",
            "Hygiene training for hospital workers",
        ),
        (
            "Food processing industry",
            "Food processing firms invested in new production",
            "Sugar shipment cleared for export",
        ),
        (
            "Generative AI adoption by businesses",
            "Small businesses adopted generative AI",
            "Companies funded AI security",
        ),
        (
            "Soft drink market trends",
            "Soft drink brands recorded stronger sales",
            "A new coffee shop opened",
        ),
        ("Milk prices", "Milk prices rose in Karachi", "The farm sells fresh milk"),
        (
            "Wheat flour prices",
            "Wheat sold at a price of Rs 2300",
            "Farmers demanded immediate protection for wheat",
        ),
        (
            "Perfume consumer demand",
            "Consumers buy fragrance online",
            "Perfume compounds were studied in rats",
        ),
    ],
)
def test_focus(query, good, bad):
    s = scope(query)
    assert graph.relevant(good, "", s)
    assert not graph.relevant(f"[market] {query}\n{query}. {bad}", query, s)


def test_brand_competition_does_not_establish_premium_segment():
    s = scope("Luxury fragrance launch in Pakistan")
    refs = [
        dict(text="Affordable alternatives to luxury scents in Pakistan", questions=[0])
    ]
    assert missing(s, refs)
    assert not missing(
        s,
        refs
        + [dict(text="Launch of a luxury fragrance brand in Pakistan", questions=[0])],
    )


def test_search_terms_are_public():
    s = scope("Restaurant safety and hygiene in Pakistan for MyPrivateClient")
    assert all(
        "hygiene" in q and "Private" not in q for q in external.public_queries(s)
    )


def test_three_passages_one_report_is_limited():
    s = dict(
        scope=scope("Milk prices"),
        questions=[{}],
        covered=[0],
        hits=[
            dict(
                document_id="one",
                questions=[0],
                background=False,
                body_words=80,
                text="Milk price Rs 200",
            )
            for _ in range(3)
        ],
    )
    assert graph.needs_more(s)


def test_entry_requires_a_commercial_event():
    s = scope("International cosmetics brands entering the Pakistani market")
    assert not graph.relevant(
        "A nationwide inspection was launched to check beauty products.", "", s
    )
    assert not graph.relevant(
        "Expansion of social media has changed advertising for cosmetics.", "", s
    )
    assert graph.relevant(
        "A Korean cosmetics brand launched a new store in Pakistan.", "", s
    )


def test_segment_and_place():
    s = scope("Cybersecurity for small businesses")
    assert not graph.relevant("Large corporations faced ransomware attacks.", "", s)
    assert graph.relevant("Small firms reported ransomware attacks.", "", s)
    s = scope("Bakery in Rawalpindi")
    assert not graph.relevant("A bakery in Lahore increased prices.", "", s)


def test_demand_evidence_does_not_prove_price():
    s = scope("Skincare demand and prices")
    text = "Study of skincare purchase intention among consumers."
    assert graph.relevant(text, "", s)
    assert missing(s, [dict(text=text, questions=[0])]) == ["price"]


def test_research_mirrors_are_one_record():
    paper = dict(
        content_kind="abstract",
        title="Consumer spending on packaged beverage products in new markets",
        source_url="https://doi.org/example1",
    )
    mirror = paper | dict(
        source_url="https://doi.org/example2", title=paper["title"].upper() + "."
    )
    assert graph.same_research_record(paper, mirror)
    assert not graph.same_research_record(
        paper, mirror | dict(title="New beverage market trends")
    )
    assert not graph.same_research_record(paper, mirror | dict(content_kind="article"))
