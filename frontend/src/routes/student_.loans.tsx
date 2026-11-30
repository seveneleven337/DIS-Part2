import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { BookMarked, History, RefreshCw } from "lucide-react";

import {
  listMyLoans,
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

export const Route = createFileRoute("/student_/loans")({
  head: () => ({
    meta: [
      { title: "My Loans — Aalto Commons" },
      {
        name: "description",
        content: "Your active loans, due dates and borrowing history.",
      },
      { property: "og:title", content: "My Loans — Aalto Commons" },
      {
        property: "og:description",
        content: "Track active loans and history across campuses.",
      },
    ],
  }),
  component: Page,
});

interface StudentLoanRow extends Loan {
  campusId: CampusId;
  bookTitle: string;
}

const CAMPUSES: CampusId[] = ["A", "B", "C"];

function formatDate(value: string | null): string {
  if (!value) return "—";

  return new Intl.DateTimeFormat("en-FI", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function Page() {
  const { user } = useAuth();

  const [loans, setLoans] = useState<StudentLoanRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let active = true;

    async function loadLoans() {
      if (!user) {
        setLoading(false);
        setError("Your user session is not available.");
        return;
      }

      setLoading(true);
      setError("");

      try {
        const campusResults = await Promise.all(
          CAMPUSES.map(async (campusId) => {
            const response = await listMyLoans(campusId, {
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
              new Date(second.loaned_at).getTime() -
              new Date(first.loaned_at).getTime(),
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

        if (active) setLoans(rows);
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Could not load your loans.",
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
  }, [user, reloadKey]);

  const activeLoans = loans.filter((loan) => loan.status === "ACTIVE");
  const returnedLoans = loans.filter((loan) => loan.status === "RETURNED");

  return (
    <AppShell
      role="student"
      title="My loans"
      subtitle="View your active loans and borrowing history across all campuses."
    >
      {error && (
        <p className="mb-6 rounded-md bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </p>
      )}

      <Card>
        <CardHeader
          title="Active loans"
          desc="Books currently borrowed from the library network."
          right={
            <div className="flex items-center gap-2">
              <Badge tone="muted">{activeLoans.length} active</Badge>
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

        <Table
          head={[
            "Title",
            "Copy",
            "Campus",
            "Issued",
            "Due",
            "Status",
          ]}
        >
          {loading ? (
            <tr>
              <td className={td} colSpan={6}>
                Loading your loans...
              </td>
            </tr>
          ) : activeLoans.length === 0 ? (
            <tr>
              <td className={td} colSpan={6}>
                <div className="flex flex-col items-center gap-2 py-8 text-center">
                  <BookMarked className="h-7 w-7 text-muted-foreground" />
                  <span className="font-medium">No active loans</span>
                  <span className="text-xs text-muted-foreground">
                    Your active loans will appear here.
                  </span>
                </div>
              </td>
            </tr>
          ) : (
            activeLoans.map((loan) => (
              <tr key={loan.id}>
                <td className={td}>
                  <span className="font-medium">{loan.bookTitle}</span>
                </td>
                <td className={td}>{loan.barcode}</td>
                <td className={td}>{loan.campusId}</td>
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

      <Card className="mt-6">
        <CardHeader
          title="Loan history"
          desc="Previously returned books across all campuses."
          right={<Badge tone="muted">{returnedLoans.length} returned</Badge>}
        />

        <Table
          head={[
            "Title",
            "Copy",
            "Issuing campus",
            "Returned at",
            "Return campus",
          ]}
        >
          {loading ? (
            <tr>
              <td className={td} colSpan={5}>
                Loading loan history...
              </td>
            </tr>
          ) : returnedLoans.length === 0 ? (
            <tr>
              <td className={td} colSpan={5}>
                <div className="flex flex-col items-center gap-2 py-8 text-center">
                  <History className="h-7 w-7 text-muted-foreground" />
                  <span className="font-medium">No loan history</span>
                  <span className="text-xs text-muted-foreground">
                    Previously returned books will appear here.
                  </span>
                </div>
              </td>
            </tr>
          ) : (
            returnedLoans.map((loan) => (
              <tr key={loan.id}>
                <td className={td}>
                  <span className="font-medium">{loan.bookTitle}</span>
                </td>
                <td className={td}>{loan.barcode}</td>
                <td className={td}>{loan.campusId}</td>
                <td className={td}>{formatDate(loan.returned_at)}</td>
                <td className={td}>{loan.returned_at_campus ?? "—"}</td>
              </tr>
            ))
          )}
        </Table>
      </Card>
    </AppShell>
  );
}
