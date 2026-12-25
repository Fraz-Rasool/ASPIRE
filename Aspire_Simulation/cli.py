"""Read-only preflight by default. Accept a debate UUID or a request JSON path."""

import argparse
import asyncio
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from Aspire_Global_RAG.config import DB

from .adapter import load_context, prepare
from .contracts import Request


async def execute(args):
    request = (
        Request.model_validate_json(Path(args.file).read_text(encoding="utf-8-sig"))
        if args.file
        else Request(debate_run_id=args.debate)
    )
    async with await psycopg.AsyncConnection.connect(
        DB, row_factory=dict_row, connect_timeout=6
    ) as conn:
        item = prepare(request, await load_context(conn, request.debate_run_id))
        print(
            item.model_dump_json(
                indent=2,
                exclude=None
                if args.full
                else {"context": {"observations", "debate", "scenario"}},
            )
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--debate")
    group.add_argument("--file")
    parser.add_argument("--full", action="store_true")
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(execute(parser.parse_args()))
    except (ValueError, LookupError, OSError) as exc:
        parser.error(str(exc))
    except psycopg.Error:
        parser.error("Check PostgreSQL connection and migrations")


if __name__ == "__main__":
    main()
