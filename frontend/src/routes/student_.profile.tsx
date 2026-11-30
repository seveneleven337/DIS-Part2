import { createFileRoute } from "@tanstack/react-router";
import { Mail, MapPin, ShieldCheck, CalendarDays } from "lucide-react";
import { AppShell, Card, CardHeader, Badge } from "@/components/ui-kit";
import { useAuth } from "@/lib/auth/auth-context";

export const Route = createFileRoute("/student_/profile")({
  head: () => ({
    meta: [
      { title: "Profile — Aalto Commons" },
      {
        name: "description",
        content: "View your library account details.",
      },
      { property: "og:title", content: "Profile — Aalto Commons" },
      {
        property: "og:description",
        content: "View your library account details.",
      },
    ],
  }),
  component: Page,
});

function Page() {
  const { user } = useAuth();

  const campusLabel = user?.campus_id ? `Campus ${user.campus_id}` : "No campus assigned";

  const createdAt = user?.created_at
    ? new Date(user.created_at).toLocaleDateString()
    : "Not available";

  return (
    <AppShell
      role="student"
      title="Profile"
      subtitle="Your account information registered in the library system."
    >
      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="p-6">
          <div className="flex flex-col items-center text-center">
            <div className="flex h-20 w-20 items-center justify-center rounded-full bg-primary text-2xl font-semibold text-primary-foreground">
              {user?.email?.charAt(0).toUpperCase() ?? "?"}
            </div>
            <div className="mt-4 font-display text-lg font-semibold">
              {user?.email ?? "Account"}
            </div>
            <div className="text-sm text-muted-foreground">{user?.role ?? "Role unavailable"}</div>
            <div className="mt-3">
              {user?.is_active ? (
                <Badge tone="success">Account active</Badge>
              ) : (
                <Badge tone="danger">Account inactive</Badge>
              )}
            </div>
          </div>

          <ul className="mt-6 space-y-4 border-t pt-5 text-sm">
            <li className="flex items-center gap-3">
              <Mail className="h-4 w-4 text-muted-foreground" />
              <span className="break-all">{user?.email ?? "Unavailable"}</span>
            </li>
            <li className="flex items-center gap-3">
              <ShieldCheck className="h-4 w-4 text-muted-foreground" />
              <span>Role: {user?.role ?? "Unavailable"}</span>
            </li>
            <li className="flex items-center gap-3">
              <MapPin className="h-4 w-4 text-muted-foreground" />
              <span>{campusLabel}</span>
            </li>
            <li className="flex items-center gap-3">
              <CalendarDays className="h-4 w-4 text-muted-foreground" />
              <span>Registered: {createdAt}</span>
            </li>
          </ul>
        </Card>

        <Card className="xl:col-span-2">
          <CardHeader
            title="Account information"
            desc="Information provided by the authentication service."
            right={<Badge tone="muted">Backend data</Badge>}
          />
          <div className="space-y-5 p-5">
            <div>
              <div className="text-xs text-muted-foreground">Email address</div>
              <div className="mt-1 break-all text-sm font-medium">
                {user?.email ?? "Unavailable"}
              </div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">Account role</div>
              <div className="mt-1 text-sm font-medium">{user?.role ?? "Unavailable"}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">Campus ID</div>
              <div className="mt-1 text-sm font-medium">{user?.campus_id ?? "Not assigned"}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">Account ID</div>
              <div className="mt-1 break-all font-mono text-xs">{user?.id ?? "Unavailable"}</div>
            </div>
            <p className="border-t pt-4 text-xs text-muted-foreground">
              Profile editing and notification preferences are not currently supported by the
              connected profile interface.
            </p>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
