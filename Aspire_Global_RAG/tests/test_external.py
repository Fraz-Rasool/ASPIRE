from datetime import datetime, timezone

from Aspire_Global_RAG import external as ext


def test_public():
    scope = dict(anchors=["perfume", "secret"], geography="Pakistan")
    assert len(ext.public_queries(scope)) == 2
    assert "secret" not in str(ext.public_queries(scope))
    for url in [
        "http://bad.org",
        "https://127.0.0.1",
        "https://example.com/?token=q",
        "https://u:p@example.org",
    ]:
        assert not ext.host(url)
    now = datetime.now(timezone.utc)
    page = dict(
        url="https://example.org/story",
        published_date=now.isoformat(),
        content="perfume",
    )
    assert not ext.passage(page, scope, now)
    page["raw_content"] = "Perfume demand in Pakistan rose. " * 7
    assert ext.passage(page, scope, now)["text"] == page["raw_content"].strip()
    assert ext.passage(page | {"published_date": "2015-01-01"}, scope, now) is None


async def test_frozen(monkeypatch):
    monkeypatch.setattr(ext.cfg, "LIVE_MODE", False)
    assert await ext.discover(None, {}, None) == {}
