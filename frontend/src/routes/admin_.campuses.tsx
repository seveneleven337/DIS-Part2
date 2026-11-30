import { createFileRoute } from "@tanstack/react-router";
import { Building2, Plus, Pencil, MapPin, Users, BookCopy } from "lucide-react";
import { AppShell, Card, Badge, Btn } from "@/components/ui-kit";

export const Route = createFileRoute("/admin_/campuses")({
  head: () => ({ meta: [
    { title: "Campuses — Aalto Commons" },
    { name: "description", content: "Campus libraries registered in the network." },
    { property: "og:title", content: "Campuses — Aalto Commons" },
    { property: "og:description", content: "Manage campus libraries." },
  ] }),
  component: Page,
});

const list = [
  { name: "North Campus", city: "Helsinki", head: "Kari Rantanen", copies: "12,340", staff: 112, status: "Online" },
  { name: "Central Campus", city: "Helsinki", head: "Petra Salo", copies: "18,905", staff: 141, status: "Online" },
  { name: "Tech Campus", city: "Espoo", head: "Aino Mäkinen", copies: "4,812", staff: 86, status: "Online" },
  { name: "Medical Campus", city: "Meilahti", head: "Liisa Nieminen", copies: "6,220", staff: 57, status: "Syncing" },
];

function Page() {
  return (
    <AppShell role="admin" user={{ name: "Sanna Lehtonen", role: "System Administrator" }} campus="All campuses" campusLabel="Scope"
      title="Campuses" subtitle="Each campus manages its own physical copies and loans."
      actions={<Btn><Plus className="h-4 w-4" />Register campus</Btn>}>
      <div className="grid gap-4 md:grid-cols-2">
        {list.map((c) => (
          <Card key={c.name} className="p-5">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-md bg-info-soft text-primary"><Building2 className="h-5 w-5" /></span>
                <div>
                  <div className="font-display text-base font-semibold">{c.name}</div>
                  <div className="flex items-center gap-1 text-xs text-muted-foreground"><MapPin className="h-3 w-3" />{c.city}</div>
                </div>
              </div>
              <Badge tone={c.status === "Online" ? "success" : "warning"}>{c.status}</Badge>
            </div>
            <div className="mt-5 grid grid-cols-3 gap-3 border-t pt-4 text-sm">
              <div><div className="text-xs text-muted-foreground">Head librarian</div><div className="mt-0.5 font-medium">{c.head}</div></div>
              <div><div className="flex items-center gap-1 text-xs text-muted-foreground"><BookCopy className="h-3 w-3" />Copies</div><div className="mt-0.5 font-medium">{c.copies}</div></div>
              <div><div className="flex items-center gap-1 text-xs text-muted-foreground"><Users className="h-3 w-3" />Staff</div><div className="mt-0.5 font-medium">{c.staff}</div></div>
            </div>
            <div className="mt-4 flex justify-end"><Btn variant="outline" className="px-2.5 py-1.5 text-xs"><Pencil className="h-3.5 w-3.5" />Edit campus</Btn></div>
          </Card>
        ))}
      </div>
    </AppShell>
  );
}
