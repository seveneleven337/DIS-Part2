import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Plus, Pencil, BookCopy, CheckCircle2, Wrench, ArrowLeftRight } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Stat, Table, td, SearchInput } from "@/components/ui-kit";

export const Route = createFileRoute("/librarian_/inventory")({
  head: () => ({ meta: [
    { title: "Local Inventory — Tech Campus · Aalto Commons" },
    { name: "description", content: "Physical copies held at Tech Campus." },
    { property: "og:title", content: "Local Inventory — Aalto Commons" },
    { property: "og:description", content: "Manage physical copies at your campus." },
  ] }),
  component: Page,
});

const copies = [
  { title: "Introduction to Algorithms", isbn: "978-0262046305", copy: "TECH-0101", status: "Available", loc: "Floor 2 · QA76.6 C67", cond: "Good" },
  { title: "Introduction to Algorithms", isbn: "978-0262046305", copy: "TECH-0102", status: "Borrowed", loc: "Floor 2 · QA76.6 C67", cond: "Good" },
  { title: "Designing Data-Intensive Applications", isbn: "978-1449373320", copy: "TECH-0412", status: "Borrowed", loc: "Floor 2 · QA76.9 D3", cond: "New" },
  { title: "Designing Data-Intensive Applications", isbn: "978-1449373320", copy: "TECH-0413", status: "Available", loc: "Floor 2 · QA76.9 D3", cond: "Good" },
  { title: "Distributed Systems", isbn: "978-9081540629", copy: "TECH-0533", status: "Available", loc: "Floor 2 · QA76.9 D5", cond: "Worn" },
  { title: "Distributed Systems", isbn: "978-9081540629", copy: "TECH-0534", status: "Overdue", loc: "Floor 2 · QA76.9 D5", cond: "Good" },
  { title: "Clean Architecture", isbn: "978-0134494166", copy: "TECH-0720", status: "In repair", loc: "Processing desk", cond: "Damaged" },
];
const tone = (s: string): "success" | "info" | "danger" | "warning" =>
  s === "Available" ? "success" : s === "Borrowed" ? "info" : s === "Overdue" ? "danger" : "warning";
const filters = ["All", "Available", "Borrowed", "Overdue", "In repair"];

function Page() {
  const [q, setQ] = useState("");
  const [f, setF] = useState("All");
  const rows = copies.filter((c) => (f === "All" || c.status === f) && `${c.title} ${c.isbn} ${c.copy}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <AppShell role="librarian" user={{ name: "Aino Mäkinen", role: "Librarian" }} campus="Tech Campus" campusLabel="Assigned campus"
      title="Local inventory" subtitle="Physical copies owned by Tech Campus. Bibliographic data comes from the global catalog."
      actions={<Btn><Plus className="h-4 w-4" />Register copy</Btn>}>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Total copies" value="4,812" icon={BookCopy} />
        <Stat label="Available" value="3,507" icon={CheckCircle2} tone="success" />
        <Stat label="On loan" value="1,268" icon={ArrowLeftRight} tone="warning" />
        <Stat label="In repair" value="37" icon={Wrench} tone="danger" />
      </div>
      <Card className="mt-6">
        <CardHeader title="Physical copies" desc={`${rows.length} copies shown`} />
        <div className="flex flex-wrap items-center gap-3 border-b p-4">
          <SearchInput placeholder="Search by title, ISBN or copy ID…" value={q} onChange={setQ} />
          <div className="flex gap-1">
            {filters.map((x) => (
              <button key={x} onClick={() => setF(x)} className={`rounded-md px-3 py-2 text-xs font-medium ${f === x ? "bg-primary text-primary-foreground" : "border bg-card hover:bg-muted"}`}>{x}</button>
            ))}
          </div>
        </div>
        <Table head={["Title", "Copy ID", "Shelf location", "Condition", "Status", ""]}>
          {rows.map((c) => (
            <tr key={c.copy} className="hover:bg-muted/40">
              <td className={td}><div className="font-medium">{c.title}</div><div className="font-mono text-xs text-muted-foreground">{c.isbn}</div></td>
              <td className={`${td} font-mono text-xs`}>{c.copy}</td>
              <td className={td}>{c.loc}</td>
              <td className={td}>{c.cond}</td>
              <td className={td}><Badge tone={tone(c.status)}>{c.status}</Badge></td>
              <td className={`${td} text-right`}><Btn variant="ghost" className="px-2 py-1"><Pencil className="h-3.5 w-3.5" />Edit</Btn></td>
            </tr>
          ))}
        </Table>
      </Card>
    </AppShell>
  );
}
