import { useCallback, useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { Building2, RefreshCw, Server, AlertCircle } from "lucide-react";

import { ApiError } from "@/lib/api/client";
import { getCampusInfo, type CampusInfo } from "@/lib/api/campus";
import type { CampusId } from "@/lib/api/auth";
import { AppShell, Card, CardHeader, Badge, Btn } from "@/components/ui-kit";

export const Route = createFileRoute("/admin_/campuses")({
  head: () => ({
    meta: [
      { title: "Campuses — Aalto Commons" },
      {
        name: "description",
        content: "Campus libraries registered in the network.",
      },
      { property: "og:title", content: "Campuses — Aalto Commons" },
      { property: "og:description", content: "Campus library services." },
    ],
  }),
  component: Page,
});

const campusIds: CampusId[] = ["A", "B", "C"];

interface CampusResult {
  campusId: CampusId;
  info: CampusInfo | null;
  error: string | null;
}

function getErrorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Could not connect to this campus.";
}

function Page() {
  const [campuses, setCampuses] = useState<CampusResult[]>(
    campusIds.map((campusId) => ({
      campusId,
      info: null,
      error: null,
    })),
  );
  const [loading, setLoading] = useState(true);

  const loadCampuses = useCallback(async () => {
    setLoading(true);

    const results = await Promise.all(
      campusIds.map(async (campusId): Promise<CampusResult> => {
        try {
          const info = await getCampusInfo(campusId);
          return { campusId, info, error: null };
        } catch (error) {
          return {
            campusId,
            info: null,
            error: getErrorMessage(error),
          };
        }
      }),
    );

    setCampuses(results);
    setLoading(false);
  }, []);

  useEffect(() => {
    void loadCampuses();
  }, [loadCampuses]);

  const connectedCount = campuses.filter((campus) => campus.info !== null).length;

  return (
    <AppShell
      role="admin"
      title="Campuses"
      subtitle="Connection overview for the three campus library services."
      actions={
        <Btn type="button" variant="outline" disabled={loading} onClick={() => void loadCampuses()}>
          <RefreshCw className="h-4 w-4" />
          Refresh
        </Btn>
      }
    >
      <div className="grid gap-4 sm:grid-cols-3">
        {campuses.map((campus) => (
          <Card key={campus.campusId} className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-sm text-muted-foreground">Campus {campus.campusId}</span>
              <Badge tone={campus.info ? "success" : loading ? "muted" : "danger"}>
                {campus.info ? "Connected" : loading ? "Checking" : "Unavailable"}
              </Badge>
            </div>
            <div className="mt-3 flex items-center gap-3">
              <Building2 className="h-6 w-6 text-muted-foreground" />
              <div className="text-xl font-semibold">
                {campus.info?.campus_id
                  ? `Campus ${campus.info.campus_id}`
                  : `Campus ${campus.campusId}`}
              </div>
            </div>
            <div className="mt-4 border-t pt-3">
              <div className="text-xs text-muted-foreground">Service</div>
              <div className="mt-1 break-all text-sm font-medium">
                {campus.info?.service ?? (loading ? "Checking service…" : "—")}
              </div>
            </div>
            {campus.error && (
              <div className="mt-3 flex items-start gap-2 text-xs text-destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{campus.error}</span>
              </div>
            )}
          </Card>
        ))}
      </div>

      <Card className="mt-6">
        <CardHeader
          title="Campus service status"
          desc="Connectivity information returned by each campus API instance."
          right={
            <Badge tone={loading ? "muted" : connectedCount === 3 ? "success" : "warning"}>
              {loading ? "Checking" : `${connectedCount} of 3 connected`}
            </Badge>
          }
        />
        <div className="p-5">
          {loading ? (
            <div className="flex items-center gap-3 text-sm text-muted-foreground">
              <RefreshCw className="h-4 w-4 animate-spin" />
              Checking campus services…
            </div>
          ) : (
            <div className="space-y-3">
              {campuses.map((campus) => (
                <div
                  key={campus.campusId}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-md border p-3"
                >
                  <div className="flex items-center gap-3">
                    <Server className="h-4 w-4 text-muted-foreground" />
                    <div>
                      <div className="text-sm font-medium">Campus {campus.campusId}</div>
                      <div className="text-xs text-muted-foreground">
                        {campus.info?.service ?? "Service information unavailable"}
                      </div>
                    </div>
                  </div>
                  <Badge tone={campus.info ? "success" : "danger"}>
                    {campus.info ? "Reachable" : "Unreachable"}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>

      <div className="mt-4 rounded-lg border bg-muted/30 p-4 text-sm text-muted-foreground">
        This page displays the information exposed by the campus info endpoints. Campus
        registration, deletion, and configuration management are not available through the current
        backend API.
      </div>
    </AppShell>
  );
}
