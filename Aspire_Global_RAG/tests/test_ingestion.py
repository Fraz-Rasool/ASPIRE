import pytest

from Aspire_Global_RAG import ingestion as api


def test_identity(monkeypatch):
    monkeypatch.setattr(api.cfg, "LIVE_MODE", False)
    monkeypatch.setattr(api.cfg, "VERSION", "kb_pilot_v6")
    data = dict(
        kb_version="kb_pilot_v6",
        manifest=api.cfg.MANIFEST,
        evidence=[],
        observations=[],
    )
    api.validate(data)
    for change in [
        dict(manifest="bad"),
        dict(kb_version="live"),
        dict(observations=[dict(provenance=dict(mapping_status="provisional"))]),
    ]:
        with pytest.raises(ValueError):
            api.validate(data | change)
