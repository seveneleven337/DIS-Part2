import { createFileRoute, Link } from "@tanstack/react-router";
import { useState } from "react";
import { MapPin } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, SearchInput, Table, td } from "@/components/ui-kit";
import { catalog, campusName } from "@/lib/library-data";

export const Route = createFileRoute("/student")({
  head: () => ({
    meta: [
      { title: "Student Dashboard — Aalto Commons" },
      { name: "description", content: "Search the catalog and track your active library loans." },
      { property: "og:title", content: "Student Dashboard — Aalto Commons" },
      { property: "og:description", content: "Search books across campuses and manage your loans." },
    ],
  }),
  component: Student,
});

const loans = [
  { title: "Designing Data-Intensive Applications", copy: "TECH-0412", campus: "Tech Campus", due: "Nov 14, 2026", status: "Active" },
  { title: "Principles of Economics", copy: "NOR-1187", campus: "North Campus", due: "Nov 9, 2026", status: "Due soon" },
  { title: "Distributed Systems", copy: "CEN-0093", campus: "Central Campus", due: "Nov 2, 2026", status: "Overdue" },
];

function Student() {
  const [q, setQ] = useState("");
  const results = catalog.filter((b) => `${b.title} ${b.author} ${b.isbn} ${b.genre}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <AppShell role="student" user={{ name: "Emma Virtanen", role: "Student" }} campus="North Campus"
      title="Welcome back, Emma" subtitle="You have 3 active loans. One is overdue — please return it to Central Campus.">
      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Book catalog" desc="Shared catalog across all campuses. Copy counts reflect each campus's own inventory." />
          <div className="border-b p-4"><SearchInput placeholder="Search by title, author, ISBN, or genre…" value={q} onChange={setQ} /></div>
          <Table head={["Title", "ISBN", "Availability", "Available at"]}>
            {results.map((b) => {
              const at = Object.entries(b.campuses).filter(([, n]) => n > 0);
              const total = at.reduce((s, [, n]) => s + n, 0);
              return (
                <tr key={b.isbn} className="hover:bg-muted/40">
                  <td className={td}>
                    <div className="font-medium">{b.title}</div>
                    <div className="text-xs text-muted-foreground">{b.author} · {b.genre}</div>
                  </td>
                  <td className={`${td} font-mono text-xs text-muted-foreground`}>{b.isbn}</td>
                  <td className={td}>{total > 0 ? <Badge tone="success">{total} available</Badge> : <Badge tone="danger">Unavailable</Badge>}</td>
                  <td className={td}>
                    <div className="flex flex-wrap gap-1">
                      {at.length ? at.map(([c, n]) => (
                        <span key={c} className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-xs ${c === "north" ? "border-primary/40 bg-info-soft text-primary" : ""}`}>
                          <MapPin className="h-3 w-3" />{campusName(c).replace(" Campus", "")} · {n}
                        </span>
                      )) : <span className="text-xs text-muted-foreground">—</span>}
                    </div>
                  </td>
                </tr>
              );
            })}
          </Table>
          <div className="border-t px-5 py-3 text-xs text-muted-foreground">
            Highlighted = your home campus. <Link to="/availability" className="text-primary hover:underline">Compare availability across campuses →</Link>
          </div>
        </Card>
        <Card>
          <CardHeader title="My active loans" desc="Each loan stays with the campus where it was issued." />
          <ul className="divide-y">
            {loans.map((l) => (
              <li key={l.copy} className="px-5 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="text-sm font-medium">{l.title}</div>
                  <Badge tone={l.status === "Overdue" ? "danger" : l.status === "Due soon" ? "warning" : "success"}>{l.status}</Badge>
                </div>
                <div className="mt-1.5 flex items-center gap-1 text-xs text-muted-foreground">
                  <MapPin className="h-3 w-3" />{l.campus} · Copy <span className="font-mono">{l.copy}</span>
                </div>
                <div className="mt-1 text-xs">Due <span className="font-medium">{l.due}</span></div>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </AppShell>
  );
}
