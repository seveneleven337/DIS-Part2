import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  BookOpen,
  BookMarked,
  Search,
  ChevronLeft,
  ChevronRight,
  CalendarClock,
} from "lucide-react";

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
import { searchBooks, getBook, type Book, type BookListResponse } from "@/lib/api/catalogue";
import { listMyLoans, type Loan } from "@/lib/api/campus";
import { useAuth } from "@/lib/auth/auth-context";
import type { CampusId } from "@/lib/api/auth";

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

interface StudentLoanRow extends Loan {
  campusId: CampusId;
  bookTitle: string;
}

const CAMPUSES: CampusId[] = ["A", "B", "C"];

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }

  return "Could not load the catalog. Please try again.";
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat("en-FI", {
    dateStyle: "medium",
  }).format(new Date(value));
}

function Student() {
  const { user } = useAuth();

  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [page, setPage] = useState(1);
  const [result, setResult] = useState<BookListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [activeLoans, setActiveLoans] = useState<StudentLoanRow[]>([]);
  const [loansLoading, setLoansLoading] = useState(true);
  const [loansError, setLoansError] = useState<string | null>(null);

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

  useEffect(() => {
    let active = true;

    async function loadActiveLoans() {
      if (!user) {
        setActiveLoans([]);
        setLoansError("Your user session is not available.");
        setLoansLoading(false);
        return;
      }

      setLoansLoading(true);
      setLoansError(null);

      try {
        const campusResults = await Promise.all(
          CAMPUSES.map(async (campusId) => {
            const response = await listMyLoans(campusId, {
              status: "ACTIVE",
              page: 1,
              page_size: 100,
            });

            return response.items.map((loan) => ({
              ...loan,
              campusId,
            }));
          }),
        );

        const allLoans = campusResults
          .flat()
          .sort(
            (first, second) =>
              new Date(first.due_at).getTime() - new Date(second.due_at).getTime(),
          );

        const rows = await Promise.all(
          allLoans.map(async (loan) => {
            try {
              const book = await getBook(loan.catalogue_book_id);

              return {
                ...loan,
                bookTitle: book.title,
              };
            } catch {
              return {
                ...loan,
                bookTitle: "Book details unavailable",
              };
            }
          }),
        );

        if (active) {
          setActiveLoans(rows);
        }
      } catch (requestError) {
        if (active) {
          setActiveLoans([]);
          setLoansError(
            requestError instanceof Error
              ? requestError.message
              : "Could not load your active loans.",
          );
        }
      } finally {
        if (active) {
          setLoansLoading(false);
        }
      }
    }

    void loadActiveLoans();

    return () => {
      active = false;
    };
  }, [user]);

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
              <Badge tone={error ? "danger" : "success"}>
                {error ? "Error" : "Connected"}
              </Badge>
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
                      <div className="mt-1 text-xs text-muted-foreground">
                        {book.subtitle}
                      </div>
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
            right={
              <Badge tone={loansError ? "danger" : "muted"}>
                {loansLoading
                  ? "Loading"
                  : loansError
                    ? "Error"
                    : `${activeLoans.length} active`}
              </Badge>
            }
          />

          {loansError ? (
            <div className="p-6 text-sm text-destructive" role="alert">
              {loansError}
            </div>
          ) : loansLoading ? (
            <div className="flex flex-col items-center gap-2 p-8 text-center">
              <BookMarked className="h-7 w-7 text-muted-foreground" />
              <span className="text-sm text-muted-foreground">
                Loading your active loans…
              </span>
            </div>
          ) : activeLoans.length === 0 ? (
            <div className="flex flex-col items-center gap-2 p-8 text-center">
              <BookMarked className="h-7 w-7 text-muted-foreground" />
              <span className="font-medium">No active loans</span>
              <span className="text-xs text-muted-foreground">
                You currently have no books borrowed.
              </span>
            </div>
          ) : (
            <div className="divide-y">
              {activeLoans.slice(0, 5).map((loan) => (
                <div key={loan.id} className="flex items-start gap-3 p-4">
                  <BookMarked className="mt-1 h-4 w-4 shrink-0 text-muted-foreground" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{loan.bookTitle}</p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Copy: {loan.barcode} · Campus {loan.campusId}
                    </p>
                    <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                      <CalendarClock className="h-3 w-3" />
                      Due {formatDate(loan.due_at)}
                    </p>
                  </div>
                </div>
              ))}

              {activeLoans.length > 5 && (
                <p className="px-4 py-2 text-xs text-muted-foreground">
                  And {activeLoans.length - 5} more active loan(s).
                </p>
              )}
            </div>
          )}

          <div className="border-t p-4 text-xs">
            <Link to="/student/loans" className="text-primary hover:underline">
              View all my loans
            </Link>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
