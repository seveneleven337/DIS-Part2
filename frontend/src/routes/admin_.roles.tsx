import { createFileRoute } from "@tanstack/react-router";
import { Check, Minus, Plus } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn, Table, td } from "@/components/ui-kit";

export const Route = createFileRoute("/admin_/roles")({
  head: () => ({ meta: [
    { title: "Roles & Permissions — Aalto Commons" },
    { name: "description", content: "Define what each role can do in the library network." },
    { property: "og:title", content: "Roles & Permissions — Aalto Commons" },
    { property: "og:description", content: "Role-based access for the library network." },
  ] }),
  component: Page,
});

const roleCards = [
  { name: "Student", users: "26,903", desc: "Search the catalog, borrow and renew books.", tone: "muted" as const },
  { name: "Librarian", users: "396", desc: "Manage inventory, loans and returns at one campus.", tone: "warning" as const },
  { name: "Administrator", users: "16", desc: "Manage users, roles, campuses and the global catalog.", tone: "info" as const },
];
const perms: { p: string; s: boolean; l: boolean; a: boolean }[] = [
  { p: "Search global catalog", s: true, l: true, a: true },
  { p: "View availability across campuses", s: true, l: true, a: true },
  { p: "Borrow and renew books", s: true, l: false, a: false },
  { p: "Register physical copies (own campus)", s: false, l: true, a: false },
  { p: "Issue loans and process returns (own campus)", s: false, l: true, a: false },
  { p: "Request new catalog records", s: false, l: true, a: true },
  { p: "Edit global catalog records", s: false, l: false, a: true },
  { p: "Create and deactivate users", s: false, l: false, a: true },
  { p: "Assign roles", s: false, l: false, a: true },
  { p: "Manage campuses", s: false, l: false, a: true },
];
const Mark = ({ on }: { on: boolean }) => on
  ? <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-success-soft text-success"><Check className="h-3.5 w-3.5" /></span>
  : <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-muted text-muted-foreground"><Minus className="h-3.5 w-3.5" /></span>;

function Page() {
  return (
    <AppShell role="admin" user={{ name: "Sanna Lehtonen", role: "System Administrator" }} campus="All campuses" campusLabel="Scope"
      title="Roles & permissions" subtitle="Roles apply network-wide; librarian actions are limited to their assigned campus."
      actions={<Btn><Plus className="h-4 w-4" />New role</Btn>}>
      <div className="grid gap-4 md:grid-cols-3">
        {roleCards.map((r) => (
          <Card key={r.name} className="p-5">
            <div className="flex items-center justify-between"><Badge tone={r.tone}>{r.name}</Badge><span className="text-xs text-muted-foreground">{r.users} users</span></div>
            <p className="mt-3 text-sm text-muted-foreground">{r.desc}</p>
          </Card>
        ))}
      </div>
      <Card className="mt-6">
        <CardHeader title="Permission matrix" desc="What each role is allowed to do." right={<Btn variant="outline">Edit permissions</Btn>} />
        <Table head={["Permission", "Student", "Librarian", "Administrator"]}>
          {perms.map((x) => (
            <tr key={x.p} className="hover:bg-muted/40">
              <td className={`${td} font-medium`}>{x.p}</td>
              <td className={td}><Mark on={x.s} /></td>
              <td className={td}><Mark on={x.l} /></td>
              <td className={td}><Mark on={x.a} /></td>
            </tr>
          ))}
        </Table>
      </Card>
    </AppShell>
  );
}
