import { createFileRoute } from "@tanstack/react-router";
import { Mail, MapPin, GraduationCap, IdCard, Bell } from "lucide-react";
import { AppShell, Card, CardHeader, Badge, Btn } from "@/components/ui-kit";
import { campuses } from "@/lib/library-data";

export const Route = createFileRoute("/student_/profile")({
  head: () => ({ meta: [
    { title: "Profile — Aalto Commons" },
    { name: "description", content: "Your library account details and preferences." },
    { property: "og:title", content: "Profile — Aalto Commons" },
    { property: "og:description", content: "Manage your library account." },
  ] }),
  component: Page,
});

const field = "w-full rounded-md border bg-card px-3 py-2.5 text-sm outline-hidden focus:border-ring focus:ring-2 focus:ring-ring/20";

function Page() {
  return (
    <AppShell role="student" user={{ name: "Emma Virtanen", role: "Student" }} campus="North Campus"
      title="Profile" subtitle="Your account is shared across all campus libraries.">
      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="p-6">
          <div className="flex flex-col items-center text-center">
            <div className="flex h-20 w-20 items-center justify-center rounded-full bg-primary text-2xl font-semibold text-primary-foreground">EV</div>
            <div className="mt-4 font-display text-lg font-semibold">Emma Virtanen</div>
            <div className="text-sm text-muted-foreground">Student · Computer Science</div>
            <div className="mt-3"><Badge tone="success">Account active</Badge></div>
          </div>
          <ul className="mt-6 space-y-3 border-t pt-5 text-sm">
            <li className="flex items-center gap-3"><Mail className="h-4 w-4 text-muted-foreground" />emma.virtanen@uni.fi</li>
            <li className="flex items-center gap-3"><IdCard className="h-4 w-4 text-muted-foreground" />Library card <span className="font-mono">LC-204817</span></li>
            <li className="flex items-center gap-3"><MapPin className="h-4 w-4 text-muted-foreground" />Home campus: North Campus</li>
            <li className="flex items-center gap-3"><GraduationCap className="h-4 w-4 text-muted-foreground" />Enrolled until Jul 2028</li>
          </ul>
        </Card>
        <Card className="xl:col-span-2">
          <CardHeader title="Personal information" desc="Name and email are managed by the university directory." />
          <div className="grid gap-4 p-5 sm:grid-cols-2">
            <label className="text-sm"><span className="mb-1.5 block text-muted-foreground">Full name</span><input className={`${field} bg-muted`} defaultValue="Emma Virtanen" disabled /></label>
            <label className="text-sm"><span className="mb-1.5 block text-muted-foreground">University email</span><input className={`${field} bg-muted`} defaultValue="emma.virtanen@uni.fi" disabled /></label>
            <label className="text-sm"><span className="mb-1.5 block text-muted-foreground">Phone</span><input className={field} defaultValue="+358 40 123 4567" /></label>
            <label className="text-sm"><span className="mb-1.5 block text-muted-foreground">Home campus</span>
              <select className={field} defaultValue="north">{campuses.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>
            </label>
          </div>
          <CardHeader title="Notifications" desc="How we remind you about due dates." />
          <div className="space-y-3 p-5 text-sm">
            {["Email me 3 days before a loan is due", "Email me when a reserved book is ready", "Weekly summary of my loans"].map((t, i) => (
              <label key={t} className="flex items-center gap-3"><input type="checkbox" defaultChecked={i < 2} className="h-4 w-4 accent-[var(--primary)]" /><Bell className="h-4 w-4 text-muted-foreground" />{t}</label>
            ))}
          </div>
          <div className="flex justify-end gap-2 border-t px-5 py-4"><Btn variant="outline">Cancel</Btn><Btn>Save changes</Btn></div>
        </Card>
      </div>
    </AppShell>
  );
}
