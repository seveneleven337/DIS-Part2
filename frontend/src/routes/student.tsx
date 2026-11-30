import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { BookOpen, BookMarked, Search, ChevronLeft, ChevronRight } from "lucide-react";

import {
  AppShell,
  Card,
  CardHeader,
  Badge,
  Table,
  SearchInput,
  Btn,
  td,
} from "@/components/ui-kit";
import { ApiError } from "@/lib/api/client";
import { searchBooks, type Book, type BookListResponse } from "@/lib/api/catalogue";

export const Route = createFileRoute("/student")({
  head: () => ({
    meta: [
      { title: "Student Dashboard — Aalto Commons" },
      {
        name: "description",
        content: "Search the catalog and track your library loans.",
      },
      { property: "og:title", content: "Student Dashboard — Aalto Commons" },
      {
        property: "og:description",
        content: "Search books and manage your library loans.",
      },
    ],
  }),
  component: Student,
});

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }

  return "Could not load the catalog. Please try again.";
}

function Student() {
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<BookListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;

    async function loadBooks() {
      setLoading(true);
      setError(null);

      try {
        const response = await searchBooks({
          q: submittedQuery,
          page,
          page_size: 10,
        });

        if (active) {
          setResult(response);
        }
      } catch (requestError) {
        if (active) {
          setError(getErrorMessage(requestError));
          setResult(null);
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void loadBooks();

    return () => {
      active = false;
    };
  }, [submittedQuery, page]);

  function handleSearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPage(1);
    setSubmittedQuery(query.trim());
  }

  function changePage(nextPage: number) {
    if (nextPage < 1 || (result && nextPage > result.pages)) {
      return;
    }

    setPage(nextPage);
  }

  return (
    <AppShell
      role="student"
      title="Student dashboard"
      subtitle="Search the shared catalog and manage your library loans."
    >
      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader
            title="Book catalog"
            desc="Search bibliographic records available across the library network."
            right={
              <Badge tone={error ? "danger" : "success"}>{error ? "Error" : "Connected"}</Badge>
            }
          />

          <form onSubmit={handleSearch} className="flex gap-2 border-b p-4">
            <SearchInput
              value={query}
              onChange={setQuery}
              placeholder="Search by title, author, ISBN, publisher, or subject…"
            />
            <Btn type="submit" disabled={loading}>
              <Search className="h-4 w-4" />
              Search
            </Btn>
          </form>

          {error && (
            <div className="border-b px-5 py-4 text-sm text-destructive" role="alert">
              {error}
            </div>
          )}

          <Table head={["Title", "Author", "ISBN", "Language"]}>
            {loading ? (
              <tr>
                <td className={td} colSpan={4}>
                  <div className="py-8 text-center text-sm text-muted-foreground">
                    Loading catalog…
                  </div>
                </td>
              </tr>
            ) : result && result.items.length > 0 ? (
              result.items.map((book: Book) => (
                <tr key={book.id}>
                  <td className={td}>
                    <div className="font-medium">{book.title}</div>
                    {book.subtitle && (
                      <div className="mt-1 text-xs text-muted-foreground">{book.subtitle}</div>
                    )}
                  </td>
                  <td className={td}>{book.authors.join(", ") || "—"}</td>
                  <td className={td}>{book.isbn || "—"}</td>
                  <td className={td}>{book.language}</td>
                </tr>
              ))
            ) : (
              <tr>
                <td className={td} colSpan={4}>
                  <div className="flex flex-col items-center gap-2 py-8 text-center">
                    <BookOpen className="h-7 w-7 text-muted-foreground" />
                    <span className="font-medium">No books found</span>
                    <span className="text-xs text-muted-foreground">
                      {submittedQuery
                        ? "Try a different search term."
                        : "There are no catalog records to display."}
                    </span>
                  </div>
                </td>
              </tr>
            )}
          </Table>

          <div className="flex items-center justify-between border-t px-5 py-3">
            <span className="text-xs text-muted-foreground">
              {result
                ? `${result.total} book(s) · Page ${result.page} of ${result.pages}`
                : "Catalog results"}
            </span>

            <div className="flex gap-2">
              <Btn
                type="button"
                variant="outline"
                disabled={loading || page <= 1}
                onClick={() => changePage(page - 1)}
                aria-label="Previous page"
              >
                <ChevronLeft className="h-4 w-4" />
              </Btn>
              <Btn
                type="button"
                variant="outline"
                disabled={loading || !result || page >= result.pages}
                onClick={() => changePage(page + 1)}
                aria-label="Next page"
              >
                <ChevronRight className="h-4 w-4" />
              </Btn>
            </div>
          </div>

          <div className="border-t px-5 py-3 text-xs text-muted-foreground">
            <Link to="/availability" className="text-primary hover:underline">
              Compare availability across campuses
            </Link>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="My active loans"
            desc="Books currently borrowed by your account."
            right={<Badge tone="muted">Not connected</Badge>}
          />
          <div className="flex flex-col items-center gap-2 p-8 text-center">
            <BookMarked className="h-7 w-7 text-muted-foreground" />
            <span className="font-medium">Loan data is not connected</span>
            <span className="text-xs text-muted-foreground">
              Your active loans will appear here in a later integration step.
            </span>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
