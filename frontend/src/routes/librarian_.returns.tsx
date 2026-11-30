import { useEffect, useState, type FormEvent } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { RefreshCw, Undo2 } from "lucide-react";

import {
  listLoans,
  returnCopy,
  type Loan,
} from "@/lib/api/campus";
import { getBook } from "@/lib/api/catalogue";
import { useAuth } from "@/lib/auth/auth-context";
import type { CampusId } from "@/lib/api/auth";
import {
  AppShell,
  Card,
  CardHeader,
  Badge,
  Table,
  td,
} from "@/components/ui-kit";

export const Route = createFileRoute("/librarian_/returns")({
  head: () => ({
    meta: [
      { title: "Returns — Aalto Commons" },
      {
        name: "description",
        content: "Process book returns at your campus.",
      },
      { property: "og:title", content: "Returns — Aalto Commons" },
      {
        property: "og:description",
        content: "Process returns for campus loans.",
      },
    ],
  }),
  component: Page,
});

interface ReturnRow extends Loan {
  bookTitle: string;
}

function formatDate(value: string | null): string {
  if (!value) return "—";

  return new Intl.DateTimeFormat("en-FI", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function Page() {
  const { user } = useAuth();
  const campusId = user?.campus_id as CampusId | null | undefined;

  const [barcode, setBarcode] = useState("");
  const [returns, setReturns] = useState<ReturnRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadReturns() {
      if (!campusId) {
        setError("Your account is not assigned to a campus.");
        setLoading(false);
        return;
      }

      setLoading(true);
      setError("");

      try {
        const response = await listLoans(campusId, {
          status: "RETURNED",
          page: 1,
          page_size: 100,
        });

        const rows = await Promise.all(
          response.items.map(async (loan) => {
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

        if (active) setReturns(rows);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not load recent returns.",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadReturns();

    return () => {
      active = false;
    };
  }, [campusId, reloadKey]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!campusId) {
      setError("Your account is not assigned to a campus.");
      return;
    }

    setError("");
    setSuccess("");
    setSubmitting(true);

    try {
      const result = await returnCopy(campusId, {
        barcode: barcode.trim(),
      });

      if ("owner_campus" in result) {
        setSuccess(
          result.status === "FORWARDED"
            ? `Return forwarded successfully to campus ${result.owner_campus}.`
            : `Return registered. Campus ${result.owner_campus} is temporarily unavailable; the backend will retry automatically.`,
        );
      } else {
        setSuccess("Return processed successfully.");
      }

      setBarcode("");
      setReloadKey((value) => value + 1);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not process the return.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell
      role="librarian"
      title="Returns"
      subtitle="Process returns at your campus, including copies owned by other campuses."
    >
      <div className="grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader
            title="Process a return"
            desc="Scan or enter the barcode of the returned copy."
            right={<Badge tone="muted">Connected</Badge>}
          />

          <form onSubmit={handleSubmit} className="space-y-4 p-5 text-sm">
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">
                Copy barcode
              </span>
              <input
                className="w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20"
                placeholder="Scan or enter barcode"
                value={barcode}
                onChange={(event) => setBarcode(event.target.value)}
                required
              />
            </label>

            <p className="text-xs text-muted-foreground">
              The backend identifies the owning campus and updates the loan
              and copy status. Physical condition is not recorded by this API.
            </p>

            <button
              type="submit"
              disabled={submitting || !campusId}
              className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? "Processing..." : "Confirm return"}
            </button>
          </form>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Recent returns"
            desc="Returned loans recorded by your campus."
            right={
              <div className="flex items-center gap-2">
                <Badge tone="muted">{returns.length} shown</Badge>
                <button
                  type="button"
                  onClick={() => setReloadKey((value) => value + 1)}
                  disabled={loading}
                  className="rounded-md p-2 text-muted-foreground hover:bg-muted disabled:opacity-50"
                  aria-label="Refresh returns"
                >
                  <RefreshCw className="h-4 w-4" />
                </button>
              </div>
            }
          />

          {error && (
            <p className="mx-5 mt-4 rounded-md bg-destructive/10 p-3 text-sm text-destructive">
              {error}
            </p>
          )}

          {success && (
            <p className="mx-5 mt-4 rounded-md bg-muted p-3 text-sm">
              {success}
            </p>
          )}

          <Table
            head={[
              "Student ID",
              "Book and copy",
              "Returned",
              "Return campus",
            ]}
          >
            {loading ? (
              <tr>
                <td className={td} colSpan={4}>
                  Loading returns...
                </td>
              </tr>
            ) : returns.length === 0 ? (
              <tr>
                <td className={td} colSpan={4}>
                  <div className="flex flex-col items-center gap-2 py-8 text-center">
                    <Undo2 className="h-7 w-7 text-muted-foreground" />
                    <span className="font-medium">No recent returns</span>
                    <span className="text-xs text-muted-foreground">
                      Returned loans recorded by this campus will appear here.
                    </span>
                  </div>
                </td>
              </tr>
            ) : (
              returns.map((loan) => (
                <tr key={loan.id}>
                  <td className={td}>
                    <span className="font-mono text-xs">{loan.user_id}</span>
                  </td>
                  <td className={td}>
                    <div className="font-medium">{loan.bookTitle}</div>
                    <div className="text-xs text-muted-foreground">
                      {loan.barcode}
                    </div>
                  </td>
                  <td className={td}>{formatDate(loan.returned_at)}</td>
                  <td className={td}>
                    {loan.returned_at_campus ?? "—"}
                  </td>
                </tr>
              ))
            )}
          </Table>
        </Card>
      </div>
    </AppShell>
  );
}
