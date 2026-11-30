import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  Activity,
  Building2,
  Library,
  Users,
  UserPlus,
  ChevronLeft,
  ChevronRight,
  RefreshCw,
} from "lucide-react";

import { ApiError } from "@/lib/api/client";
import { getAdminAudit, type AuditEntry, type AuditPage } from "@/lib/api/admin";
import { AppShell, Card, CardHeader, Badge, Btn } from "@/components/ui-kit";

export const Route = createFileRoute("/admin")({
  head: () => ({
    meta: [
      { title: "System Administration — Aalto Commons" },
      {
        name: "description",
        content: "Manage users, roles, campuses, and system activity.",
      },
      { property: "og:title", content: "System Administration — Aalto Commons" },
      {
        property: "og:description",
        content: "Central administration and system activity.",
      },
    ],
  }),
  component: Admin,
});

function formatDate(value: string): string {
  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function formatDetails(details: Record<string, unknown> | null): string {
  if (!details || Object.keys(details).length === 0) {
    return "No additional details";
  }

  return Object.entries(details)
    .map(([key, value]) => {
      const formattedValue =
        typeof value === "string" ? value : JSON.stringify(value);
      return `${key}: ${formattedValue}`;
    })
    .join(" · ");
}

function AuditEvent({ entry }: { entry: AuditEntry }) {
  return (
    <div className="flex flex-col gap-2 border-b py-4 last:border-b-0">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-medium">{entry.action.replaceAll("_", " ")}</div>
        <Badge tone="info">{formatDate(entry.at)}</Badge>
      </div>

      <div className="grid gap-1 text-xs text-muted-foreground sm:grid-cols-2">
        <div className="break-all">
          <span className="font-medium">Actor: </span>
          {entry.actor_id}
        </div>
        <div className="break-all">
          <span className="font-medium">Target user: </span>
          {entry.target_user_id ?? "Not specified"}
        </div>
      </div>

      <p className="break-words text-sm text-muted-foreground">
        {formatDetails(entry.details)}
      </p>
    </div>
  );
}

function Admin() {
  const [audit, setAudit] = useState<AuditPage | null>(null);
  const [page, setPage] = useState(1);
  const [userIdFilter, setUserIdFilter] = useState("");
  const [submittedUserId, setSubmittedUserId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadAudit(
    requestedPage: number,
    requestedUserId: string,
  ) {
    setLoading(true);
    setError(null);

    try {
      const result = await getAdminAudit({
        page: requestedPage,
        page_size: 10,
        user_id: requestedUserId || undefined,
      });

      setAudit(result);
      setPage(requestedPage);
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : "Could not load system activity.",
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAudit(1, "");
  }, []);

  function handleFilter(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalizedId = userIdFilter.trim();
    setSubmittedUserId(normalizedId);
    void loadAudit(1, normalizedId);
  }

  function clearFilter() {
    setUserIdFilter("");
    setSubmittedUserId("");
    void loadAudit(1, "");
  }

  return (
    <AppShell
      role="admin"
      title="System overview"
      subtitle="Central administration for the distributed library system."
      actions={
        <Link to="/admin/users">
          <Btn>
            <UserPlus className="h-4 w-4" />
            Create user
          </Btn>
        </Link>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-5">
          <div className="flex items-center gap-3">
            <Users className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">User management</div>
              <div className="text-xs text-muted-foreground">
                <Link to="/admin/users" className="underline underline-offset-4">
                  Create accounts
                </Link>
                {" · Listing unavailable"}
              </div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <Building2 className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Campus management</div>
              <div className="text-xs text-muted-foreground">
                Campus listing unavailable
              </div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <Library className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Global catalog</div>
              <div className="text-xs text-muted-foreground">
                Catalogue API available separately
              </div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <Activity className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">System activity</div>
              <div className="text-xs text-muted-foreground">
                {audit ? `${audit.total} audit events` : "Audit log"}
              </div>
            </div>
          </div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader
          title="System activity"
          desc="Administrative actions recorded by the backend."
          right={
            <Btn
              type="button"
              variant="outline"
              disabled={loading}
              onClick={() => void loadAudit(page, submittedUserId)}
            >
              <RefreshCw className="h-4 w-4" />
              Refresh
            </Btn>
          }
        />

        <div className="border-b p-5">
          <form
            onSubmit={handleFilter}
            className="flex flex-col gap-2 sm:flex-row"
          >
            <input
              value={userIdFilter}
              onChange={(event) => setUserIdFilter(event.target.value)}
              placeholder="Filter by target user ID"
              aria-label="Filter audit events by target user ID"
              className="min-w-0 flex-1 rounded-md border bg-card px-3 py-2 text-sm outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
            />
            <Btn type="submit" disabled={loading}>
              Filter
            </Btn>
            {submittedUserId && (
              <Btn
                type="button"
                variant="outline"
                disabled={loading}
                onClick={clearFilter}
              >
                Clear
              </Btn>
            )}
          </form>
        </div>

        <div className="px-5">
          {loading && (
            <div className="py-10 text-center text-sm text-muted-foreground">
              Loading audit events…
            </div>
          )}

          {!loading && error && (
            <div className="py-8 text-center">
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
              <Btn
                type="button"
                variant="outline"
                className="mt-3"
                onClick={() => void loadAudit(page, submittedUserId)}
              >
                Try again
              </Btn>
            </div>
          )}

          {!loading && !error && audit?.items.length === 0 && (
            <div className="py-10 text-center text-sm text-muted-foreground">
              No audit events found.
            </div>
          )}

          {!loading &&
            !error &&
            audit?.items.map((entry) => (
              <AuditEvent key={entry.id} entry={entry} />
            ))}
        </div>

        {audit && !loading && !error && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t p-5">
            <span className="text-sm text-muted-foreground">
              {audit.total} events · Page {audit.page} of {Math.max(audit.pages, 1)}
            </span>

            <div className="flex gap-2">
              <Btn
                type="button"
                variant="outline"
                disabled={page <= 1 || loading}
                onClick={() => void loadAudit(page - 1, submittedUserId)}
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </Btn>
              <Btn
                type="button"
                variant="outline"
                disabled={page >= audit.pages || loading}
                onClick={() => void loadAudit(page + 1, submittedUserId)}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Btn>
            </div>
          </div>
        )}
      </Card>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader
            title="User management"
            desc="Create accounts and assign roles across the library network."
            right={<Badge tone="muted">Partial API support</Badge>}
          />
          <div className="p-6 text-sm text-muted-foreground">
            <p>
              User creation and updates are supported. The backend does not
              currently expose an endpoint to retrieve the complete user list.
            </p>
            <Link
              to="/admin/users"
              className="mt-3 inline-block font-medium text-foreground underline underline-offset-4"
            >
              Open user management
            </Link>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Campus management"
            desc="Manage the three library campuses."
            right={<Badge tone="muted">Not connected</Badge>}
          />
          <div className="p-6 text-sm text-muted-foreground">
            Campus listing and management endpoints are not currently available
            to the frontend.
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
