import { ChevronLeft, ChevronRight, Info } from "lucide-react";
import { useEffect, useState } from "react";
import type { BookDetailResponse, ChapterSummary, VerseItem } from "../../types/api";
import { cleanFootnotePreview } from "../../utils/format";

interface ReaderColumnProps {
  book: BookDetailResponse | null;
  chapter: ChapterSummary | null;
  verses: VerseItem[];
  loading: boolean;
  highlightVerseLabel?: string | null;
  onSelectChapter: (chapterNumber: number) => void;
}

export function ReaderColumn({
  book,
  chapter,
  verses,
  loading,
  highlightVerseLabel,
  onSelectChapter,
}: ReaderColumnProps) {
  const [showNotes, setShowNotes] = useState(false);

  useEffect(() => {
    if (loading || !highlightVerseLabel) return;
    const el = document.getElementById(`verse-${highlightVerseLabel}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [loading, highlightVerseLabel, verses]);

  if (!book || !chapter) {
    return (
      <div className="border border-lab-border bg-lab-surface rounded-md p-8 text-center text-sm text-lab-muted">
        Select a book and chapter to read the biblical text.
      </div>
    );
  }

  const chapterNumbers = book.chapters.map((c) => c.chapter_number);
  const currentIdx = chapterNumbers.indexOf(chapter.chapter_number);
  const prevChapter = currentIdx > 0 ? chapterNumbers[currentIdx - 1] : null;
  const nextChapter =
    currentIdx >= 0 && currentIdx < chapterNumbers.length - 1
      ? chapterNumbers[currentIdx + 1]
      : null;

  const versesWithNotes = verses.filter(
    (v) =>
      (v.metadata_json?.footnotes?.length ?? 0) > 0 ||
      (v.metadata_json?.cross_references?.length ?? 0) > 0
  );

  return (
    <article className="border border-lab-border bg-lab-surface rounded-md">
      {/* Chapter Header */}
      <div className="px-5 sm:px-8 py-4 border-b border-lab-border flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[11px] uppercase tracking-widest text-lab-gold font-mono">
            {book.edition_code} · {book.section} · {book.code}
          </div>
          <h2 className="text-xl font-serif font-semibold text-lab-text mt-0.5">
            {book.name} {chapter.chapter_label}
          </h2>
          {book.long_name && book.long_name !== book.name && (
            <p className="text-xs text-lab-muted mt-0.5">{book.long_name}</p>
          )}
        </div>

        <div className="flex items-center gap-2">
          {versesWithNotes.length > 0 && (
            <button
              type="button"
              onClick={() => setShowNotes((prev) => !prev)}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs rounded border transition-colors ${
                showNotes
                  ? "border-lab-gold/60 bg-lab-gold-soft text-lab-text"
                  : "border-lab-border text-lab-muted hover:text-lab-text"
              }`}
            >
              <Info className="h-3.5 w-3.5 text-lab-gold" />
              Notes ({versesWithNotes.length})
            </button>
          )}
          <div className="inline-flex items-center border border-lab-border rounded overflow-hidden">
            <button
              type="button"
              disabled={prevChapter === null}
              onClick={() => prevChapter !== null && onSelectChapter(prevChapter)}
              aria-label="Previous chapter"
              className="p-1.5 hover:bg-lab-elevated disabled:opacity-35 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="px-2.5 text-xs font-mono text-lab-muted border-x border-lab-border">
              Ch. {chapter.chapter_label}
            </span>
            <button
              type="button"
              disabled={nextChapter === null}
              onClick={() => nextChapter !== null && onSelectChapter(nextChapter)}
              aria-label="Next chapter"
              className="p-1.5 hover:bg-lab-elevated disabled:opacity-35 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Reading Body */}
      <div className="px-5 sm:px-10 py-7">
        <div className="max-w-[66ch] mx-auto">
          {chapter.superscription && (
            <p className="font-serif italic text-sm text-lab-muted border-l-2 border-lab-gold/50 pl-3.5 mb-6">
              {chapter.superscription}
            </p>
          )}

          {loading ? (
            <div className="space-y-4">
              {Array.from({ length: 8 }).map((_, idx) => (
                <div key={idx} className="space-y-1.5 animate-pulse">
                  <div className="h-4 bg-lab-elevated rounded w-full" />
                  <div className="h-4 bg-lab-elevated rounded w-5/6" />
                </div>
              ))}
            </div>
          ) : verses.length === 0 ? (
            <p className="text-sm text-lab-muted py-6 text-center">
              No verses found in this chapter.
            </p>
          ) : (
            <div className="space-y-3.5">
              {verses.map((v) => {
                const isHighlighted =
                  highlightVerseLabel !== null &&
                  highlightVerseLabel !== undefined &&
                  v.verse_label === highlightVerseLabel;
                const isOmitted = Boolean(v.metadata_json?.omitted) && !v.text_display;
                const fnCount = v.metadata_json?.footnotes?.length ?? 0;
                const xrefCount = v.metadata_json?.cross_references?.length ?? 0;

                return (
                  <div
                    key={v.id}
                    id={`verse-${v.verse_label}`}
                    className={`rounded px-2.5 py-1.5 -mx-2.5 transition-colors ${
                      isHighlighted
                        ? "bg-lab-gold-soft border border-lab-gold/40"
                        : "hover:bg-lab-elevated/40"
                    }`}
                  >
                    <div className="flex items-baseline gap-3">
                      <span className="font-mono text-[11px] font-medium text-lab-gold select-none shrink-0 w-9 text-right">
                        {v.verse_label}
                      </span>
                      <div className="flex-1 min-w-0">
                        {isOmitted ? (
                          <p className="font-serif italic text-sm text-lab-muted">
                            [Verse omitted in base critical text; see source footnote]
                          </p>
                        ) : (
                          <p className="font-serif text-[17px] leading-[1.82] text-lab-text whitespace-pre-line">
                            {v.text_display}
                          </p>
                        )}

                        {showNotes && (fnCount > 0 || xrefCount > 0) && (
                          <div className="mt-2 pt-2 border-t border-lab-border/70 space-y-1 text-xs text-lab-muted">
                            {v.metadata_json?.footnotes?.map((fn, idx) => (
                              <p key={`fn-${idx}`}>
                                <span className="font-mono text-[10px] uppercase text-lab-gold mr-1.5">
                                  Note
                                </span>
                                {cleanFootnotePreview(fn)}
                              </p>
                            ))}
                            {v.metadata_json?.cross_references?.map((xr, idx) => (
                              <p key={`xr-${idx}`}>
                                <span className="font-mono text-[10px] uppercase text-lab-gold mr-1.5">
                                  XRef
                                </span>
                                {cleanFootnotePreview(xr)}
                              </p>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Bottom Chapter Stepper */}
          <div className="mt-8 pt-5 border-t border-lab-border flex items-center justify-between text-xs">
            <button
              type="button"
              disabled={prevChapter === null}
              onClick={() => prevChapter !== null && onSelectChapter(prevChapter)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-lab-border hover:border-lab-gold/60 disabled:opacity-35 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              {prevChapter !== null ? `Chapter ${prevChapter}` : "Start of book"}
            </button>
            <span className="text-lab-muted font-mono">
              {verses.length} verses
            </span>
            <button
              type="button"
              disabled={nextChapter === null}
              onClick={() => nextChapter !== null && onSelectChapter(nextChapter)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded border border-lab-border hover:border-lab-gold/60 disabled:opacity-35 disabled:cursor-not-allowed transition-colors"
            >
              {nextChapter !== null ? `Chapter ${nextChapter}` : "End of book"}
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </article>
  );
}
