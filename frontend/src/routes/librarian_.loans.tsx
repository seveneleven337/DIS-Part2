import { useEffect, useState, type FormEvent } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { ArrowLeftRight, RefreshCw } from "lucide-react";

import {
  borrowCopy,
  listLoans,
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

export const Route = createFileRoute("/librarian_/loans")({
  head: () => ({
    meta: [
      { title: "Loans — Aalto Commons" },
      {
        name: "description",
        content: "Issue and track loans at your campus.",
      },
      { property: "og:title", content: "Loans — Aalto Commons" },
      {
        property: "og:description",
        content: "Issue and track campus loans.",
      },
    ],
  }),
  component: Page,
});

interface LoanRow extends Loan {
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

  const [loans, setLoans] = useState<LoanRow[]>([]);
  const [userId, setUserId] = useState("");
  const [barcode, setBarcode] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadLoans() {
      if (!campusId) {
        setError("Your account is not assigned to a campus.");
        setLoading(false);
        return;
      }

      setLoading(true);
      setError("");

      try {
        const response = await listLoans(campusId, {
          status: "ACTIVE",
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

        if (active) {
          setLoans(rows);
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not load campus loans.",
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void loadLoans();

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
      await borrowCopy(campusId, {
        user_id: userId.trim(),
        barcode: barcode.trim(),
      });

      setSuccess("Loan created successfully.");
      setUserId("");
      setBarcode("");
      setReloadKey((value) => value + 1);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not create the loan.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AppShell
      role="librarian"
      title="Loans"
      subtitle="Manage loans for physical copies owned by your assigned campus."
    >
      <div className="grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader
            title="Issue new loan"
            desc="Enter the borrower's user ID and the copy barcode."
            right={<Badge tone="muted">Connected</Badge>}
          />

          <form onSubmit={handleSubmit} className="space-y-4 p-5 text-sm">
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">
                Student user ID
              </span>
              <input
                className="w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20"
                placeholder="UUID of the student"
                value={userId}
                onChange={(event) => setUserId(event.target.value)}
                required
              />
            </label>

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
              The loan period and due date are calculated by the backend.
              The borrower must exist and have an active account.
            </p>

            <button
              type="submit"
              disabled={submitting || !campusId}
              className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? "Creating loan..." : "Issue loan"}
            </button>
          </form>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Current loans"
            desc="Active loans of copies owned by your campus."
            right={
              <div className="flex items-center gap-2">
                <Badge tone="muted">{loans.length} shown</Badge>
                <button
                  type="button"
                  onClick={() => setReloadKey((value) => value + 1)}
                  disabled={loading}
                  className="rounded-md p-2 text-muted-foreground hover:bg-muted disabled:opacity-50"
                  aria-label="Refresh loans"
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
              "Issued",
              "Due",
              "Status",
            ]}
          >
            {loading ? (
              <tr>
                <td className={td} colSpan={5}>
                  Loading loans...
                </td>
              </tr>
            ) : loans.length === 0 ? (
              <tr>
                <td className={td} colSpan={5}>
                  <div className="flex flex-col items-center gap-2 py-8 text-center">
                    <ArrowLeftRight className="h-7 w-7 text-muted-foreground" />
                    <span className="font-medium">No active loans</span>
                    <span className="text-xs text-muted-foreground">
                      Active loans issued by this campus will appear here.
                    </span>
                  </div>
                </td>
              </tr>
            ) : (
              loans.map((loan) => (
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
                  <td className={td}>{formatDate(loan.loaned_at)}</td>
                  <td className={td}>{formatDate(loan.due_at)}</td>
                  <td className={td}>
                    <Badge tone="muted">{loan.status}</Badge>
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
