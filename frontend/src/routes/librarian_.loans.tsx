import { createFileRoute } from "@tanstack/react-router";
import { ArrowLeftRight, ScanLine, AlertTriangle, Clock, Mail } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Stat, Table, td } from "@/components/ui-kit";

export const Route = createFileRoute("/librarian_/loans")({
  head: () => ({ meta: [
    { title: "Loans — Tech Campus · Aalto Commons" },
    { name: "description", content: "Issue and track loans at Tech Campus." },
    { property: "og:title", content: "Loans — Aalto Commons" },
    { property: "og:description", content: "Issue and track campus loans." },
  ] }),
  component: Page,
});

const loans = [
  { student: "Emma Virtanen", title: "Designing Data-Intensive Applications", copy: "TECH-0412", issued: "Oct 31, 2026", due: "Nov 14, 2026", status: "Active" },
  { student: "Juha Korhonen", title: "Introduction to Algorithms", copy: "TECH-0102", issued: "Oct 28, 2026", due: "Nov 11, 2026", status: "Active" },
  { student: "Mikko Laine", title: "Distributed Systems", copy: "TECH-0534", issued: "Oct 12, 2026", due: "Oct 26, 2026", status: "Overdue" },
  { student: "Petra Salo", title: "Clean Code", copy: "TECH-0811", issued: "Oct 25, 2026", due: "Nov 8, 2026", status: "Due soon" },
];
const field = "w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20";

function Page() {
  return (
    <AppShell role="librarian" user={{ name: "Aino Mäkinen", role: "Librarian" }} campus="Tech Campus" campusLabel="Assigned campus"
      title="Loans" subtitle="Only copies owned by Tech Campus can be issued here.">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Active loans" value="1,268" icon={ArrowLeftRight} />
        <Stat label="Due in 3 days" value="84" icon={Clock} tone="warning" />
        <Stat label="Overdue" value="37" icon={AlertTriangle} tone="danger" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader title="Issue new loan" desc="Scan the student card and the copy barcode." />
          <div className="space-y-4 p-5 text-sm">
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Student card or email</span><input className={field} placeholder="LC-204817" /></label>
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Copy ID</span><input className={field} placeholder="TECH-0000" /></label>
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Loan period</span>
              <select className={field} defaultValue="14"><option value="7">7 days</option><option value="14">14 days</option><option value="28">28 days</option></select>
            </label>
            <Btn className="w-full"><ScanLine className="h-4 w-4" />Issue loan</Btn>
          </div>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title="Current loans" desc="Loans issued at Tech Campus." />
          <Table head={["Student", "Book", "Issued", "Due", "Status", ""]}>
            {loans.map((l) => (
              <tr key={l.copy} className="hover:bg-muted/40">
                <td className={`${td} font-medium`}>{l.student}</td>
                <td className={td}><div>{l.title}</div><div className="font-mono text-xs text-muted-foreground">{l.copy}</div></td>
                <td className={`${td} text-muted-foreground`}>{l.issued}</td>
                <td className={td}>{l.due}</td>
                <td className={td}><Badge tone={l.status === "Overdue" ? "danger" : l.status === "Due soon" ? "warning" : "success"}>{l.status}</Badge></td>
                <td className={`${td} text-right`}><Btn variant="ghost" className="px-2 py-1" aria-label="Send reminder"><Mail className="h-3.5 w-3.5" /></Btn></td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </AppShell>
  );
}
