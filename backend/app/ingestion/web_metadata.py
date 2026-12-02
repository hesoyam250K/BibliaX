from dataclasses import dataclass


@dataclass(frozen=True)
class EditionSpec:
    """Provenance and licensing metadata for an ingested Bible edition."""

    code: str
    source_id: str
    name: str
    language: str
    dialect: str
    source_name: str
    source_url: str
    license_type: str
    license_notes: str
    versification: str


WEB_EDITION_SPEC = EditionSpec(
    code="WEB",
    source_id="eng-web",
    name="World English Bible Classic",
    language="eng",
    dialect="American",
    source_name="eBible.org",
    source_url="https://eBible.org/Scriptures/eng-web_usfm.zip",
    license_type="Public Domain",
    license_notes=(
        "The World English Bible is in the Public Domain (not copyrighted). "
        "'World English Bible' is a Trademark of eBible.org."
    ),
    versification="eng-web-ecumenical",
)

NON_SCRIPTURE_BOOK_CODES: frozenset[str] = frozenset(
    {"FRT", "INT", "BAK", "GLO", "CNC", "TDX", "NDX", "OTH"}
)

OT_BOOK_CODES: frozenset[str] = frozenset(
    {
        "GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT",
        "1SA", "2SA", "1KI", "2KI", "1CH", "2CH", "EZR", "NEH",
        "EST", "JOB", "PSA", "PRO", "ECC", "SNG", "ISA", "JER",
        "LAM", "EZK", "DAN", "HOS", "JOL", "AMO", "OBA", "JON",
        "MIC", "NAM", "HAB", "ZEP", "HAG", "ZEC", "MAL",
    }
)

NT_BOOK_CODES: frozenset[str] = frozenset(
    {
        "MAT", "MRK", "LUK", "JHN", "ACT", "ROM", "1CO", "2CO",
        "GAL", "EPH", "PHP", "COL", "1TH", "2TH", "1TI", "2TI",
        "TIT", "PHM", "HEB", "JAS", "1PE", "2PE", "1JN", "2JN",
        "3JN", "JUD", "REV",
    }
)

DC_BOOK_CODES: frozenset[str] = frozenset(
    {
        "TOB", "JDT", "ESG", "WIS", "SIR", "BAR", "LJE", "S3Y",
        "SUS", "BEL", "1MA", "2MA", "1ES", "MAN", "PS2", "3MA",
        "2ES", "4MA", "DAG",
    }
)


def classify_book_section(book_code: str) -> str | None:
    """Return OT, NT, DC, or None if the book code is non-scriptural/unknown."""
    code = book_code.upper()
    if code in OT_BOOK_CODES:
        return "OT"
    if code in NT_BOOK_CODES:
        return "NT"
    if code in DC_BOOK_CODES:
        return "DC"
    return None
