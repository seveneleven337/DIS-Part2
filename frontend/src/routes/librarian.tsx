import { createFileRoute } from "@tanstack/react-router";
import { BookCopy, CheckCircle2, ArrowLeftRight, AlertTriangle, Plus, Pencil, ScanLine, Lock } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Stat, Table, td, SearchInput } from "@/components/ui-kit";

export const Route = createFileRoute("/librarian")({
  head: () => ({
    meta: [
      { title: "Librarian Dashboard — Tech Campus · Aalto Commons" },
      { name: "description", content: "Manage local inventory, loans, and returns for your campus." },
      { property: "og:title", content: "Librarian Dashboard — Aalto Commons" },
      { property: "og:description", content: "Campus inventory, loans and returns in one place." },
    ],
  }),
  component: Librarian,
});

const inventory = [
  { title: "Introduction to Algorithms", copy: "TECH-0101", status: "Available", loc: "Floor 2 · QA76.6 C67" },
  { title: "Introduction to Algorithms", copy: "TECH-0102", status: "Borrowed", loc: "On loan — J. Korhonen" },
  { title: "Designing Data-Intensive Applications", copy: "TECH-0412", status: "Borrowed", loc: "On loan — E. Virtanen" },
  { title: "Distributed Systems", copy: "TECH-0533", status: "Available", loc: "Floor 2 · QA76.9 D5" },
  { title: "Distributed Systems", copy: "TECH-0534", status: "Overdue", loc: "On loan — M. Laine" },
  { title: "Clean Architecture", copy: "TECH-0720", status: "In repair", loc: "Processing desk" },
];
const tone = (s: string): "success" | "info" | "danger" | "warning" =>
  s === "Available" ? "success" : s === "Borrowed" ? "info" : s === "Overdue" ? "danger" : "warning";

function Librarian() {
  return (
    <AppShell role="librarian" user={{ name: "Aino Mäkinen", role: "Librarian" }} campus="Tech Campus" campusLabel="Assigned campus"
      title="Tech Campus Library" subtitle="You can manage physical copies and loans belonging to Tech Campus only."
      actions={<><Btn variant="outline"><ArrowLeftRight className="h-4 w-4" />New loan</Btn><Btn><Plus className="h-4 w-4" />Register copy</Btn></>}>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Total physical copies" value="4,812" hint="+24 this month" icon={BookCopy} />
        <Stat label="Available copies" value="3,507" hint="72.9% of inventory" icon={CheckCircle2} tone="success" />
        <Stat label="Currently borrowed" value="1,268" hint="Issued at Tech Campus" icon={ArrowLeftRight} tone="warning" />
        <Stat label="Overdue loans" value="37" hint="12 over 14 days" icon={AlertTriangle} tone="danger" />
      </div>
      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Local inventory" desc="Physical copies owned by Tech Campus. Bibliographic data comes from the global catalog." right={<Badge tone="info"><Lock className="h-3 w-3" />Tech Campus scope</Badge>} />
          <div className="border-b p-4"><SearchInput placeholder="Search copies by title or copy ID…" /></div>
          <Table head={["Title", "Copy ID", "Status", "Location", ""]}>
            {inventory.map((r) => (
              <tr key={r.copy} className="hover:bg-muted/40">
                <td className={`${td} font-medium`}>{r.title}</td>
                <td className={`${td} font-mono text-xs`}>{r.copy}</td>
                <td className={td}><Badge tone={tone(r.status)}>{r.status}</Badge></td>
                <td className={`${td} text-muted-foreground`}>{r.loc}</td>
                <td className={`${td} text-right`}>
                  <Btn variant="ghost" className="px-2 py-1"><Pencil className="h-3.5 w-3.5" />Edit</Btn>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
        <div className="space-y-6">
          <Card>
            <CardHeader title="Process a return" desc="Scan or enter a Tech Campus copy ID." />
            <div className="space-y-3 p-5">
              <div className="flex gap-2">
                <input defaultValue="TECH-0534" className="flex-1 rounded-md border bg-card px-3 py-2 font-mono text-sm outline-none focus:border-ring" />
                <Btn variant="outline" aria-label="Scan"><ScanLine className="h-4 w-4" /></Btn>
              </div>
              <div className="rounded-md border bg-muted/50 p-3 text-sm">
                <div className="font-medium">Distributed Systems</div>
                <div className="mt-1 text-xs text-muted-foreground">Borrower: Mikko Laine · Due Oct 28, 2026</div>
                <div className="mt-2"><Badge tone="danger">10 days overdue · €5.00 fee</Badge></div>
              </div>
              <Btn className="w-full">Confirm return</Btn>
            </div>
          </Card>
          <Card>
            <CardHeader title="Today's returns" />
            <ul className="divide-y text-sm">
              {[["TECH-0233", "Operating System Concepts", "09:12"], ["TECH-0871", "Linear Algebra Done Right", "10:41"], ["TECH-0102", "Introduction to Algorithms", "11:05"]].map(([id, t, time]) => (
                <li key={id} className="flex items-center justify-between px-5 py-3">
                  <div><div>{t}</div><div className="font-mono text-xs text-muted-foreground">{id}</div></div>
                  <span className="text-xs text-muted-foreground">{time}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
