import { createFileRoute } from "@tanstack/react-router";
import { Users, Building2, Library, Activity, UserPlus, Pencil, Ban, ShieldCheck, Plus, Check, X } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Stat, Table, td } from "@/components/ui-kit";
import { catalog } from "@/lib/library-data";

export const Route = createFileRoute("/admin")({
  head: () => ({
    meta: [
      { title: "System Administration — Aalto Commons" },
      { name: "description", content: "Manage users, roles, campuses, and the global book catalog." },
      { property: "og:title", content: "System Administration — Aalto Commons" },
      { property: "og:description", content: "Central user, role and catalog management." },
    ],
  }),
  component: Admin,
});

const users = [
  { name: "Emma Virtanen", email: "emma.virtanen@uni.fi", role: "Student", campus: "North Campus", status: "Active" },
  { name: "Aino Mäkinen", email: "aino.makinen@uni.fi", role: "Librarian", campus: "Tech Campus", status: "Active" },
  { name: "Juha Korhonen", email: "juha.korhonen@uni.fi", role: "Student", campus: "Tech Campus", status: "Active" },
  { name: "Liisa Nieminen", email: "liisa.nieminen@uni.fi", role: "Librarian", campus: "Medical Campus", status: "Active" },
  { name: "Mikko Laine", email: "mikko.laine@uni.fi", role: "Student", campus: "Central Campus", status: "Suspended" },
  { name: "Ville Heikkinen", email: "ville.heikkinen@uni.fi", role: "Administrator", campus: "Central Campus", status: "Deactivated" },
];
const requests = [
  { title: "Deep Learning", author: "Goodfellow, Bengio, Courville", isbn: "978-0262035613", from: "Tech Campus", by: "A. Mäkinen" },
  { title: "Robbins Basic Pathology", author: "Kumar, Abbas, Aster", isbn: "978-0323790185", from: "Medical Campus", by: "L. Nieminen" },
  { title: "Thinking, Fast and Slow", author: "Daniel Kahneman", isbn: "978-0374533557", from: "Central Campus", by: "P. Salo" },
];

function Admin() {
  return (
    <AppShell role="admin" user={{ name: "Sanna Lehtonen", role: "System Administrator" }} campus="All campuses" campusLabel="Scope"
      title="System overview" subtitle="Users, roles, and the bibliographic catalog are managed centrally for all campuses."
      actions={<Btn><UserPlus className="h-4 w-4" />Create user</Btn>}>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Total users" value="28,416" hint="26,903 students · 412 staff" icon={Users} />
        <Stat label="Registered campuses" value="4" hint="All nodes online" icon={Building2} />
        <Stat label="Catalog entries" value="186,240" hint="Bibliographic records" icon={Library} />
        <Stat label="System status" value="Operational" hint="Last sync 42s ago" icon={Activity} tone="success" />
      </div>

      <Card className="mt-6">
        <CardHeader title="User management" desc="Accounts and roles are global; home campus determines default library."
          right={<Btn variant="outline"><ShieldCheck className="h-4 w-4" />Assign roles</Btn>} />
        <Table head={["Name", "Email", "Role", "Home campus", "Status", "Actions"]}>
          {users.map((u) => (
            <tr key={u.email} className="hover:bg-muted/40">
              <td className={`${td} font-medium`}>{u.name}</td>
              <td className={`${td} text-muted-foreground`}>{u.email}</td>
              <td className={td}><Badge tone={u.role === "Administrator" ? "info" : u.role === "Librarian" ? "warning" : "muted"}>{u.role}</Badge></td>
              <td className={td}>{u.campus}</td>
              <td className={td}><Badge tone={u.status === "Active" ? "success" : u.status === "Suspended" ? "warning" : "danger"}>{u.status}</Badge></td>
              <td className={td}>
                <div className="flex gap-1">
                  <Btn variant="ghost" className="px-2 py-1" aria-label="Edit"><Pencil className="h-3.5 w-3.5" /></Btn>
                  <Btn variant="ghost" className="px-2 py-1" aria-label="Roles"><ShieldCheck className="h-3.5 w-3.5" /></Btn>
                  <Btn variant="ghost" className="px-2 py-1 text-destructive" aria-label="Deactivate"><Ban className="h-3.5 w-3.5" /></Btn>
                </div>
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      <div className="mt-6 grid gap-6 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader title="Global book catalog" desc="Bibliographic records only — physical copies are managed by each campus."
            right={<Btn variant="outline"><Plus className="h-4 w-4" />New record</Btn>} />
          <Table head={["Title", "ISBN", "Genre", ""]}>
            {catalog.slice(0, 5).map((b) => (
              <tr key={b.isbn} className="hover:bg-muted/40">
                <td className={td}><div className="font-medium">{b.title}</div><div className="text-xs text-muted-foreground">{b.author}</div></td>
                <td className={`${td} font-mono text-xs`}>{b.isbn}</td>
                <td className={td}>{b.genre}</td>
                <td className={`${td} text-right`}><Btn variant="ghost" className="px-2 py-1"><Pencil className="h-3.5 w-3.5" />Update</Btn></td>
              </tr>
            ))}
          </Table>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title="Catalog addition requests" desc="Campuses requesting new bibliographic records." right={<Badge tone="warning">{requests.length} pending</Badge>} />
          <ul className="divide-y">
            {requests.map((r) => (
              <li key={r.isbn} className="px-5 py-4">
                <div className="text-sm font-medium">{r.title}</div>
                <div className="text-xs text-muted-foreground">{r.author} · <span className="font-mono">{r.isbn}</span></div>
                <div className="mt-2 flex items-center justify-between">
                  <span className="text-xs">From <span className="font-medium">{r.from}</span> · {r.by}</span>
                  <div className="flex gap-1">
                    <Btn variant="outline" className="px-2 py-1 text-xs"><X className="h-3.5 w-3.5" />Reject</Btn>
                    <Btn className="px-2 py-1 text-xs"><Check className="h-3.5 w-3.5" />Approve</Btn>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </AppShell>
  );
}
