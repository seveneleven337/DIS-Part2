import { useState, type FormEvent } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { UserPlus, Users } from "lucide-react";

import { ApiError } from "@/lib/api/client";
import { createAdminUser } from "@/lib/api/admin";
import type { CampusId, User, UserRole } from "@/lib/api/auth";
import { AppShell, Card, CardHeader, Badge, Btn } from "@/components/ui-kit";

export const Route = createFileRoute("/admin_/users")({
  head: () => ({
    meta: [
      { title: "Users — Aalto Commons" },
      {
        name: "description",
        content: "Manage user accounts across all campuses.",
      },
      { property: "og:title", content: "Users — Aalto Commons" },
      {
        property: "og:description",
        content: "Central user account management.",
      },
    ],
  }),
  component: Page,
});

const roleLabels: Record<UserRole, string> = {
  student: "Student",
  librarian: "Librarian",
  admin: "Administrator",
};

function formatCampus(campusId: CampusId | null): string {
  return campusId ? `Campus ${campusId}` : "Not assigned";
}

function Page() {
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("student");
  const [campusId, setCampusId] = useState<CampusId | "">("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [createdUser, setCreatedUser] = useState<User | null>(null);

  async function handleCreateUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setCreatedUser(null);

    if (role === "librarian" && !campusId) {
      setError("A campus must be assigned to a librarian.");
      return;
    }

    setIsSubmitting(true);

    try {
      const user = await createAdminUser({
        email: email.trim(),
        password,
        role,
        ...(campusId ? { campus_id: campusId } : {}),
      });

      setCreatedUser(user);
      setEmail("");
      setPassword("");
      setRole("student");
      setCampusId("");
      setShowCreateForm(false);
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : "The user could not be created. Please try again.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  function openCreateForm() {
    setError(null);
    setCreatedUser(null);
    setShowCreateForm(true);
  }

  return (
    <AppShell
      role="admin"
      title="Users"
      subtitle="Manage user accounts and their assigned roles."
      actions={
        <Btn type="button" onClick={openCreateForm} disabled={showCreateForm}>
          <UserPlus className="h-4 w-4" />
          Create user
        </Btn>
      }
    >
      {createdUser && (
        <div className="mb-6 rounded-lg border border-success/30 bg-success-soft p-4">
          <div className="font-medium text-success">User created successfully</div>
          <div className="mt-2 text-sm text-foreground">
            <div>Email: {createdUser.email}</div>
            <div>Role: {roleLabels[createdUser.role]}</div>
            <div>Campus: {formatCampus(createdUser.campus_id)}</div>
            <div>Account: {createdUser.is_active ? "Active" : "Inactive"}</div>
            <div className="break-all">ID: {createdUser.id}</div>
          </div>
        </div>
      )}

      {showCreateForm && (
        <Card className="mb-6">
          <CardHeader
            title="Create user account"
            desc="Create a student, librarian, or administrator account."
            right={<Badge tone="info">Connected to API</Badge>}
          />

          <form onSubmit={handleCreateUser} className="space-y-4 p-5">
            <div className="grid gap-4 md:grid-cols-2">
              <label className="block text-sm">
                <span className="mb-1.5 block font-medium">Email address</span>
                <input
                  type="email"
                  required
                  maxLength={320}
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="user@example.com"
                  className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                />
              </label>

              <label className="block text-sm">
                <span className="mb-1.5 block font-medium">Temporary password</span>
                <input
                  type="password"
                  required
                  minLength={12}
                  maxLength={128}
                  autoComplete="new-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="At least 12 characters"
                  className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                />
                <span className="mt-1 block text-xs text-muted-foreground">
                  The password must contain at least 12 characters.
                </span>
              </label>

              <label className="block text-sm">
                <span className="mb-1.5 block font-medium">Role</span>
                <select
                  value={role}
                  onChange={(event) => setRole(event.target.value as UserRole)}
                  className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                >
                  <option value="student">Student</option>
                  <option value="librarian">Librarian</option>
                  <option value="admin">Administrator</option>
                </select>
              </label>

              <label className="block text-sm">
                <span className="mb-1.5 block font-medium">
                  Campus {role === "librarian" ? "(required)" : "(optional)"}
                </span>
                <select
                  value={campusId}
                  required={role === "librarian"}
                  onChange={(event) => setCampusId(event.target.value as CampusId | "")}
                  className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                >
                  <option value="">No campus assigned</option>
                  <option value="A">Campus A</option>
                  <option value="B">Campus B</option>
                  <option value="C">Campus C</option>
                </select>
              </label>
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-danger-soft px-3 py-2 text-sm text-destructive"
              >
                {error}
              </div>
            )}

            <div className="flex flex-wrap justify-end gap-2">
              <Btn
                type="button"
                variant="outline"
                disabled={isSubmitting}
                onClick={() => {
                  setShowCreateForm(false);
                  setError(null);
                }}
              >
                Cancel
              </Btn>
              <Btn type="submit" disabled={isSubmitting}>
                {isSubmitting ? "Creating…" : "Create account"}
              </Btn>
            </div>
          </form>
        </Card>
      )}

      <Card>
        <CardHeader
          title="User accounts"
          desc="Accounts registered in the distributed library system."
          right={<Badge tone="muted">Listing unavailable</Badge>}
        />
        <div className="flex flex-col items-center gap-3 p-10 text-center">
          <Users className="h-8 w-8 text-muted-foreground" />
          <div className="font-medium">User listing is not available yet</div>
          <p className="max-w-lg text-sm text-muted-foreground">
            Accounts can be created through this page. The backend does not currently expose an
            endpoint to retrieve the complete user list.
          </p>
        </div>
      </Card>
    </AppShell>
  );
}
