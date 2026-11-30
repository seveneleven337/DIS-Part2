import { createFileRoute } from "@tanstack/react-router";
import { BookMarked, History } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Table, td } from "@/components/ui-kit";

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

function Page() {
  return (
    <AppShell
      role="student"
      title="My loans"
      subtitle="View your active loans and borrowing history."
    >
      <Card>
        <CardHeader
          title="Active loans"
          desc="Books currently borrowed from the library network."
          right={<Badge tone="muted">Awaiting API</Badge>}
        />
        <Table head={["Title", "Copy", "Issuing campus", "Issued", "Due", "Status", ""]}>
          <tr>
            <td className={td} colSpan={7}>
              <div className="flex flex-col items-center gap-2 py-8 text-center">
                <BookMarked className="h-7 w-7 text-muted-foreground" />
                <span className="font-medium">No loan data available</span>
                <span className="text-xs text-muted-foreground">
                  Active loans will appear here when connected to the loans API.
                </span>
              </div>
            </td>
          </tr>
        </Table>
      </Card>

      <Card className="mt-6">
        <CardHeader
          title="Loan history"
          desc="Previously returned books."
          right={<Badge tone="muted">Awaiting API</Badge>}
        />
        <Table head={["Title", "Campus", "Returned", "Status"]}>
          <tr>
            <td className={td} colSpan={4}>
              <div className="flex flex-col items-center gap-2 py-8 text-center">
                <History className="h-7 w-7 text-muted-foreground" />
                <span className="font-medium">No loan history available</span>
                <span className="text-xs text-muted-foreground">
                  Returned loans will appear here when history data is available.
                </span>
              </div>
            </td>
          </tr>
        </Table>
      </Card>
    </AppShell>
  );
}
