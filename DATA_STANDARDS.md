# Data Standards & Provenance

BibliaX treats biblical texts as versioned research corpora. Accuracy, attribution, and structural fidelity take precedence over convenience.

## 1. Primary Data Source & Format

- **Initial Translation:** World English Bible (WEB), sourced from [eBible.org](https://ebible.org/).
- **Preferred Format:** Structured **USFM** (Unified Standard Format Markers) archives. HTML scraping is prohibited when structured USFM/OSIS/XML sources exist.
- **Raw Data Storage:** Downloaded raw archives live under `data/raw/<edition_code>/` and are excluded from Git via `.gitignore`. Ingestion scripts must be deterministic and reproducible from raw archives.

## 2. Edition Provenance & Licensing

Every ingested Bible edition **must** have an explicit record in the `editions` table containing:

- `code`: Short unique identifier (e.g., `WEB`, `BSB`, `ASV`).
- `name`: Full official title (e.g., `World English Bible`).
- `language`: ISO 639-1 / 639-3 language code (e.g., `en` / `eng`).
- `source_name` & `source_url`: Origin repository (e.g., `eBible.org`, exact archive URL).
- `license_type` & `license_notes`: Explicit legal status (e.g., `Public Domain` for WEB; specific permissive/attribution requirements for BSB or ASV).
- `versification`: Identifier for numbering scheme (e.g., `eng`, `lxx`, `nrsv`).
- `ingested_at` & `source_checksum`: Timestamp and SHA-256 hash of the source archive.

UI views (**Bible Explorer**, **Library**) and exported datasets must retain edition attribution.

## 3. Versification & Multi-Translation Rules

**Do not assume every translation uses identical verse numbering.**

- Translations differ in Psalm superscriptions, verse splits/merges (e.g., `12a` / `12b`), omitted/bracketed verses, and Deuterocanonical/Apocryphal book inclusion.
- **Schema Rule:** Verses are keyed to their specific `edition_id` and `book_id` (`USFM` 3-letter code such as `GEN`, `PSA`, `MAT`, `REV`), storing:
  - `chapter`: integer
  - `verse_number`: integer (sortable primary number)
  - `verse_label`: string (exact display label, e.g., `"12"`, `"12a"`, `"12-13"` for merged verses)
  - `canonical_order`: sequential integer index within the edition
- Parallel comparison across translations (e.g., WEB vs. BSB vs. ASV) will rely on an explicit cross-edition verse alignment table rather than assuming `chapter:verse` equality.

## 4. Text Normalization & Integrity

Store both display-faithful and analysis-ready forms:

- `text_display`: Clean human-readable verse text with USFM formatting tags resolved, preserving punctuation, capitalization, and poetic line structure where applicable.
- `text_clean`: Normalized plain text stripped of footnote markers (`\f ... \f*`), cross-reference tags (`\x ... \x*`), and inline markup—used for full-text search, embeddings, and word-frequency statistics.
- **Footnote & Cross-Reference Preservation:** Do not silently discard `\f` or `\x` markers during parsing; extract them into structured side tables (`footnotes`, `cross_references`) linked to the source verse when supported.

## 5. Validation Gates for Ingestion

Every ingestion run must assert and report:

1. Expected book count and USFM book code validity.
2. Zero empty `text_clean` verses unless explicitly present in the source (e.g., bracketed/omitted verses documented in metadata).
3. Monotonic `canonical_order` without duplicate `(edition_id, book_id, chapter, verse_label)` keys.
4. Checksum match against the source USFM package.
