import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { UserPlus, Pencil, Ban, ShieldCheck } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Table, td, SearchInput } from "@/components/ui-kit";

export const Route = createFileRoute("/admin_/users")({
  head: () => ({ meta: [
    { title: "Users — Aalto Commons" },
    { name: "description", content: "Manage user accounts across all campuses." },
    { property: "og:title", content: "Users — Aalto Commons" },
    { property: "og:description", content: "Central user account management." },
  ] }),
  component: Page,
});

const users = [
  { name: "Emma Virtanen", email: "emma.virtanen@uni.fi", role: "Student", campus: "North Campus", last: "Today", status: "Active" },
  { name: "Aino Mäkinen", email: "aino.makinen@uni.fi", role: "Librarian", campus: "Tech Campus", last: "Today", status: "Active" },
  { name: "Juha Korhonen", email: "juha.korhonen@uni.fi", role: "Student", campus: "Tech Campus", last: "2 days ago", status: "Active" },
  { name: "Liisa Nieminen", email: "liisa.nieminen@uni.fi", role: "Librarian", campus: "Medical Campus", last: "Yesterday", status: "Active" },
  { name: "Petra Salo", email: "petra.salo@uni.fi", role: "Librarian", campus: "Central Campus", last: "Today", status: "Active" },
  { name: "Anna Koskinen", email: "anna.koskinen@uni.fi", role: "Student", campus: "Medical Campus", last: "1 week ago", status: "Active" },
  { name: "Mikko Laine", email: "mikko.laine@uni.fi", role: "Student", campus: "Central Campus", last: "3 weeks ago", status: "Suspended" },
  { name: "Ville Heikkinen", email: "ville.heikkinen@uni.fi", role: "Administrator", campus: "Central Campus", last: "4 months ago", status: "Deactivated" },
];
const roles = ["All", "Student", "Librarian", "Administrator"];

function Page() {
  const [q, setQ] = useState("");
  const [r, setR] = useState("All");
  const rows = users.filter((u) => (r === "All" || u.role === r) && `${u.name} ${u.email}`.toLowerCase().includes(q.toLowerCase()));
  return (
    <AppShell role="admin" user={{ name: "Sanna Lehtonen", role: "System Administrator" }} campus="All campuses" campusLabel="Scope"
      title="Users" subtitle="28,416 accounts across all campuses." actions={<Btn><UserPlus className="h-4 w-4" />Create user</Btn>}>
      <Card>
        <div className="flex flex-wrap items-center gap-3 border-b p-4">
          <SearchInput placeholder="Search by name or email…" value={q} onChange={setQ} />
          <div className="flex gap-1">
            {roles.map((x) => (
              <button key={x} onClick={() => setR(x)} className={`rounded-md px-3 py-2 text-xs font-medium ${r === x ? "bg-primary text-primary-foreground" : "border bg-card hover:bg-muted"}`}>{x}</button>
            ))}
          </div>
        </div>
        <Table head={["Name", "Email", "Role", "Home campus", "Last active", "Status", "Actions"]}>
          {rows.map((u) => (
            <tr key={u.email} className="hover:bg-muted/40">
              <td className={`${td} font-medium`}>{u.name}</td>
              <td className={`${td} text-muted-foreground`}>{u.email}</td>
              <td className={td}><Badge tone={u.role === "Administrator" ? "info" : u.role === "Librarian" ? "warning" : "muted"}>{u.role}</Badge></td>
              <td className={td}>{u.campus}</td>
              <td className={`${td} text-muted-foreground`}>{u.last}</td>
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
        <div className="border-t px-5 py-3 text-xs text-muted-foreground">Showing {rows.length} of 28,416 users</div>
      </Card>
    </AppShell>
  );
}
