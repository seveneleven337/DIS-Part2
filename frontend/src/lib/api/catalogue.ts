import { apiRequest } from "@/lib/api/client";

export interface Book {
  id: string;
  isbn: string | null;
  title: string;
  subtitle: string | null;
  authors: string[];
  publisher: string | null;
  publication_year: number | null;
  language: string;
  description: string | null;
  subjects: string[];
  created_at: string;
  updated_at: string;
}

export interface BookListResponse {
  items: Book[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface BookSearchParams {
  q?: string;
  page?: number;
  page_size?: number;
}

export async function searchBooks(
  params: BookSearchParams = {},
): Promise<BookListResponse> {
  const query = new URLSearchParams();

  if (params.q?.trim()) {
    query.set("q", params.q.trim());
  }

  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.page_size ?? 10));

  return apiRequest<BookListResponse>(
    `/api/catalogue/books?${query.toString()}`,
  );
}

export async function getBook(bookId: string): Promise<Book> {
  return apiRequest<Book>(
    `/api/catalogue/books/${encodeURIComponent(bookId)}`,
  );
}
