import { createFileRoute } from "@tanstack/react-router";
import { Send, ClipboardList } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Table, td } from "@/components/ui-kit";

export const Route = createFileRoute("/librarian_/requests")({
  head: () => ({
    meta: [
      { title: "Book Requests — Aalto Commons" },
      {
        name: "description",
        content: "Request new titles for the global catalog.",
      },
      { property: "og:title", content: "Book Requests — Aalto Commons" },
      {
        property: "og:description",
        content: "Request new catalog records.",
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
      title="Book requests"
      subtitle="Request new bibliographic records for the global catalog."
    >
      <div className="grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader
            title="New request"
            desc="Submit a request for a catalog record."
            right={<Badge tone="muted">Not connected</Badge>}
          />
          <div className="space-y-4 p-5 text-sm">
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Title</span>
              <input className={field} placeholder="Book title" disabled />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Author(s)</span>
              <input className={field} placeholder="Author name(s)" disabled />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">ISBN</span>
              <input className={field} placeholder="ISBN" disabled />
            </label>
            <label className="block">
              <span className="mb-1.5 block text-muted-foreground">Reason</span>
              <textarea rows={3} className={field} placeholder="Reason for the request" disabled />
            </label>
            <Btn className="w-full" disabled>
              <Send className="h-4 w-4" />
              Submit request
            </Btn>
            <p className="text-xs text-muted-foreground">
              Request submission will be enabled when a backend endpoint is available.
            </p>
          </div>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Submitted requests"
            desc="Requests submitted by your campus."
            right={<Badge tone="muted">Awaiting API</Badge>}
          />
          <Table head={["Title", "ISBN", "Submitted", "Status"]}>
            <tr>
              <td className={td} colSpan={4}>
                <div className="flex flex-col items-center gap-2 py-8 text-center">
                  <ClipboardList className="h-7 w-7 text-muted-foreground" />
                  <span className="font-medium">No request data available</span>
                  <span className="text-xs text-muted-foreground">
                    Request records are not connected to the backend yet.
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
