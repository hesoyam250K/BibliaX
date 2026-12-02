"""CLI job for batched verse embedding generation."""

import argparse
import json
import sys

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.search.embeddings import embed_edition_verses


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description="Generate pgvector verse embeddings for an ingested Bible edition."
    )
    parser.add_argument(
        "--edition",
        default=settings.default_edition,
        help="Edition code to embed (default from config, e.g. WEB).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=settings.embedding_batch_size,
        help="Number of verses encoded per batch.",
    )
    parser.add_argument(
        "--max-verses",
        type=int,
        default=None,
        help="Optional cap on verses processed in this run.",
    )
    args = parser.parse_args()

    def _on_progress(done: int, total: int) -> None:
        pct = round((done / total) * 100.0, 1) if total else 100.0
        print(f"Embedded {done}/{total} pending verses ({pct}%)", file=sys.stderr)

    with SessionLocal() as db:
        report = embed_edition_verses(
            db,
            edition_code=args.edition,
            batch_size=args.batch_size,
            max_verses=args.max_verses,
            progress_callback=_on_progress,
        )

    print(json.dumps(report.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
