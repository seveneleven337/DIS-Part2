import { createFileRoute } from "@tanstack/react-router";
import { ShieldCheck, Check, Minus } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Table, td } from "@/components/ui-kit";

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

const permissions = [
  {
    key: "users:read",
    label: "View users",
    description: "Read user accounts and perform staff user lookups.",
  },
  {
    key: "users:manage",
    label: "Manage users",
    description: "Create and update user accounts.",
  },
  {
    key: "catalogue:read",
    label: "View catalogue",
    description: "Search and read bibliographic records.",
  },
  {
    key: "catalogue:manage",
    label: "Manage catalogue",
    description: "Create, update, and delete catalogue records.",
  },
  {
    key: "inventory:read",
    label: "View inventory",
    description: "Read physical copy and availability information.",
  },
  {
    key: "inventory:manage",
    label: "Manage inventory",
    description: "Create and update physical copies.",
  },
  {
    key: "inventory:transfer",
    label: "Transfer inventory",
    description: "Transfer physical copies between campuses.",
  },
  {
    key: "loans:read",
    label: "View loans",
    description: "Read loan information.",
  },
  {
    key: "loans:manage",
    label: "Manage loans",
    description: "Create and process loans and returns as staff.",
  },
  {
    key: "loans:borrow",
    label: "Borrow books",
    description: "Borrow an available copy as a student.",
  },
  {
    key: "internal:sync",
    label: "Internal synchronisation",
    description: "Access internal service-to-service synchronisation.",
  },
] as const;

const rolePermissions: Record<string, readonly string[]> = {
  Administrator: permissions.map((permission) => permission.key),
  Librarian: [
    "users:read",
    "catalogue:read",
    "catalogue:manage",
    "inventory:read",
    "inventory:manage",
    "loans:read",
    "loans:manage",
  ],
  Student: ["catalogue:read", "inventory:read", "loans:read", "loans:borrow"],
  "System service": ["internal:sync"],
};

const roleDescriptions = [
  {
    name: "Student",
    description: "Search the catalogue, view availability, and borrow books.",
    tone: "info" as const,
  },
  {
    name: "Librarian",
    description: "Manage catalogue records, inventory, and loans with staff access.",
    tone: "success" as const,
  },
  {
    name: "Administrator",
    description: "Manage users and access all system permissions across the network.",
    tone: "warning" as const,
  },
  {
    name: "System service",
    description: "Internal service identity used for system-to-system synchronisation.",
    tone: "muted" as const,
  },
];

function Page() {
  return (
    <AppShell
      role="admin"
      title="Roles & permissions"
      subtitle="Review the permissions enforced by the backend."
    >
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {roleDescriptions.map((role) => (
          <Card key={role.name} className="p-5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-muted-foreground" />
                <span className="font-medium">{role.name}</span>
              </div>
              <Badge tone={role.tone}>Role</Badge>
            </div>
            <p className="mt-3 text-sm text-muted-foreground">{role.description}</p>
            <div className="mt-4 text-xs text-muted-foreground">
              {rolePermissions[role.name].length} granted permissions
            </div>
          </Card>
        ))}
      </div>

      <Card className="mt-6">
        <CardHeader
          title="Permission matrix"
          desc="A check indicates that the backend grants the permission to that role."
          right={<Badge tone="success">Backend rules</Badge>}
        />

        <Table head={["Permission", "Student", "Librarian", "Administrator", "Service"]}>
          {permissions.map((permission) => (
            <tr key={permission.key}>
              <td className={td}>
                <div className="font-medium">{permission.label}</div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {permission.key} · {permission.description}
                </div>
              </td>
              {["Student", "Librarian", "Administrator", "System service"].map((roleName) => {
                const granted = rolePermissions[roleName].includes(permission.key);

                return (
                  <td key={roleName} className={td}>
                    <div className="flex justify-center">
                      {granted ? (
                        <Check className="h-4 w-4 text-success" aria-label="Granted" />
                      ) : (
                        <Minus className="h-4 w-4 text-muted-foreground" aria-label="Not granted" />
                      )}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </Table>
      </Card>

      <div className="mt-4 rounded-lg border bg-muted/30 p-4 text-sm text-muted-foreground">
        Permissions are defined and enforced by the backend. This page is read-only; changing a
        user's role is available from User Management. The system service role is reserved for
        internal services and is not a regular user account.
      </div>
    </AppShell>
  );
}
