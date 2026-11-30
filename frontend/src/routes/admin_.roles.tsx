import { createFileRoute } from "@tanstack/react-router";
import { ShieldCheck } from "lucide-react";
import { AppShell, Card, CardHeader, Badge } from "@/components/ui-kit";

export const Route = createFileRoute("/admin_/roles")({
  head: () => ({
    meta: [
      { title: "Roles & Permissions — Aalto Commons" },
      {
        name: "description",
        content: "Review roles and permissions in the library network.",
      },
      { property: "og:title", content: "Roles & Permissions — Aalto Commons" },
      {
        property: "og:description",
        content: "Role-based access for the library network.",
      },
    ],
  }),
  component: Page,
});

const roles = [
  {
    name: "Student",
    description: "Search the catalog and borrow books.",
  },
  {
    name: "Librarian",
    description: "Manage catalog records, inventory, and loans within the assigned campus.",
  },
  {
    name: "Administrator",
    description: "Manage users and system-wide resources across the library network.",
  },
];

function Page() {
  return (
    <AppShell
      role="admin"
      title="Roles & permissions"
      subtitle="Access is controlled by backend roles and permissions."
    >
      <div className="grid gap-4 md:grid-cols-3">
        {roles.map((role) => (
          <Card key={role.name} className="p-5">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-muted-foreground" />
              <span className="font-medium">{role.name}</span>
            </div>
            <p className="mt-3 text-sm text-muted-foreground">{role.description}</p>
          </Card>
        ))}
      </div>

      <Card className="mt-6">
        <CardHeader
          title="Permission matrix"
          desc="The backend remains the source of truth for authorization."
          right={<Badge tone="muted">Not connected</Badge>}
        />
        <div className="p-6 text-sm text-muted-foreground">
          The permission matrix is not connected to a backend endpoint. Permissions should not be
          edited or inferred from frontend data.
        </div>
      </Card>
    </AppShell>
  );
}
