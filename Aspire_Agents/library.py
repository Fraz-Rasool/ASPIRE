"""Read private Markdown editions using the approved section index."""

from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[1] / "_dev" / "agents"
VERSION = "1.0"
BOOKS = {
    "ceo": "CEO",
    "marketing": "Marketing",
    "product": "Product",
    "finance": "Finance",
}


def sections(folder=ROOT / "playbooks"):
    index = json.loads((folder / "sections.json").read_text(encoding="utf-8-sig"))
    books = {}
    for role, book in BOOKS.items():
        text = (folder / (book + ".md")).read_text(encoding="utf-8-sig")
        chunks = re.split(r'<a id="([^"]+)"></a>', text)[1:]
        books[role] = dict(zip(chunks[::2], chunks[1::2]))
        if len(books[role]) * 2 != len(chunks):
            raise ValueError("Duplicate anchors")
    seen = set()
    rows = []
    for item in index:
        role = item["agent_role"]
        key = item["section_id"]
        if (
            item["version"] != VERSION
            or role not in BOOKS
            or key in seen
            or key != f"{role}-{item['page']:02d}"
        ):
            raise ValueError("Inconsistent section metadata")
        seen.add(key)
        body = books[role][key].strip().removesuffix("---").strip()
        if not body.startswith("## " + item["title"] + "\n"):
            raise ValueError("Section mismatch")
        if item["retrievable"]:
            rows.append({**item, "body": body})
    if {r["agent_role"] for r in rows} != set(BOOKS):
        raise ValueError("Incomplete edition")
    return rows


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:16]
