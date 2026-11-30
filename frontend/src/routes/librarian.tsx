import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  BookCopy,
  ArrowLeftRight,
  ClipboardList,
  RotateCcw,
} from "lucide-react";

import {
  AppShell,
  Card,
  CardHeader,
  Badge,
  Btn,
} from "@/components/ui-kit";

import { useAuth } from "@/lib/auth/auth-context";

import {
  listCopies,
  listLoans,
  type PhysicalCopy,
  type Loan,
  type CampusId,
} from "@/lib/api/campus";

const PAGE_SIZE = 100;

type DashboardData = {
  copies: PhysicalCopy[];
  activeLoans: Loan[];
  returnedLoans: Loan[];
};

function formatDate(value?: string | null) {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "—";

  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  }).format(date);
}

export const Route = createFileRoute("/librarian")({
  head: () => ({
    meta: [
      { title: "Librarian Dashboard — Aalto Commons" },
      {
        name: "description",
        content: "Manage local inventory, loans, and returns.",
      },
      { property: "og:title", content: "Librarian Dashboard — Aalto Commons" },
      {
        property: "og:description",
        content: "Campus inventory, loans and returns in one place.",
      },
    ],
  }),
  component: Librarian,
});

function Librarian() {
  const { user } = useAuth();
  const campusId = user?.campus_id as CampusId | undefined;

  const [data, setData] = useState<DashboardData>({
    copies: [],
    activeLoans: [],
    returnedLoans: [],
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let cancelled = false;

    async function loadDashboard() {
      if (!campusId) {
        setLoading(false);
        setError("Your account is not assigned to a campus.");
        return;
      }

      setLoading(true);
      setError(null);

      try {
        const [copiesResponse, activeLoansResponse, returnedLoansResponse] =
          await Promise.all([
            listCopies(campusId, {
              page: 1,
              page_size: PAGE_SIZE,
            }),
            listLoans(campusId, {
              status: "ACTIVE",
              page: 1,
              page_size: PAGE_SIZE,
            }),
            listLoans(campusId, {
              status: "RETURNED",
              page: 1,
              page_size: PAGE_SIZE,
            }),
          ]);

        if (cancelled) return;

        setData({
          copies: copiesResponse.items,
          activeLoans: activeLoansResponse.items,
          returnedLoans: returnedLoansResponse.items,
        });
      } catch (loadError) {
        if (!cancelled) {
          setError(
            loadError instanceof Error
              ? loadError.message
              : "Unable to load campus dashboard data.",
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void loadDashboard();

    return () => {
      cancelled = true;
    };
  }, [campusId, refreshKey]);

  const availableCopies = data.copies.filter(
    (copy) => copy.status === "AVAILABLE",
  );

  const overdueLoans = data.activeLoans.filter((loan) => {
    if (!loan.due_at) return false;
    return new Date(loan.due_at).getTime() < Date.now();
  });

  return (
    <AppShell
      role="librarian"
      title="Library dashboard"
      subtitle="Manage physical copies and loans belonging to your assigned campus."
      actions={
        <Link to="/librarian/inventory">
          <Btn>
            <BookCopy className="h-4 w-4" />
            Register copy
          </Btn>
        </Link>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-5">
          <div className="flex items-center gap-3">
            <BookCopy className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Inventory</div>
              <div className="text-xs text-muted-foreground">
                {loading ? "Loading..." : `${data.copies.length} physical copies`}
              </div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <ArrowLeftRight className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Loans</div>
              <div className="text-xs text-muted-foreground">
                {loading ? "Loading..." : `${data.activeLoans.length} active loans`}
              </div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <RotateCcw className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Returns</div>
              <div className="text-xs text-muted-foreground">
                {loading ? "Loading..." : `${data.returnedLoans.length} returned loans`}
              </div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <ClipboardList className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Catalog requests</div>
              <div className="text-xs text-muted-foreground">
                No pending requests
              </div>
            </div>
          </div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader
          title="Campus inventory"
          desc={`Physical copies assigned to your campus${campusId ? ` (${campusId})` : ""}.`}
          right={
            <div className="flex items-center gap-2">
              <Badge tone="muted">
                {loading ? "Loading" : error ? "Unavailable" : "Connected"}
              </Badge>
              <Btn
                onClick={() => setRefreshKey((value) => value + 1)}
                disabled={loading}
              >
                Refresh
              </Btn>
            </div>
          }
        />

        <div className="p-6">
          {error ? (
            <p className="text-sm text-destructive">{error}</p>
          ) : loading ? (
            <p className="text-sm text-muted-foreground">
              Loading inventory records...
            </p>
          ) : data.copies.length === 0 ? (
            <p className="text-sm text-muted-foreground">
              No physical copies are registered at this campus.
            </p>
          ) : (
            <div className="space-y-3">
              {data.copies.slice(0, 5).map((copy) => (
                <div
                  key={copy.id}
                  className="flex flex-wrap items-center justify-between gap-3 border-b pb-3 last:border-0"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">
                      {copy.barcode || copy.id}
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {copy.shelf_location || "No shelf location"}
                    </p>
                  </div>
                  <Badge tone="muted">{copy.status}</Badge>
                </div>
              ))}

              <Link
                to="/librarian/inventory"
                className="inline-flex text-sm font-medium text-primary hover:underline"
              >
                Manage inventory →
              </Link>
            </div>
          )}
        </div>
      </Card>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader
            title="Current loans"
            desc="Loans issued by your campus."
            right={
              <Badge tone="muted">
                {loading ? "Loading" : `${data.activeLoans.length} active`}
              </Badge>
            }
          />

          <div className="p-6">
            {error ? (
              <p className="text-sm text-destructive">{error}</p>
            ) : loading ? (
              <p className="text-sm text-muted-foreground">
                Loading loan records...
              </p>
            ) : data.activeLoans.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                There are no active loans.
              </p>
            ) : (
              <div className="space-y-3">
                {data.activeLoans.slice(0, 5).map((loan) => (
                  <div
                    key={loan.id}
                    className="flex items-center justify-between gap-3 border-b pb-3 last:border-0"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">
                        {loan.barcode || loan.id}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        User: {loan.user_id}
                      </p>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="text-xs text-muted-foreground">
                        Due date
                      </p>
                      <p className="text-sm">{formatDate(loan.due_at)}</p>
                    </div>
                  </div>
                ))}

                <Link
                  to="/librarian/loans"
                  className="inline-flex text-sm font-medium text-primary hover:underline"
                >
                  Manage loans →
                </Link>
              </div>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Recent returns"
            desc="Books returned to your campus."
            right={
              <Badge tone="muted">
                {loading ? "Loading" : `${data.returnedLoans.length} returned`}
              </Badge>
            }
          />

          <div className="p-6">
            {error ? (
              <p className="text-sm text-destructive">{error}</p>
            ) : loading ? (
              <p className="text-sm text-muted-foreground">
                Loading return records...
              </p>
            ) : data.returnedLoans.length === 0 ? (
              <p className="text-sm text-muted-foreground">
                No returned loans were found.
              </p>
            ) : (
              <div className="space-y-3">
                {data.returnedLoans.slice(0, 5).map((loan) => (
                  <div
                    key={loan.id}
                    className="flex items-center justify-between gap-3 border-b pb-3 last:border-0"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium">
                        {loan.barcode || loan.id}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        User: {loan.user_id}
                      </p>
                    </div>
                    <div className="shrink-0 text-right">
                      <p className="text-xs text-muted-foreground">
                        Returned
                      </p>
                      <p className="text-sm">
                        {formatDate(loan.returned_at)}
                      </p>
                    </div>
                  </div>
                ))}

                <Link
                  to="/librarian/returns"
                  className="inline-flex text-sm font-medium text-primary hover:underline"
                >
                  View returns →
                </Link>
              </div>
            )}
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
