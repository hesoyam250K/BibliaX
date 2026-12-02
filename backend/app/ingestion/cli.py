import argparse
import json
from pathlib import Path
import sys

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.ingestion.importer import import_usfm_edition
from app.ingestion.web_metadata import WEB_EDITION_SPEC


def main() -> int:
    settings = get_settings()
    raw_root = settings.resolved_data_raw_dir
    parser = argparse.ArgumentParser(description="Import a USFM Bible edition into BibliaX.")
    parser.add_argument(
        "--edition",
        default="WEB",
        choices=["WEB"],
        help="Edition code to import (currently WEB).",
    )
    parser.add_argument(
        "--usfm-dir",
        type=Path,
        default=raw_root / "WEB" / "extracted",
        help="Directory containing extracted *.usfm files.",
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=raw_root / "WEB" / "eng-web_usfm.zip",
        help="Optional source zip archive for checksum verification.",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace existing edition data if already present.",
    )
    args = parser.parse_args()

    archive_path = args.archive if args.archive.is_file() else None
    with SessionLocal() as db:
        report = import_usfm_edition(
            db=db,
            usfm_dir=args.usfm_dir,
            edition_spec=WEB_EDITION_SPEC,
            archive_path=archive_path,
            replace=args.replace,
        )

    print(json.dumps(report.to_dict(), indent=2))
    return 1 if report.status == "failed" else 0


if __name__ == "__main__":
    sys.exit(main())
