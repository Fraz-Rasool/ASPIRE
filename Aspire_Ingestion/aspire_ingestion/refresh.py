"""Preview records, then supply reviewed SHA-256 values with --accept to index them."""

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json

from . import runtime as st
from .discovery import CHANNELS, permitted, lookup, trusted, OA, NLM


def digest(item):
    return hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()


def index(topic, item, accepted):
    if digest(item) not in accepted:
        raise ValueError("Unreviewed record")
    src = st.source(item["source_id"])
    domain, channels = CHANNELS[topic]
    st.eligible(src)
    valid = any(
        permitted(src, host, domain)
        and trusted(
            item["url"],
            {"openalex.org", "doi.org"}
            if host == OA
            else {"pubmed.ncbi.nlm.nih.gov"}
            if host == NLM
            else {host},
        )
        for host, _ in channels
    )
    now = datetime.now(timezone.utc)
    if (
        not valid
        or not now - timedelta(days=365)
        <= datetime.fromisoformat(item["published"])
        <= now
    ):
        raise ValueError("Approval or date no longer valid")
    with st.gate:
        return st.process_text_item(
            {**src, "domain": domain},
            item["title"],
            item["text"],
            item["url"],
            item["publisher"],
            item["published"],
            json.dumps(item, sort_keys=True).encode(),
            {
                "fulltext_source": item["kind"],
                "content_kind": item["kind"],
                "review_hash": digest(item),
            },
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topic", choices=CHANNELS)
    parser.add_argument("--geography", choices=["Pakistan", ""], default="")
    parser.add_argument("--accept", action="append", default=[])
    args = parser.parse_args()
    with st.Session(st.engine) as db:
        sources = [s.data for s in db.scalars(st.select(st.Source))]
    rows, log = lookup(args.topic, args.geography, sources, timeout=40)
    print(json.dumps(log))
    for item in rows:
        if not args.accept:
            print(json.dumps(dict(record=item, sha256=digest(item))))
        elif digest(item) in args.accept:
            print(json.dumps(index(args.topic, item, args.accept)))
    if set(args.accept) - {digest(item) for item in rows}:
        raise SystemExit("Some reviewed hashes were absent or changed. Preview again.")


if __name__ == "__main__":
    main()
