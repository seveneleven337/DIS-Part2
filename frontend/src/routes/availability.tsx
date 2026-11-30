import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { RefreshCw, MapPin, Radio } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, SearchInput, Table, td } from "@/components/ui-kit";
import { catalog } from "@/lib/library-data";

export const Route = createFileRoute("/availability")({
  head: () => ({
    meta: [
      { title: "Global Book Availability — Aalto Commons" },
      { name: "description", content: "Compare a book's availability across every university campus." },
      { property: "og:title", content: "Global Book Availability — Aalto Commons" },
      { property: "og:description", content: "See which campus has a copy available right now." },
    ],
  }),
  component: Availability,
});

const LOCAL = "North Campus";
const rows = [
  { campus: "North Campus", total: 4, available: 2, borrowed: 2, sync: "Live", local: true },
  { campus: "Central Campus", total: 3, available: 0, borrowed: 3, sync: "2 min ago", local: false },
  { campus: "Tech Campus", total: 8, available: 5, borrowed: 3, sync: "48 sec ago", local: false },
  { campus: "Medical Campus", total: 0, available: 0, borrowed: 0, sync: "6 min ago", local: false },
];
const copies: Record<string, string[]> = {
  "North Campus": ["NOR-0311 · Floor 1, QA76.6 C67", "NOR-0312 · Floor 1, QA76.6 C67"],
  "Tech Campus": ["TECH-0101 · Floor 2", "TECH-0103 · Floor 2", "TECH-0104 · Floor 2", "TECH-0107 · Reserve shelf", "TECH-0109 · Floor 2"],
};

function Availability() {
  const [sel, setSel] = useState("North Campus");
  const book = catalog[0];
  const status = (r: (typeof rows)[number]) =>
    r.total === 0 ? <Badge tone="muted">Unavailable</Badge> : r.available > 0 ? <Badge tone="success">Available</Badge> : <Badge tone="warning">Borrowed</Badge>;

  return (
    <AppShell
      title="Global book availability"
      subtitle="Compare physical copies of a catalog title across all campuses."
    >
      <div className="flex gap-2">
        <SearchInput placeholder="Search by title, author, or ISBN…" value={book.title} />
        <Btn>Search</Btn>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card className="p-5">
          <div className="text-xs uppercase tracking-wider text-muted-foreground">Global catalog record</div>
          <h2 className="mt-2 font-display text-xl font-semibold">{book.title}</h2>
          <dl className="mt-4 space-y-2.5 text-sm">
            {[["Author", book.author], ["ISBN", book.isbn], ["Genre", book.genre], ["Edition", "4th, MIT Press 2022"]].map(([k, v]) => (
              <div key={k} className="flex justify-between gap-4"><dt className="text-muted-foreground">{k}</dt><dd className="text-right font-medium">{v}</dd></div>
            ))}
          </dl>
          <p className="mt-4 rounded-md bg-muted p-3 text-xs text-muted-foreground">
            This is one bibliographic record. Each campus owns and lends its own physical copies.
          </p>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Availability by campus"
            desc="Select a campus to see its available copies."
            right={<span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground"><RefreshCw className="h-3.5 w-3.5" />Remote data synced asynchronously</span>}
          />
          <Table head={["Campus", "Total", "Available", "Borrowed", "Status", "Last sync"]}>
            {rows.map((r) => (
              <tr
                key={r.campus}
                onClick={() => setSel(r.campus)}
                className={`cursor-pointer ${sel === r.campus ? "bg-accent/60" : "hover:bg-muted/40"}`}
              >
                <td className={td}>
                  <div className="flex items-center gap-2 font-medium">
                    <MapPin className="h-3.5 w-3.5 text-muted-foreground" />{r.campus}
                    {r.local ? <Badge tone="info">Local</Badge> : <Badge tone="muted">Remote</Badge>}
                  </div>
                </td>
                <td className={td}>{r.total}</td>
                <td className={`${td} font-semibold`}>{r.available}</td>
                <td className={td}>{r.borrowed}</td>
                <td className={td}>{status(r)}</td>
                <td className={`${td} text-xs`}>
                  {r.local ? <span className="inline-flex items-center gap-1 text-success"><Radio className="h-3 w-3" />Live</span>
                    : <span className="text-muted-foreground">{r.sync}</span>}
                </td>
              </tr>
            ))}
          </Table>
          <div className="flex items-start gap-2 border-t bg-warning-soft/60 px-5 py-3 text-xs">
            <RefreshCw className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" />
            <span>Remote campus counts are informational and may be slightly delayed. Final availability is confirmed by the holding campus at checkout.</span>
          </div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader
          title={`Available copies at ${sel}`}
          desc={sel === LOCAL ? "Local inventory — real-time." : "Remote inventory — snapshot from last sync."}
        />
        {copies[sel]?.length ? (
          <ul className="grid gap-3 p-5 sm:grid-cols-2 lg:grid-cols-3">
            {copies[sel].map((c) => (
              <li key={c} className="flex items-center justify-between rounded-md border p-3 text-sm">
                <span className="font-mono text-xs">{c}</span><Badge tone="success">Available</Badge>
              </li>
            ))}
          </ul>
        ) : <p className="p-5 text-sm text-muted-foreground">No copies currently available at this campus.</p>}
      </Card>
    </AppShell>
  );
}
