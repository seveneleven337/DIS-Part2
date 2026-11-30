import { createFileRoute } from "@tanstack/react-router";
import { Undo2, ScanLine, Lock } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Table, td } from "@/components/ui-kit";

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

const field =
  "w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20";

function Page() {
  return (
    <AppShell
      role="librarian"
      title="Returns"
      subtitle="Process returns for loans issued by your assigned campus."
    >
      <div className="grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader
            title="Process a return"
            desc="Find the loan using its physical copy ID."
            right={<Badge tone="muted">Not connected</Badge>}
          />
          <div className="space-y-4 p-5 text-sm">
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Copy ID</span>
              <input className={field} placeholder="Enter copy ID" disabled />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Condition</span>
              <select className={field} defaultValue="" disabled>
                <option value="">Select condition</option>
              </select>
            </label>
            <Btn className="w-full" disabled>
              <ScanLine className="h-4 w-4" />
              Confirm return
            </Btn>
            <div className="flex items-start gap-2 rounded-md bg-warning-soft p-3 text-xs text-warning">
              <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              Returns must be processed by the campus that issued the loan.
            </div>
          </div>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Recent returns"
            desc="Books returned to your campus."
            right={<Badge tone="muted">Awaiting API</Badge>}
          />
          <Table head={["Student", "Book and copy", "Returned", "Condition", "Late"]}>
            <tr>
              <td className={td} colSpan={5}>
                <div className="flex flex-col items-center gap-2 py-8 text-center">
                  <Undo2 className="h-7 w-7 text-muted-foreground" />
                  <span className="font-medium">No return data available</span>
                  <span className="text-xs text-muted-foreground">
                    Connect the returns API to display recent returns.
                  </span>
                </div>
              </td>
            </tr>
          </Table>
        </Card>
      </div>
    </AppShell>
  );
}
