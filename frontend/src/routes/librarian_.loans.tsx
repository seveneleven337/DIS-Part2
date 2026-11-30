import { createFileRoute } from "@tanstack/react-router";
import { ArrowLeftRight, ScanLine } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Table, td } from "@/components/ui-kit";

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

const field =
  "w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20";

function Page() {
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
            desc="Enter the student and physical copy details."
            right={<Badge tone="muted">Not connected</Badge>}
          />
          <div className="space-y-4 p-5 text-sm">
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Student email or ID</span>
              <input className={field} placeholder="Student email or ID" disabled />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Copy ID</span>
              <input className={field} placeholder="Copy ID" disabled />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Loan period</span>
              <select className={field} defaultValue="" disabled>
                <option value="">Select loan period</option>
              </select>
            </label>
            <Btn className="w-full" disabled>
              <ScanLine className="h-4 w-4" />
              Issue loan
            </Btn>
            <p className="text-xs text-muted-foreground">
              Loan creation will be enabled after the frontend is connected to the loans API.
            </p>
          </div>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Current loans"
            desc="Loans issued by your campus."
            right={<Badge tone="muted">Awaiting API</Badge>}
          />
          <Table head={["Student", "Book and copy", "Issued", "Due", "Status", ""]}>
            <tr>
              <td className={td} colSpan={6}>
                <div className="flex flex-col items-center gap-2 py-8 text-center">
                  <ArrowLeftRight className="h-7 w-7 text-muted-foreground" />
                  <span className="font-medium">No loan data available</span>
                  <span className="text-xs text-muted-foreground">
                    Connect the loans API to display current loans.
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
