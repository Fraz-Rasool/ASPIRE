from types import SimpleNamespace

from aspire_ingestion import backfill


def publisher():
    return dict(
        source_id="feed",
        name="Approved",
        source_url="https://example.org/feed",
        source_kind="LIVE_RSS",
        evidence_category="real",
        license_status="academic_pilot",
        enabled=True,
        fulltext_allowed=False,
    )


def test_unapproved_article_pages_and_approved_headline_feeds():
    source = publisher()
    state = backfill.state
    assert backfill.direct_feed(source)
    assert not state.publisher_page_allowed(source, "https://example.org/story")
    source["fulltext_allowed"] = True
    assert state.publisher_page_allowed(source, "https://example.org/story")
    assert not state.publisher_page_allowed(source, "https://news.google.com/story")
    assert not state.publisher_page_allowed(source, "https://other.example/story")
    assert not backfill.direct_feed({**source, "license_status": "approved_summary"})


def test_backfill_dry_run_and_apply(monkeypatch, tmp_path):
    src = publisher()
    doc = SimpleNamespace(
        id="old",
        source_id="feed",
        digest="fake",
        url="https://news.google.com/item",
        data=dict(
            title="Fragrance outlook",
            published_at="2026-12-04",
            content_kind="headline",
        ),
    )
    fake_source = SimpleNamespace(id="feed", data=src)

    class Session:
        def __init__(self, unused_engine):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def scalars(self, model):
            return [doc] if model is backfill.state.Document else [fake_source]

    monkeypatch.setattr(backfill.state, "Session", Session)
    monkeypatch.setattr(backfill.state, "STATE", tmp_path)
    monkeypatch.setattr(backfill.state, "select", lambda model: model)
    monkeypatch.setattr(
        backfill,
        "collect_feed",
        lambda source: [
            {
                "title": "Fragrance outlook",
                "pubDate": "2026-12-04",
                "link": "https://example.org/story",
                "content:encoded": "Market survey records consumer sizes and channels. "
                * 25,
            }
        ],
    )
    calls = []

    def store_text(*args, **kwargs):
        calls.append((args, kwargs))
        return {"added": 1}

    monkeypatch.setattr(backfill.state, "process_text_item", store_text)
    assert backfill.run(["old"], ["feed"])["matched"] == 1
    assert not calls
    assert backfill.run(["old"], ["feed"], apply=True)["added"] == 1
    args, kwargs = calls[0]
    assert args[-1]["fulltext_source"] == "publisher_feed"
    assert kwargs["upgrade_document_id"] == "old"
