import { useEffect, useMemo, useState } from "react";
import { Filter } from "lucide-react";
import { apiClient } from "../services/api";
import { useAsyncData } from "../hooks/useAsyncData";
import { ErrorBanner } from "../components/common/ErrorBanner";
import { Skeleton } from "../components/common/Skeleton";
import { ReaderColumn } from "../components/explorer/ReaderColumn";
import { PhraseSearchPanel } from "../components/explorer/PhraseSearchPanel";
import type { BookSummary, PassageTarget } from "../types/api";

interface BibleExplorerPageProps {
  editionCode: string;
  targetPassage?: PassageTarget | null;
  onClearTarget?: () => void;
}

export function BibleExplorerPage({
  editionCode,
  targetPassage,
  onClearTarget,
}: BibleExplorerPageProps) {
  const [sectionFilter, setSectionFilter] = useState<"ALL" | "OT" | "NT" | "DC">("ALL");
  const [bookSearch, setBookSearch] = useState("");
  const [selectedBookCode, setSelectedBookCode] = useState<string>(
    targetPassage?.bookCode ?? "GEN"
  );
  const [selectedChapter, setSelectedChapter] = useState<number>(
    targetPassage?.chapter ?? 1
  );
  const [highlightVerseLabel, setHighlightVerseLabel] = useState<string | null>(
    targetPassage?.verseLabel ?? null
  );

  useEffect(() => {
    if (!targetPassage) return;
    setSelectedBookCode(targetPassage.bookCode);
    setSelectedChapter(targetPassage.chapter);
    setHighlightVerseLabel(targetPassage.verseLabel ?? null);
    onClearTarget?.();
  }, [targetPassage, onClearTarget]);

  const booksState = useAsyncData(
    (signal) => apiClient.getBooks({ edition: editionCode, limit: 150 }, signal),
    [editionCode]
  );

  const books = booksState.data?.items ?? [];

  const filteredBooks = useMemo(() => {
    const q = bookSearch.trim().toLowerCase();
    return books.filter((b) => {
      if (sectionFilter !== "ALL" && b.section !== sectionFilter) return false;
      if (!q) return true;
      return (
        b.name.toLowerCase().includes(q) ||
        b.code.toLowerCase().includes(q) ||
        (b.short_name?.toLowerCase().includes(q) ?? false)
      );
    });
  }, [books, sectionFilter, bookSearch]);

  const activeBook: BookSummary | undefined = useMemo(() => {
    return books.find((b) => b.code === selectedBookCode) ?? books[0];
  }, [books, selectedBookCode]);

  useEffect(() => {
    if (activeBook && activeBook.code !== selectedBookCode) {
      setSelectedBookCode(activeBook.code);
      setSelectedChapter(1);
    }
  }, [activeBook, selectedBookCode]);

  const bookDetailState = useAsyncData(
    (signal) =>
      activeBook
        ? apiClient.getBookDetail(activeBook.id, signal)
        : Promise.resolve(null),
    [activeBook?.id]
  );

  const bookDetail = bookDetailState.data;

  const activeChapterObj = useMemo(() => {
    if (!bookDetail || bookDetail.chapters.length === 0) return null;
    return (
      bookDetail.chapters.find((c) => c.chapter_number === selectedChapter) ??
      bookDetail.chapters[0]
    );
  }, [bookDetail, selectedChapter]);

  const effectiveChapterNum = activeChapterObj?.chapter_number ?? selectedChapter;

  const versesState = useAsyncData(
    (signal) =>
      activeBook
        ? apiClient.getVerses(
            {
              edition: editionCode,
              book_id: activeBook.id,
              chapter: effectiveChapterNum,
              limit: 200,
            },
            signal
          )
        : Promise.resolve(null),
    [editionCode, activeBook?.id, effectiveChapterNum]
  );

  const handleSelectBook = (code: string) => {
    setSelectedBookCode(code);
    setSelectedChapter(1);
    setHighlightVerseLabel(null);
  };

  const handleSelectChapter = (chapterNumber: number) => {
    setSelectedChapter(chapterNumber);
    setHighlightVerseLabel(null);
  };

  const handleJumpToReference = (
    bookCode: string,
    chapter: number,
    verseLabel: string
  ) => {
    setSelectedBookCode(bookCode);
    setSelectedChapter(chapter);
    setHighlightVerseLabel(verseLabel);
  };

  return (
    <div className="space-y-5">
      {/* Phrase & Word Search */}
      <PhraseSearchPanel
        editionCode={editionCode}
        activeBookCode={activeBook?.code ?? null}
        activeBookName={activeBook?.name ?? null}
        onJumpToReference={handleJumpToReference}
      />

      {booksState.error && (
        <ErrorBanner
          title="Could not load book list"
          message={booksState.error}
          onRetry={booksState.reload}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Book & Chapter Navigation Column */}
        <aside className="lg:col-span-4 xl:col-span-3 border border-lab-border bg-lab-surface rounded-md p-4 space-y-4 lg:sticky lg:top-20">
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h2 className="text-xs uppercase tracking-wider font-semibold text-lab-text">
                Canon Index
              </h2>
              <span className="text-[11px] font-mono text-lab-muted">
                {books.length} books
              </span>
            </div>

            {/* Section Filter */}
            <div className="grid grid-cols-4 border border-lab-border rounded overflow-hidden text-xs">
              {(["ALL", "OT", "NT", "DC"] as const).map((sec) => (
                <button
                  key={sec}
                  type="button"
                  onClick={() => setSectionFilter(sec)}
                  className={`py-1.5 font-mono text-[11px] transition-colors ${
                    sectionFilter === sec
                      ? "bg-lab-gold-soft text-lab-text font-medium"
                      : "text-lab-muted hover:text-lab-text"
                  }`}
                >
                  {sec}
                </button>
              ))}
            </div>

            {/* Filter Input */}
            <div className="relative">
              <Filter className="h-3.5 w-3.5 text-lab-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={bookSearch}
                onChange={(e) => setBookSearch(e.target.value)}
                placeholder="Filter books..."
                aria-label="Filter books"
                className="w-full bg-lab-bg border border-lab-border focus:border-lab-gold rounded pl-8 pr-3 py-1.5 text-xs text-lab-text placeholder:text-lab-muted/70 focus:outline-none"
              />
            </div>
          </div>

          {/* Book List */}
          {booksState.loading && books.length === 0 ? (
            <div className="space-y-2">
              {Array.from({ length: 8 }).map((_, i) => (
                <Skeleton key={i} className="h-7 w-full" />
              ))}
            </div>
          ) : filteredBooks.length === 0 ? (
            <p className="text-xs text-lab-muted py-4 text-center">
              No matching books.
            </p>
          ) : (
            <div className="max-h-64 overflow-y-auto divide-y divide-lab-border/60 pr-1">
              {filteredBooks.map((b) => {
                const isSelected = activeBook?.code === b.code;
                return (
                  <button
                    key={b.id}
                    type="button"
                    onClick={() => handleSelectBook(b.code)}
                    className={`w-full flex items-center justify-between px-2.5 py-2 text-left rounded transition-colors ${
                      isSelected
                        ? "bg-lab-gold-soft text-lab-text"
                        : "text-lab-muted hover:text-lab-text hover:bg-lab-elevated/50"
                    }`}
                  >
                    <div className="min-w-0">
                      <span className="text-xs font-medium block truncate">
                        {b.name}
                      </span>
                    </div>
                    <span className="font-mono text-[10px] text-lab-gold shrink-0 ml-2">
                      {b.code} · {b.chapter_count}c
                    </span>
                  </button>
                );
              })}
            </div>
          )}

          {/* Chapter Grid for Selected Book */}
          {bookDetail && (
            <div className="pt-3 border-t border-lab-border space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-lab-text">
                  {bookDetail.name} Chapters
                </span>
                <span className="font-mono text-[11px] text-lab-muted">
                  {bookDetail.chapters.length}
                </span>
              </div>
              <div className="grid grid-cols-6 gap-1.5 max-h-48 overflow-y-auto pr-1">
                {bookDetail.chapters.map((ch) => {
                  const isActive = ch.chapter_number === effectiveChapterNum;
                  return (
                    <button
                      key={ch.id}
                      type="button"
                      onClick={() => handleSelectChapter(ch.chapter_number)}
                      className={`py-1.5 text-xs font-mono rounded border transition-colors ${
                        isActive
                          ? "border-lab-gold bg-lab-gold-soft text-lab-text font-semibold"
                          : "border-lab-border bg-lab-bg text-lab-muted hover:text-lab-text hover:border-lab-gold/50"
                      }`}
                    >
                      {ch.chapter_label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </aside>

        {/* Scripture Reading Column */}
        <div className="lg:col-span-8 xl:col-span-9 space-y-4">
          {bookDetailState.error && (
            <ErrorBanner
              message={bookDetailState.error}
              onRetry={bookDetailState.reload}
            />
          )}
          {versesState.error && (
            <ErrorBanner
              message={versesState.error}
              onRetry={versesState.reload}
            />
          )}
          <ReaderColumn
            book={bookDetail}
            chapter={activeChapterObj}
            verses={versesState.data?.items ?? []}
            loading={versesState.loading || bookDetailState.loading}
            highlightVerseLabel={highlightVerseLabel}
            onSelectChapter={handleSelectChapter}
          />
        </div>
      </div>
    </div>
  );
}
