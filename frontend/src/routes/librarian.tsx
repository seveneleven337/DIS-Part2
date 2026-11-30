import { createFileRoute } from "@tanstack/react-router";
import { BookCopy, ArrowLeftRight, ClipboardList, RotateCcw } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn } from "@/components/ui-kit";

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
  return (
    <AppShell
      role="librarian"
      title="Library dashboard"
      subtitle="Manage physical copies and loans belonging to your assigned campus."
      actions={
        <Btn disabled>
          <BookCopy className="h-4 w-4" />
          Register copy
        </Btn>
      }
    >
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-5">
          <div className="flex items-center gap-3">
            <BookCopy className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Inventory</div>
              <div className="text-xs text-muted-foreground">Data not connected</div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <ArrowLeftRight className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Loans</div>
              <div className="text-xs text-muted-foreground">Data not connected</div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <RotateCcw className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Returns</div>
              <div className="text-xs text-muted-foreground">Data not connected</div>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center gap-3">
            <ClipboardList className="h-5 w-5 text-muted-foreground" />
            <div>
              <div className="text-sm font-medium">Catalog requests</div>
              <div className="text-xs text-muted-foreground">Data not connected</div>
            </div>
          </div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader
          title="Campus inventory"
          desc="Physical copies assigned to your campus."
          right={<Badge tone="muted">Awaiting API</Badge>}
        />
        <div className="p-6 text-sm text-muted-foreground">
          Inventory records will appear here when the frontend is connected to the inventory API.
        </div>
      </Card>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card>
          <CardHeader
            title="Current loans"
            desc="Loans issued by your campus."
            right={<Badge tone="muted">Awaiting API</Badge>}
          />
          <div className="p-6 text-sm text-muted-foreground">
            Loan records are not connected yet.
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Recent returns"
            desc="Books returned to your campus."
            right={<Badge tone="muted">Awaiting API</Badge>}
          />
          <div className="p-6 text-sm text-muted-foreground">
            Return records are not connected yet.
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
