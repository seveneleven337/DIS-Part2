import { createFileRoute } from "@tanstack/react-router";
import { BookMarked, AlertTriangle, Clock, History, MapPin, RefreshCw } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Stat, Table, td } from "@/components/ui-kit";

export const Route = createFileRoute("/student_/loans")({
  head: () => ({ meta: [
    { title: "My Loans — Aalto Commons" },
    { name: "description", content: "Your active loans, due dates and borrowing history." },
    { property: "og:title", content: "My Loans — Aalto Commons" },
    { property: "og:description", content: "Track active loans and history across campuses." },
  ] }),
  component: Page,
});

const active = [
  { title: "Designing Data-Intensive Applications", copy: "TECH-0412", campus: "Tech Campus", issued: "Oct 31, 2026", due: "Nov 14, 2026", status: "Active" },
  { title: "Principles of Economics", copy: "NOR-1187", campus: "North Campus", issued: "Oct 26, 2026", due: "Nov 9, 2026", status: "Due soon" },
  { title: "Distributed Systems", copy: "CEN-0093", campus: "Central Campus", issued: "Oct 19, 2026", due: "Nov 2, 2026", status: "Overdue" },
];
const history = [
  { title: "Introduction to Algorithms", campus: "North Campus", returned: "Oct 12, 2026", late: false },
  { title: "Gray's Anatomy for Students", campus: "Medical Campus", returned: "Sep 28, 2026", late: true },
  { title: "The Structure of Scientific Revolutions", campus: "Central Campus", returned: "Sep 3, 2026", late: false },
];

function Page() {
  return (
    <AppShell role="student" user={{ name: "Emma Virtanen", role: "Student" }} campus="North Campus"
      title="My loans" subtitle="Return each book to the campus where it was issued.">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Active loans" value="3" hint="Limit: 10 books" icon={BookMarked} />
        <Stat label="Due this week" value="1" hint="Principles of Economics" icon={Clock} tone="warning" />
        <Stat label="Overdue" value="1" hint="Fine: €2.40" icon={AlertTriangle} tone="danger" />
        <Stat label="Borrowed this year" value="17" hint="Since Jan 2026" icon={History} tone="success" />
      </div>
      <Card className="mt-6">
        <CardHeader title="Active loans" desc="Renewals are possible if no one has reserved the book." />
        <Table head={["Title", "Copy", "Issuing campus", "Issued", "Due", "Status", ""]}>
          {active.map((l) => (
            <tr key={l.copy} className="hover:bg-muted/40">
              <td className={`${td} font-medium`}>{l.title}</td>
              <td className={`${td} font-mono text-xs`}>{l.copy}</td>
              <td className={td}><span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3 text-muted-foreground" />{l.campus}</span></td>
              <td className={`${td} text-muted-foreground`}>{l.issued}</td>
              <td className={`${td} font-medium`}>{l.due}</td>
              <td className={td}><Badge tone={l.status === "Overdue" ? "danger" : l.status === "Due soon" ? "warning" : "success"}>{l.status}</Badge></td>
              <td className={`${td} text-right`}><Btn variant="ghost" className="px-2 py-1" disabled={l.status === "Overdue"}><RefreshCw className="h-3.5 w-3.5" />Renew</Btn></td>
            </tr>
          ))}
        </Table>
      </Card>
      <Card className="mt-6">
        <CardHeader title="Loan history" desc="Recently returned books." />
        <Table head={["Title", "Campus", "Returned", "Status"]}>
          {history.map((h) => (
            <tr key={h.title} className="hover:bg-muted/40">
              <td className={`${td} font-medium`}>{h.title}</td>
              <td className={td}>{h.campus}</td>
              <td className={`${td} text-muted-foreground`}>{h.returned}</td>
              <td className={td}><Badge tone={h.late ? "warning" : "muted"}>{h.late ? "Returned late" : "Returned"}</Badge></td>
            </tr>
          ))}
        </Table>
      </Card>
    </AppShell>
  );
}
