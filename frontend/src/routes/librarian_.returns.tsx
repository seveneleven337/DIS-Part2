import { createFileRoute } from "@tanstack/react-router";
import { Undo2, ScanLine, CheckCircle2, AlertTriangle, Lock } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Stat, Table, td } from "@/components/ui-kit";

export const Route = createFileRoute("/librarian_/returns")({
  head: () => ({ meta: [
    { title: "Returns — Tech Campus · Aalto Commons" },
    { name: "description", content: "Process book returns at Tech Campus." },
    { property: "og:title", content: "Returns — Aalto Commons" },
    { property: "og:description", content: "Process returns for campus loans." },
  ] }),
  component: Page,
});

const recent = [
  { student: "Juha Korhonen", title: "Introduction to Algorithms", copy: "TECH-0105", at: "Today 10:42", cond: "Good", late: 0 },
  { student: "Anna Koskinen", title: "Operating System Concepts", copy: "TECH-0288", at: "Today 09:15", cond: "Good", late: 3 },
  { student: "Emma Virtanen", title: "Computer Networks", copy: "TECH-0350", at: "Yesterday 16:20", cond: "Damaged", late: 0 },
];
const field = "w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20";

function Page() {
  return (
    <AppShell role="librarian" user={{ name: "Aino Mäkinen", role: "Librarian" }} campus="Tech Campus" campusLabel="Assigned campus"
      title="Returns" subtitle="Books must be returned to the campus that issued the loan.">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Returned today" value="46" icon={Undo2} />
        <Stat label="Returned on time" value="91%" hint="Last 30 days" icon={CheckCircle2} tone="success" />
        <Stat label="Late returns today" value="4" icon={AlertTriangle} tone="warning" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card>
          <CardHeader title="Process a return" desc="Scan the copy barcode to find its loan." />
          <div className="space-y-4 p-5 text-sm">
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Copy ID</span><input className={field} placeholder="TECH-0000" /></label>
            <label className="block"><span className="mb-1.5 block text-muted-foreground">Condition</span>
              <select className={field} defaultValue="good"><option value="good">Good</option><option value="worn">Worn</option><option value="damaged">Damaged — send to repair</option></select>
            </label>
            <Btn className="w-full"><ScanLine className="h-4 w-4" />Confirm return</Btn>
            <div className="flex items-start gap-2 rounded-md bg-warning-soft p-3 text-xs text-warning">
              <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0" />Copies from other campuses can't be checked in here. Direct the student to the issuing campus.
            </div>
          </div>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title="Recent returns" />
          <Table head={["Student", "Book", "Returned", "Condition", "Late"]}>
            {recent.map((r) => (
              <tr key={r.copy} className="hover:bg-muted/40">
                <td className={`${td} font-medium`}>{r.student}</td>
                <td className={td}><div>{r.title}</div><div className="font-mono text-xs text-muted-foreground">{r.copy}</div></td>
                <td className={`${td} text-muted-foreground`}>{r.at}</td>
                <td className={td}><Badge tone={r.cond === "Damaged" ? "danger" : "success"}>{r.cond}</Badge></td>
                <td className={td}>{r.late ? <Badge tone="warning">{r.late} days</Badge> : <span className="text-xs text-muted-foreground">On time</span>}</td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </AppShell>
  );
}
