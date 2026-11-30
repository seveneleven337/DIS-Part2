import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { BookCopy, Plus, RefreshCw } from "lucide-react";
import {
  AppShell,
  Card,
  CardHeader,
  Badge,
  Btn,
  Table,
  td,
  SearchInput,
} from "@/components/ui-kit";
import { useAuth } from "@/lib/auth/auth-context";
import type { CampusId } from "@/lib/api/auth";
import {
  createCopy,
  listCopies,
  updateCopy,
} from "@/lib/api/campus";
import type {
  CopyStatus,
  PhysicalCopy,
} from "@/lib/api/campus";
import { getBook, searchBooks } from "@/lib/api/catalogue";
import type { Book } from "@/lib/api/catalogue";

export const Route = createFileRoute("/librarian_/inventory")({
  head: () => ({
    meta: [
      { title: "Local Inventory — Aalto Commons" },
      {
        name: "description",
        content: "Manage physical copies held at your campus.",
      },
      { property: "og:title", content: "Local Inventory — Aalto Commons" },
      {
        property: "og:description",
        content: "Manage physical copies at your campus.",
      },
    ],
  }),
  component: Page,
});

const PAGE_SIZE = 100;

const editableStatuses: CopyStatus[] = [
  "AVAILABLE",
  "RESERVED",
  "MAINTENANCE",
  "LOST",
  "WITHDRAWN",
];

const statusTone: Record<
  CopyStatus,
  "success" | "warning" | "danger" | "info" | "muted"
> = {
  AVAILABLE: "success",
  LOANED: "info",
  IN_TRANSIT: "warning",
  RESERVED: "warning",
  MAINTENANCE: "warning",
  LOST: "danger",
  WITHDRAWN: "muted",
  TRANSFERRED: "muted",
};

function formatStatus(status: CopyStatus): string {
  return status.replaceAll("_", " ");
}

