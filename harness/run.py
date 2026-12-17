"""Ask one question against an authorized local CardioCite corpus."""
import argparse
from contextlib import closing, redirect_stdout
import json
import os
from pathlib import Path
import sqlite3
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True, help="read-only corpus SQLite file")
    parser.add_argument("--include-statements", action="store_true",
                        help="also search consensus statements in a local database")
    parser.add_argument("--socket", type=Path, default=os.getenv("CC_SEARCH_SOCKET") or None,
                        help="Unix socket of the late-interaction search service (or CC_SEARCH_SOCKET)")
    parser.add_argument("--search-only", action="store_true", help="return ranked IDs without a model call")
    parser.add_argument("question")
    args = parser.parse_args()
    corpus = args.corpus.resolve()
    if not corpus.is_file() or any(c in str(corpus) for c in "?#"):
        parser.error("provide a corpus file with no '?' or '#' in its path")
    if not args.socket or not args.socket.is_socket():
        parser.error("start the late-interaction search service and pass its Unix socket with --socket")
    if not args.question.strip():
        parser.error("provide a non-empty question")
    if not args.search_only:
        from providers import selected
        try:
            selected()
        except ValueError as exc:
            parser.error(str(exc))

    with redirect_stdout(sys.stderr):
        import research
        from agent.harness import config

        # research.answer uses module-level defaults for a single question.
        config.DEFAULT_CORPUS = corpus
        research.SOCKET = str(args.socket)
        if args.search_only:
            with closing(research.Channel()) as channel:
                hits = channel.search(args.question, config.load_budget()["search"]["top_k"])
                result = {"results": [vars(hit) for hit in hits]}
        else:
            result = research.answer(args.question, lambda event: None, include_statements=args.include_statements)
    print(json.dumps(result, ensure_ascii=False))
    return int(result.get("status") == "error")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, sqlite3.Error, ValueError) as exc:
        sys.exit(f"CardioCite: {exc}")
