"""Import an approved, normalized identity export. Dry run unless explicitly applied."""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import re
from uuid import UUID

from pydantic import AwareDatetime
from sqlalchemy import or_, select

from app.api.auth import Address, Profile
from app.config import Settings
from app.db.schema import users
from app.db.session import engine_for, sessions_for
from sqlalchemy.dialects.postgresql import insert


class Identity(Address, Profile):
    id: UUID
    created_at: AwareDatetime
    verified_at: AwareDatetime | None = None
    is_active: bool
    password_hash: str | None = None


BCRYPT = re.compile(r"^\$2[ab]\$(?:0[4-9]|1[0-4])\$[./A-Za-z0-9]{53}$")


async def reconcile(db, records, apply, verified_hashes):
    counts = Counter()
    ids = Counter(item.id for item in records)
    emails = Counter(item.email for item in records)
    async with db.begin():
        for item in records:
            if ids[item.id] != 1 or emails[item.email] != 1:
                counts["conflicts"] += 1
                continue
            existing = (await db.execute(select(users).where(or_(
                users.c.id == item.id, users.c.email == item.email,
            )))).mappings().all()
            if existing:
                row = existing[0]
                key_matches = len(existing) == 1 and row["id"] == item.id and row["email"] == item.email
                metadata_matches = key_matches and row["verified_at"] == item.verified_at and row["is_active"] == item.is_active
                counts["unchanged" if metadata_matches else "conflicts"] += 1
                continue
            stored = item.password_hash
            compatible = bool(verified_hashes and stored and BCRYPT.fullmatch(stored))
            if apply:
                added = await db.scalar(insert(users).values(
                    id=item.id, email=item.email, full_name=item.fullName,
                    password_hash=stored if compatible else None, verified_at=item.verified_at,
                    is_active=item.is_active, created_at=item.created_at, updated_at=item.created_at,
                ).on_conflict_do_nothing().returning(users.c.id))
                if added is None:
                    counts["conflicts"] += 1
                    continue
            counts["compatible_hash" if compatible else "reset_required"] += 1
    return dict(sorted(counts.items()))


async def run(args, settings=None):
    records = []
    rejected = 0
    with args.source.open(encoding="utf-8-sig") as source:
        for line in source:
            if line.strip():
                try:
                    records.append(Identity.model_validate_json(line))
                except ValueError:
                    rejected += 1
    if args.apply and rejected:
        raise ValueError("Review rejected source records before applying.")
    settings = settings or Settings()
    engine = engine_for(settings.sqlalchemy_database_url, settings.aspire_db_role)
    try:
        async with sessions_for(engine)() as db:
            result = await reconcile(db, records, args.apply, args.verified_bcrypt_compatibility)
            print(json.dumps({"apply": args.apply, "invalid": rejected, **result}))
    finally:
        await engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--verified-bcrypt-compatibility", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(run(args))
    except Exception:
        raise SystemExit("Identity reconciliation failed. Check the approved source and database configuration.") from None


if __name__ == "__main__":
    main()
