import { createFileRoute } from "@tanstack/react-router";
import { Building2, Plus } from "lucide-react";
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
      { property: "og:description", content: "Manage campus libraries." },
    ],
  }),
  component: Page,
});

function Page() {
  return (
    <AppShell
      role="admin"
      title="Campuses"
      subtitle="Manage the campus libraries participating in the distributed system."
      actions={
        <Btn>
          <Plus className="h-4 w-4" />
          Register campus
        </Btn>
      }
    >
      <Card>
        <CardHeader
          title="Registered campuses"
          desc="Campus information and operational status."
          right={<Badge tone="muted">Not connected</Badge>}
        />
        <div className="flex flex-col items-center gap-3 p-10 text-center">
          <Building2 className="h-8 w-8 text-muted-foreground" />
          <div className="font-medium">No campus records available</div>
          <p className="max-w-lg text-sm text-muted-foreground">
            The system uses campus identifiers A, B, and C. Campus details have not yet been
            connected to this page.
          </p>
        </div>
      </Card>
    </AppShell>
  );
}
