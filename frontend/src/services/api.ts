import type {
  AnalyticsOverviewResponse,
  BookComparisonResponse,
  BookDetailResponse,
  BookListResponse,
  BookStatisticsListResponse,
  ChapterStatisticsListResponse,
  EditionListResponse,
  HealthResponse,
  PhraseAnalysisResponse,
  VerseListResponse,
  VocabularyResponse,
  WordFrequencyResponse,
} from "../types/api";

const RAW_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8000/api/v1";

export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

type QueryValue = string | number | boolean | undefined | null;

function buildUrl(
  path: string,
  params?: Record<string, QueryValue | QueryValue[]>
): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${API_BASE_URL}${normalizedPath}`);
  if (params) {
    for (const [key, raw] of Object.entries(params)) {
      if (Array.isArray(raw)) {
        for (const item of raw) {
          if (item !== undefined && item !== null && item !== "") {
            url.searchParams.append(key, String(item));
          }
        }
      } else if (raw !== undefined && raw !== null && raw !== "") {
        url.searchParams.set(key, String(raw));
      }
    }
  }
  return url.toString();
}

async function requestJson<T>(
  path: string,
  params?: Record<string, QueryValue | QueryValue[]>,
  signal?: AbortSignal
): Promise<T> {
  const url = buildUrl(path, params);
  let response: Response;
  try {
    response = await fetch(url, {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiError(
      0,
      `Unable to reach BibliaX API at ${API_BASE_URL}. Confirm FastAPI is running.`
    );
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload?.detail) {
        detail = payload.detail;
      }
    } catch {
      // keep status fallback
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getHealth(signal?: AbortSignal): Promise<HealthResponse> {
    return requestJson<HealthResponse>("/health", undefined, signal);
  },

  getEditions(
    params?: { limit?: number; offset?: number },
    signal?: AbortSignal
  ): Promise<EditionListResponse> {
    return requestJson<EditionListResponse>("/editions", params, signal);
  },

  getBooks(
    params?: {
      edition?: string;
      section?: "OT" | "NT" | "DC";
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal
  ): Promise<BookListResponse> {
    return requestJson<BookListResponse>("/books", params, signal);
  },

  getBookDetail(bookId: number, signal?: AbortSignal): Promise<BookDetailResponse> {
    return requestJson<BookDetailResponse>(`/books/${bookId}`, undefined, signal);
  },

  getVerses(
    params: {
      edition?: string;
      book_id?: number;
      book_code?: string;
      chapter?: number;
      q?: string;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal
  ): Promise<VerseListResponse> {
    return requestJson<VerseListResponse>("/verses", params, signal);
  },

  getAnalyticsOverview(
    params?: {
      edition?: string;
      exclude_stopwords?: boolean;
      top_n?: number;
    },
    signal?: AbortSignal
  ): Promise<AnalyticsOverviewResponse> {
    return requestJson<AnalyticsOverviewResponse>(
      "/analytics/overview",
      params,
      signal
    );
  },

  getWordFrequencies(
    params: {
      edition?: string;
      book_code?: string;
      chapter?: number;
      exclude_stopwords?: boolean;
      order?: "most" | "least";
      min_frequency?: number;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal
  ): Promise<WordFrequencyResponse> {
    return requestJson<WordFrequencyResponse>("/analytics/words", params, signal);
  },

  getVocabulary(
    params: {
      edition?: string;
      book_code?: string;
      chapter?: number;
      exclude_stopwords?: boolean;
    },
    signal?: AbortSignal
  ): Promise<VocabularyResponse> {
    return requestJson<VocabularyResponse>("/analytics/vocabulary", params, signal);
  },

  getBookStatistics(
    params: {
      edition?: string;
      section?: "OT" | "NT" | "DC";
      exclude_stopwords?: boolean;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal
  ): Promise<BookStatisticsListResponse> {
    return requestJson<BookStatisticsListResponse>(
      "/analytics/books",
      params,
      signal
    );
  },

  compareBooks(
    params: {
      books: string[];
      edition?: string;
      exclude_stopwords?: boolean;
      top_n_words?: number;
    },
    signal?: AbortSignal
  ): Promise<BookComparisonResponse> {
    return requestJson<BookComparisonResponse>(
      "/analytics/books/compare",
      {
        books: params.books.join(","),
        edition: params.edition,
        exclude_stopwords: params.exclude_stopwords,
        top_n_words: params.top_n_words,
      },
      signal
    );
  },

  getChapterStatistics(
    params: {
      edition?: string;
      book_code?: string;
      exclude_stopwords?: boolean;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal
  ): Promise<ChapterStatisticsListResponse> {
    return requestJson<ChapterStatisticsListResponse>(
      "/analytics/chapters",
      params,
      signal
    );
  },

  analyzePhrases(
    params: {
      q: string;
      edition?: string;
      book_code?: string;
      chapter?: number;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal
  ): Promise<PhraseAnalysisResponse> {
    return requestJson<PhraseAnalysisResponse>("/analytics/phrases", params, signal);
  },
};
