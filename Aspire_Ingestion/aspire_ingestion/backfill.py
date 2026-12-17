"""Upgrade weak articles from eligible publisher feeds and explicitly approved pages."""

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import re
from urllib.parse import urlsplit

import httpx

from . import runtime as state
from .evidence_depth import body_word_count, normalized_title

MIN_ARTICLE_WORDS = 120


def full_feed_item(item):
    for field in ("content:encoded", "contentEncoded", "content"):
        if isinstance(item.get(field), str):
            text = state.Q.clean_text(item[field])
            if body_word_count(text, item.get("title", "")) >= MIN_ARTICLE_WORDS:
                return text
    return ""


def dated_title(title, published):
    try:
        date = datetime.fromisoformat(published).date()
    except (TypeError, ValueError):
        return None
    return normalized_title(title), date


def direct_feed(src):
    host = urlsplit(src.get("source_url", "")).hostname or ""
    return (
        src.get("enabled")
        and src.get("evidence_category") not in ("unverified", "synthetic")
        and src.get("license_status") == "academic_pilot"
        and src.get("source_kind") == "LIVE_RSS"
        and host
        and not host.endswith(("google.com", "google.com.pk"))
    )


def candidates_for(src, records):
    for raw in records:
        text = full_feed_item(raw)
        if not text:
            continue
        title, publisher, url = state.feed_identity(src, raw)
        pub = state.parse_published(
            raw.get("published_at") or raw.get("isoDate") or raw.get("pubDate") or ""
        )
        key = dated_title(title, pub)
        if url and key:
            yield key, (src, title, publisher, url, pub, text, raw)


def collect_feed(src):
    # Only the exact registered feed is requested.
    with httpx.Client(timeout=10, follow_redirects=False) as client:
        with client.stream(
            "GET", src["source_url"], headers={"User-Agent": state.X.USER_AGENT}
        ) as response:
            response.raise_for_status()
            data = bytearray()
            for block in response.iter_bytes():
                data.extend(block)
                if len(data) > 5_000_000:
                    raise ValueError("Feed too large")
    return state.feed_items(bytes(data))


def run(targets, feed_ids, apply=False, refresh_terms=None):
    with state.Session(state.engine) as db:
        docs = {d.id: d for d in db.scalars(state.select(state.Document))}
        sources = {s.id: dict(s.data) for s in db.scalars(state.select(state.Source))}
    by_title = {}
    counts = Counter()
    for doc in docs.values():
        source = sources.get(doc.source_id, {})
        if not direct_feed(source):
            continue
        raw = state.STATE / "raw" / doc.digest[:2] / (doc.digest + ".bin")
        if raw.is_file() and raw.stat().st_size <= 5_000_000:
            try:
                entry = json.loads(raw.read_bytes())
            except (ValueError, UnicodeError):
                continue
            if isinstance(entry, dict):
                by_title.update(candidates_for(source, [entry]))
    refresh_candidates = []
    today = datetime.now(timezone.utc).date()
    for source_id in feed_ids:
        source = sources.get(source_id, {})
        if not direct_feed(source):
            counts["feed_not_eligible"] += 1
            continue
        try:
            entries = list(candidates_for(source, collect_feed(source)))
            by_title.update(entries)
            if refresh_terms:
                matches = (
                    candidate
                    for (title_key, date), candidate in entries
                    if today - timedelta(days=365) <= date <= today
                    and refresh_terms.search(title_key)
                )
                from itertools import islice

                refresh_candidates.extend(islice(matches, 3))
            counts["feeds_checked"] += 1
        except (httpx.HTTPError, ValueError):
            counts["feed_unavailable"] += 1

    already_upgraded = {doc.data.get("supersedes_document_id") for doc in docs.values()}
    for doc_id in sorted(set(targets)):
        doc = docs.get(doc_id)
        if not doc or doc.data.get("content_kind") not in ("headline", "summary"):
            counts["not_weak_article"] += 1
            continue
        if doc_id in already_upgraded:
            counts["already_upgraded"] += 1
            continue
        key = dated_title(doc.data.get("title", ""), doc.data.get("published_at"))
        item = by_title.get(key) if key else None
        origin = "publisher_feed"
        if item is None:
            source = sources.get(doc.source_id, {})
            if not state.publisher_page_allowed(source, doc.url):
                counts["no_approved_full_text"] += 1
                continue
            try:
                html = state.X.polite_get(doc.url, strict=True)
                page = state.X.html_extract(html, doc.url) or {}
                text = state.Q.clean_text(page.get("text", ""))
                if (
                    not key
                    or normalized_title(page.get("title", "")) != key[0]
                    or body_word_count(text, doc.data["title"]) < MIN_ARTICLE_WORDS
                ):
                    counts["page_not_verified"] += 1
                    continue
            except (httpx.HTTPError, ValueError, PermissionError, TypeError):
                counts["page_unavailable"] += 1
                continue
            item = (
                source,
                doc.data["title"],
                doc.data.get("publisher", ""),
                doc.url,
                doc.data["published_at"],
                text,
                html,
            )
            origin = "publisher_page"
        counts["matched"] += 1
        if apply:
            src, title, publisher, url, published, text, raw = item
            payload = (
                raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False)
            )
            result = state.process_text_item(
                src,
                title,
                text,
                url,
                publisher,
                published,
                payload.encode("utf-8"),
                {"fulltext_source": origin},
                upgrade_document_id=doc_id,
            )
            counts["added"] += result.get("added", 0)
            counts["duplicate"] += result.get("duplicate", 0)
            counts["rejected"] += result.get("rejected", 0)
    counts["refresh_candidates"] = len(refresh_candidates)
    for src, title, publisher, url, published, text, raw in refresh_candidates:
        if apply:
            result = state.process_text_item(
                src,
                title,
                text,
                url,
                publisher,
                published,
                json.dumps(raw, ensure_ascii=False).encode("utf-8"),
                {"fulltext_source": "publisher_feed"},
            )
            counts["refresh_added"] += result.get("added", 0)
            counts["refresh_duplicates"] += result.get("duplicate", 0)
            counts["refresh_rejected"] += result.get("rejected", 0)
    return dict(sorted(counts.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target_file", help="JSON array of live document IDs")
    parser.add_argument(
        "--feed", action="append", default=[], help="Registered RSS source ID"
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument(
        "--refresh-terms",
        help="Also ingest up to three full items per feed with a matching title regex",
    )
    args = parser.parse_args()
    from pathlib import Path

    print(
        json.dumps(
            run(
                json.loads(Path(args.target_file).read_bytes()),
                args.feed,
                args.apply,
                re.compile(args.refresh_terms, re.I) if args.refresh_terms else None,
            )
        )
    )
