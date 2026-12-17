from aspire_ingestion import regional as reg


def test_only_public_terms_and_bounded_search():
    pairs = reg.channels("bakery", "Pakistan", ["bakery", "Secret"], ["price", "Secret"], ["lahore", "Secret"])
    assert len(pairs) <= 8 and "Secret" not in repr(pairs)
    assert (reg.PFA, "bakery") in pairs


def test_food_authority_permissions(monkeypatch):
    source = dict(source_url="https://pfa.gop.pk/", domain="Food & Beverages", enabled=True,
                  license_status="academic_pilot", evidence_category="proxy", source_kind="REMOTE_FILE")
    assert reg.allowed(source, reg.PFA, reg.d.FOOD)
    for bad in [dict(enabled=False), dict(domain="Technology"), dict(license_status="pending"),
                dict(source_url="https://pfa.gop.pk.example.com/")]:
        assert not reg.allowed({**source, **bad}, reg.PFA, reg.d.FOOD)
    monkeypatch.setattr(reg.d.st.X, "allowed_by_robots", lambda url, strict: not strict)
    monkeypatch.setattr(reg.d, "lookup", lambda *a, **kw: (_ for _ in ()).throw(AssertionError()))
    rows, trace = reg.regional_lookup("bakery", "Pakistan", [source], [], [], [])
    assert not rows and any("robots" in event for event in trace)
