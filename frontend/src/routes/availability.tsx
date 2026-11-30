import { useEffect, useState, type FormEvent } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Search, MapPin, BookOpen, ChevronRight } from "lucide-react";

import {
  AppShell,
  Card,
  CardHeader,
  Badge,
  Btn,
  Table,
  SearchInput,
  td,
} from "@/components/ui-kit";
import { ApiError } from "@/lib/api/client";
import { searchBooks, type Book, type BookListResponse } from "@/lib/api/catalogue";
import {
  getBookAvailability,
  type AvailabilityResponse,
  type CampusAvailability,
} from "@/lib/api/campus";

export const Route = createFileRoute("/availability")({
  head: () => ({
    meta: [
      { title: "Global Book Availability — Aalto Commons" },
      {
        name: "description",
        content: "Compare book availability across library campuses.",
      },
      {
        property: "og:title",
        content: "Global Book Availability — Aalto Commons",
      },
      {
        property: "og:description",
        content: "See which campus has a copy available.",
      },
    ],
  }),
  component: Availability,
});

function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    return error.message;
  }

  return "The request failed. Please try again.";
}

function Availability() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<BookListResponse | null>(null);
  const [searching, setSearching] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  const [selectedBook, setSelectedBook] = useState<Book | null>(null);
  const [availability, setAvailability] = useState<AvailabilityResponse | null>(null);
  const [selectedCampusId, setSelectedCampusId] = useState("");
  const [loadingAvailability, setLoadingAvailability] = useState(false);
  const [availabilityError, setAvailabilityError] = useState<string | null>(null);

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setSearching(true);
    setSearchError(null);
    setResults(null);
    setSelectedBook(null);
    setAvailability(null);
    setSelectedCampusId("");
    setAvailabilityError(null);

    try {
      const response = await searchBooks({
        q: query.trim(),
        page: 1,
        page_size: 20,
      });

      setResults(response);
    } catch (error) {
      setSearchError(getErrorMessage(error));
    } finally {
      setSearching(false);
    }
  }

  useEffect(() => {
    if (!selectedBook) {
      setAvailability(null);
      setSelectedCampusId("");
      return;
    }

    let active = true;

    async function loadAvailability() {
      setLoadingAvailability(true);
      setAvailabilityError(null);
      setAvailability(null);
      setSelectedCampusId("");

      try {
        const response = await getBookAvailability(selectedBook!.id);

        if (active) {
          setAvailability(response);
          setSelectedCampusId(response.campuses[0]?.campus_id ?? "");
        }
      } catch (error) {
        if (active) {
          setAvailabilityError(getErrorMessage(error));
        }
      } finally {
        if (active) {
          setLoadingAvailability(false);
        }
      }
    }

    void loadAvailability();

    return () => {
      active = false;
    };
  }, [selectedBook]);

  const selectedCampus: CampusAvailability | undefined = availability?.campuses.find(
    (campus) => campus.campus_id === selectedCampusId,
  );

  return (
    <AppShell
      title="Global book availability"
      subtitle="Compare physical copies of a catalog title across the library network."
    >
      <Card>
        <CardHeader
          title="Search catalog"
          desc="Search for a bibliographic record to compare its physical copies."
          right={<Badge tone="success">Catalog connected</Badge>}
        />

        <form onSubmit={handleSearch} className="flex gap-2 p-4">
          <SearchInput
            value={query}
            onChange={setQuery}
            placeholder="Search by title, author, ISBN, publisher, or subject…"
          />
          <Btn type="submit" disabled={searching}>
            <Search className="h-4 w-4" />
            {searching ? "Searching…" : "Search"}
          </Btn>
        </form>

        {searchError && (
          <div className="border-t px-5 py-4 text-sm text-destructive" role="alert">
            {searchError}
          </div>
        )}

        {results && (
          <div className="border-t">
            <div className="px-5 py-3 text-xs text-muted-foreground">{results.total} result(s)</div>

            {results.items.length > 0 ? (
              <div className="divide-y">
                {results.items.map((book) => (
                  <div
                    key={book.id}
                    className="flex flex-wrap items-center justify-between gap-3 px-5 py-3"
                  >
                    <div className="min-w-0">
                      <div className="text-sm font-medium">{book.title}</div>
                      <div className="mt-1 text-xs text-muted-foreground">
                        {book.authors.join(", ") || "Unknown author"}
                        {book.isbn ? ` · ISBN ${book.isbn}` : ""}
                      </div>
                    </div>

                    <Btn
                      type="button"
                      variant={selectedBook?.id === book.id ? "primary" : "outline"}
                      onClick={() => setSelectedBook(book)}
                    >
                      {selectedBook?.id === book.id ? "Selected" : "Compare"}
                      <ChevronRight className="h-4 w-4" />
                    </Btn>
                  </div>
                ))}
              </div>
            ) : (
              <div className="px-5 py-8 text-center text-sm text-muted-foreground">
                No books found. Try a different search term.
              </div>
            )}
          </div>
        )}
      </Card>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader
            title="Catalog record"
            desc="Bibliographic information for the selected title."
          />

          {selectedBook ? (
            <div className="space-y-3 p-5">
              <div className="flex items-start gap-3">
                <BookOpen className="mt-0.5 h-5 w-5 shrink-0 text-muted-foreground" />
                <div>
                  <div className="font-medium">{selectedBook.title}</div>
                  {selectedBook.subtitle && (
                    <div className="mt-1 text-sm text-muted-foreground">
                      {selectedBook.subtitle}
                    </div>
                  )}
                </div>
              </div>

              <div className="border-t pt-3 text-sm">
                <div className="text-xs text-muted-foreground">Author(s)</div>
                <div>{selectedBook.authors.join(", ") || "—"}</div>
              </div>

              <div className="text-sm">
                <div className="text-xs text-muted-foreground">ISBN</div>
                <div>{selectedBook.isbn || "—"}</div>
              </div>

              <div className="text-sm">
                <div className="text-xs text-muted-foreground">Publisher</div>
                <div>{selectedBook.publisher || "—"}</div>
              </div>

              <div className="text-sm">
                <div className="text-xs text-muted-foreground">Publication year</div>
                <div>{selectedBook.publication_year ?? "—"}</div>
              </div>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-2 p-8 text-center">
              <Search className="h-7 w-7 text-muted-foreground" />
              <span className="font-medium">No book selected</span>
              <span className="text-xs text-muted-foreground">
                Search the catalog and select a book to compare availability.
              </span>
            </div>
          )}
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Availability by campus"
            desc="Physical copy counts and availability for each campus."
            right={
              <Badge tone={availabilityError ? "danger" : availability ? "success" : "muted"}>
                {availabilityError
                  ? "Error"
                  : loadingAvailability
                    ? "Loading"
                    : availability
                      ? "Connected"
                      : "Awaiting selection"}
              </Badge>
            }
          />

          {availabilityError && (
            <div className="border-b px-5 py-4 text-sm text-destructive" role="alert">
              {availabilityError}
            </div>
          )}

          {loadingAvailability ? (
            <div className="p-8 text-center text-sm text-muted-foreground">
              Loading campus availability…
            </div>
          ) : availability && availability.campuses.length > 0 ? (
            <Table head={["Campus", "Total copies", "Available", "Data source"]}>
              {availability.campuses.map((campus) => (
                <tr
                  key={campus.campus_id}
                  className={selectedCampusId === campus.campus_id ? "bg-muted/50" : ""}
                >
                  <td className={td}>
                    <button
                      type="button"
                      onClick={() => setSelectedCampusId(campus.campus_id)}
                      className="font-medium text-primary hover:underline"
                    >
                      Campus {campus.campus_id}
                    </button>
                  </td>
                  <td className={td}>{campus.total}</td>
                  <td className={td}>
                    <span className="font-medium">{campus.available}</span>
                  </td>
                  <td className={td}>
                    <Badge tone={campus.authoritative ? "success" : "warning"}>
                      {campus.authoritative ? "Authoritative" : "Remote snapshot"}
                    </Badge>
                  </td>
                </tr>
              ))}
            </Table>
          ) : (
            !availabilityError && (
              <div className="flex flex-col items-center gap-2 p-8 text-center">
                <MapPin className="h-7 w-7 text-muted-foreground" />
                <span className="font-medium">
                  {availability ? "No campus data available" : "Availability not loaded"}
                </span>
                <span className="text-xs text-muted-foreground">
                  Select a catalog book to retrieve its campus availability.
                </span>
              </div>
            )
          )}
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader
          title="Available copies"
          desc={
            selectedCampus
              ? `Copy details reported by Campus ${selectedCampus.campus_id}.`
              : "Select a campus to view its copy details."
          }
          right={
            selectedCampus && (
              <Badge tone={selectedCampus.authoritative ? "success" : "warning"}>
                {selectedCampus.authoritative ? "Authoritative data" : "Remote snapshot"}
              </Badge>
            )
          }
        />

        {selectedCampus ? (
          selectedCampus.copies.length > 0 ? (
            <Table head={["Barcode", "Status", "Shelf location"]}>
              {selectedCampus.copies.map((copy) => (
                <tr key={copy.copy_id}>
                  <td className={td}>{copy.barcode}</td>
                  <td className={td}>{copy.status}</td>
                  <td className={td}>{copy.shelf_location || "—"}</td>
                </tr>
              ))}
            </Table>
          ) : (
            <div className="p-6 text-sm text-muted-foreground">
              No copy details were returned for this campus.
            </div>
          )
        ) : (
          <div className="p-6 text-sm text-muted-foreground">
            Select a book and campus to view the copy details.
          </div>
        )}
      </Card>
    </AppShell>
  );
}
