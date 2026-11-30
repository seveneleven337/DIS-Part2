import { createFileRoute } from "@tanstack/react-router";
import { Send } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Table, td } from "@/components/ui-kit";

export const Route = createFileRoute("/librarian_/requests")({
  head: () => ({ meta: [
    { title: "Book Requests — Tech Campus · Aalto Commons" },
    { name: "description", content: "Request new titles for the global catalog." },
    { property: "og:title", content: "Book Requests — Aalto Commons" },
    { property: "og:description", content: "Request new catalog records." },
  ] }),
  component: Page,
});

const reqs = [
  { title: "Deep Learning", author: "Goodfellow, Bengio, Courville", isbn: "978-0262035613", date: "Nov 27, 2026", status: "Pending" },
  { title: "Clean Architecture", author: "Robert C. Martin", isbn: "978-0134494166", date: "Nov 10, 2026", status: "Approved" },
  { title: "Pattern Recognition and Machine Learning", author: "Christopher Bishop", isbn: "978-0387310732", date: "Oct 30, 2026", status: "Approved" },
  { title: "Untitled lecture notes", author: "—", isbn: "—", date: "Oct 18, 2026", status: "Rejected" },
];
const field = "w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20";

function Page() {
  return (
    <AppShell role="librarian" user={{ name: "Aino Mäkinen", role: "Librarian" }} campus="Tech Campus" campusLabel="Assigned campus"
      title="Book requests" subtitle="Ask administrators to add a title to the global catalog before registering copies.">
      <div className="grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader title="New request" desc="Reviewed by the system administrators." />
          <div className="space-y-4 p-5 text-sm">
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Title</span><input className={field} /></label>
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Author(s)</span><input className={field} /></label>
            <label className="block"><span className="mb-1.5 block text-muted-foreground">ISBN</span><input className={field} placeholder="978-…" /></label>
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Reason</span><textarea rows={3} className={field} placeholder="Course reading list, demand from students…" /></label>
            <Btn className="w-full"><Send className="h-4 w-4" />Submit request</Btn>
          </div>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title="Requests from Tech Campus" right={<Badge tone="warning">1 pending</Badge>} />
          <Table head={["Title", "ISBN", "Submitted", "Status"]}>
            {reqs.map((r) => (
              <tr key={r.title} className="hover:bg-muted/40">
                <td className={td}><div className="font-medium">{r.title}</div><div className="text-xs text-muted-foreground">{r.author}</div></td>
                <td className={`${td} font-mono text-xs`}>{r.isbn}</td>
                <td className={`${td} text-muted-foreground`}>{r.date}</td>
                <td className={td}><Badge tone={r.status === "Approved" ? "success" : r.status === "Rejected" ? "danger" : "warning"}>{r.status}</Badge></td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </AppShell>
  );
}