function Page() {
  const { user } = useAuth();
  const campusId = user?.campus_id as CampusId | null | undefined;

  const [copies, setCopies] = useState<PhysicalCopy[]>([]);
  const [books, setBooks] = useState<Record<string, Book>>({});
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [savingCopyId, setSavingCopyId] = useState<string | null>(null);

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [bookSearch, setBookSearch] = useState("");
  const [bookResults, setBookResults] = useState<Book[]>([]);
  const [selectedBookId, setSelectedBookId] = useState("");
  const [shelfLocation, setShelfLocation] = useState("");
  const [barcode, setBarcode] = useState("");
  const [acquiredAt, setAcquiredAt] = useState("");
  const [searchingBooks, setSearchingBooks] = useState(false);
  const [creating, setCreating] = useState(false);
  const [formError, setFormError] = useState("");
  const [successMessage, setSuccessMessage] = useState("");

  const loadInventory = useCallback(async () => {
    if (!campusId) {
      setLoading(false);
      setError("Your account is not assigned to a campus.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await listCopies(campusId, {
        page,
        page_size: PAGE_SIZE,
      });

      setCopies(response.items);
      setTotal(response.total);

      const bookIds = [
        ...new Set(response.items.map((copy) => copy.catalogue_book_id)),
      ];

      const bookResults = await Promise.all(
        bookIds.map(async (bookId) => {
          try {
            return await getBook(bookId);
          } catch {
            return null;
          }
        }),
      );

      const bookMap: Record<string, Book> = {};

      for (const book of bookResults) {
        if (book) {
          bookMap[book.id] = book;
        }
      }

      setBooks((previous) => ({ ...previous, ...bookMap }));
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load campus inventory.",
      );
    } finally {
      setLoading(false);
    }
  }, [campusId, page]);

  useEffect(() => {
    void loadInventory();
  }, [loadInventory]);

  const filteredCopies = useMemo(() => {
    const query = search.trim().toLowerCase();

    if (!query) {
      return copies;
    }

    return copies.filter((copy) => {
      const book = books[copy.catalogue_book_id];

      const searchable = [
        book?.title,
        book?.isbn,
        book?.authors.join(" "),
        copy.barcode,
        copy.id,
        copy.shelf_location,
        copy.status,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();

      return searchable.includes(query);
    });
  }, [copies, books, search]);

  async function handleBookSearch() {
    setSearchingBooks(true);
    setFormError("");

    try {
      const response = await searchBooks({
        q: bookSearch,
        page: 1,
        page_size: 10,
      });

      setBookResults(response.items);
      setSelectedBookId("");
    } catch (searchError) {
      setFormError(
        searchError instanceof Error
          ? searchError.message
          : "Could not search the catalogue.",
      );
    } finally {
      setSearchingBooks(false);
    }
  }

  async function handleCreateCopy(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!campusId || !selectedBookId) {
      setFormError("Select a book from the catalogue first.");
      return;
    }

    setCreating(true);
    setFormError("");
    setSuccessMessage("");

    try {
      await createCopy(campusId, {
        catalogue_book_id: selectedBookId,
        ...(barcode.trim() ? { barcode: barcode.trim() } : {}),
        ...(shelfLocation.trim()
          ? { shelf_location: shelfLocation.trim() }
          : {}),
        ...(acquiredAt ? { acquired_at: acquiredAt } : {}),
      });

      setShowCreateForm(false);
      setBookSearch("");
      setBookResults([]);
      setSelectedBookId("");
      setShelfLocation("");
      setBarcode("");
      setAcquiredAt("");
      setPage(1);
      setSuccessMessage("The physical copy was registered successfully.");

      if (page === 1) {
        await loadInventory();
      }
    } catch (createError) {
      setFormError(
        createError instanceof Error
          ? createError.message
          : "Could not register the copy.",
      );
    } finally {
      setCreating(false);
    }
  }

  async function handleStatusChange(
    copy: PhysicalCopy,
    status: CopyStatus,
  ) {
    if (!campusId || status === copy.status) {
      return;
    }

    setSavingCopyId(copy.id);
    setError("");
    setSuccessMessage("");

    try {
      const updatedCopy = await updateCopy(campusId, copy.id, { status });

      setCopies((current) =>
        current.map((item) =>
          item.id === updatedCopy.id ? updatedCopy : item,
        ),
      );

      setSuccessMessage(`Copy ${copy.barcode} was updated.`);
    } catch (updateError) {
      setError(
        updateError instanceof Error
          ? updateError.message
          : "Could not update the copy.",
      );
    } finally {
      setSavingCopyId(null);
    }
  }

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <AppShell
      role="librarian"
      title="Local inventory"
      subtitle="Physical copies owned by your assigned campus."
      actions={
        <>
          <Btn variant="outline" onClick={() => void loadInventory()}>
            <RefreshCw className="h-4 w-4" />
            Refresh
          </Btn>
          <Btn
            onClick={() => {
              setShowCreateForm((visible) => !visible);
              setFormError("");
              setSuccessMessage("");
            }}
          >
            <Plus className="h-4 w-4" />
            Register copy
          </Btn>
        </>
      }
    >
      {showCreateForm && (
        <Card className="mb-6">
          <CardHeader
            title="Register a physical copy"
            desc="Select a book from the global catalogue and add a copy to your campus."
          />

          <form onSubmit={handleCreateCopy} className="space-y-4 p-5">
            <div>
              <label className="mb-1.5 block text-sm font-medium">
                Find a catalogue book
              </label>

              <div className="flex flex-wrap gap-2">
                <div className="min-w-0 flex-1">
                  <SearchInput
                    placeholder="Search by title, author or ISBN…"
                    value={bookSearch}
                    onChange={setBookSearch}
                  />
                </div>

                <Btn
                  type="button"
                  variant="outline"
                  disabled={searchingBooks || !bookSearch.trim()}
                  onClick={() => void handleBookSearch()}
                >
                  {searchingBooks ? "Searching…" : "Search catalogue"}
                </Btn>
              </div>

              {bookResults.length > 0 && (
                <div className="mt-3 divide-y rounded-md border">
                  {bookResults.map((book) => (
                    <button
                      key={book.id}
                      type="button"
                      onClick={() => setSelectedBookId(book.id)}
                      className={`block w-full px-3 py-3 text-left hover:bg-muted/50 ${
                        selectedBookId === book.id ? "bg-info-soft" : ""
                      }`}
                    >
                      <span className="block text-sm font-medium">
                        {book.title}
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {book.authors.join(", ") || "Unknown author"}
                        {book.isbn ? ` · ISBN ${book.isbn}` : ""}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {selectedBookId && (
              <p className="text-sm text-success">
                Selected:{" "}
                {bookResults.find((book) => book.id === selectedBookId)?.title}
              </p>
            )}

            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label
                  htmlFor="copy-barcode"
                  className="mb-1.5 block text-sm font-medium"
                >
                  Barcode (optional)
                </label>
                <input
                  id="copy-barcode"
                  value={barcode}
                  onChange={(event) => setBarcode(event.target.value)}
                  placeholder={`Auto-generated for campus ${campusId ?? ""}`}
                  className="w-full rounded-md border bg-card px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label
                  htmlFor="copy-shelf"
                  className="mb-1.5 block text-sm font-medium"
                >
                  Shelf location
                </label>
                <input
                  id="copy-shelf"
                  value={shelfLocation}
                  onChange={(event) => setShelfLocation(event.target.value)}
                  placeholder="e.g. A-12-03"
                  className="w-full rounded-md border bg-card px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label
                  htmlFor="copy-acquired"
                  className="mb-1.5 block text-sm font-medium"
                >
                  Acquired date
                </label>
                <input
                  id="copy-acquired"
                  type="date"
                  value={acquiredAt}
                  onChange={(event) => setAcquiredAt(event.target.value)}
                  className="w-full rounded-md border bg-card px-3 py-2 text-sm"
                />
              </div>
            </div>

            {formError && (
              <p className="text-sm text-destructive">{formError}</p>
            )}

            <div className="flex flex-wrap justify-end gap-2">
              <Btn
                type="button"
                variant="outline"
                onClick={() => setShowCreateForm(false)}
              >
                Cancel
              </Btn>
              <Btn type="submit" disabled={creating || !selectedBookId}>
                {creating ? "Registering…" : "Register copy"}
              </Btn>
            </div>
          </form>
        </Card>
      )}

      {successMessage && (
        <p className="mb-4 rounded-md bg-success-soft px-4 py-3 text-sm text-success">
          {successMessage}
        </p>
      )}

      <Card>
        <CardHeader
          title="Physical copies"
          desc={`${total} copies registered at this campus.`}
          right={<Badge tone="info">Campus {campusId ?? "—"}</Badge>}
        />

        <div className="flex flex-wrap items-center gap-3 border-b p-4">
          <SearchInput
            placeholder="Search by title, ISBN or copy barcode…"
            value={search}
            onChange={setSearch}
          />
          <Badge tone="muted">{filteredCopies.length} shown</Badge>
        </div>

        {error && (
          <p className="border-b px-5 py-3 text-sm text-destructive">
            {error}
          </p>
        )}

        <Table
          head={[
            "Title",
            "Barcode",
            "Shelf location",
            "Status",
            "Update status",
          ]}
        >
          {loading ? (
            <tr>
              <td className={td} colSpan={5}>
                <p className="py-8 text-center text-sm text-muted-foreground">
                  Loading campus inventory…
                </p>
              </td>
            </tr>
          ) : filteredCopies.length === 0 ? (
            <tr>
              <td className={td} colSpan={5}>
                <div className="flex flex-col items-center gap-2 py-8 text-center">
                  <BookCopy className="h-7 w-7 text-muted-foreground" />
                  <span className="font-medium">
                    {search
                      ? "No matching copies"
                      : "No inventory data available"}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {search
                      ? "Try another search term."
                      : "Register a copy to add it to this campus."}
                  </span>
                </div>
              </td>
            </tr>
          ) : (
            filteredCopies.map((copy) => {
              const book = books[copy.catalogue_book_id];
              const canChangeStatus = editableStatuses.includes(copy.status);

              return (
                <tr key={copy.id}>
                  <td className={td}>
                    <div className="font-medium">
                      {book?.title ?? "Book details unavailable"}
                    </div>
                    <div className="text-xs text-muted-foreground">
                      {book?.authors.join(", ") || copy.catalogue_book_id}
                    </div>
                    {book?.isbn && (
                      <div className="text-xs text-muted-foreground">
                        ISBN {book.isbn}
                      </div>
                    )}
                  </td>

                  <td className={`${td} font-mono text-xs`}>
                    {copy.barcode}
                  </td>

                  <td className={td}>{copy.shelf_location || "—"}</td>

                  <td className={td}>
                    <Badge tone={statusTone[copy.status]}>
                      {formatStatus(copy.status)}
                    </Badge>
                  </td>

                  <td className={td}>
                    {canChangeStatus ? (
                      <select
                        aria-label={`Update status for ${copy.barcode}`}
                        value={copy.status}
                        disabled={savingCopyId === copy.id}
                        onChange={(event) =>
                          void handleStatusChange(
                            copy,
                            event.target.value as CopyStatus,
                          )
                        }
                        className="max-w-40 rounded-md border bg-card px-2 py-1.5 text-xs disabled:opacity-50"
                      >
                        {editableStatuses.map((status) => (
                          <option key={status} value={status}>
                            {formatStatus(status)}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <span className="text-xs text-muted-foreground">
                        Managed by workflow
                      </span>
                    )}
                  </td>
                </tr>
              );
            })
          )}
        </Table>

        <div className="flex items-center justify-between border-t px-5 py-3">
          <span className="text-xs text-muted-foreground">
            Page {page} of {totalPages}
          </span>

          <div className="flex gap-2">
            <Btn
              variant="outline"
              disabled={page <= 1 || loading}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Previous
            </Btn>
            <Btn
              variant="outline"
              disabled={page >= totalPages || loading}
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </Btn>
          </div>
        </div>
      </Card>
    </AppShell>
  );
}
