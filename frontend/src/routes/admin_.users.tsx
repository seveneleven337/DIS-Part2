import { useCallback, useEffect, useState, type FormEvent } from "react";
import { createFileRoute } from "@tanstack/react-router";
import {
  UserPlus,
  Users,
  Search,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Eye,
  X,
  Save,
} from "lucide-react";

import { ApiError } from "@/lib/api/client";
import {
  createAdminUser,
  getAdminUser,
  listAdminUsers,
  updateAdminUser,
  type AdminUserFilters,
  type AdminUserPage,
} from "@/lib/api/admin";
import type { CampusId, User, UserRole } from "@/lib/api/auth";
import { AppShell, Card, CardHeader, Badge, Btn, Table, td } from "@/components/ui-kit";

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

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

function Page() {
  const [users, setUsers] = useState<AdminUserPage | null>(null);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState<AdminUserFilters>({});
  const [loading, setLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);

  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [campusFilter, setCampusFilter] = useState("");
  const [activeFilter, setActiveFilter] = useState("");

  const [showCreateForm, setShowCreateForm] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("student");
  const [campusId, setCampusId] = useState<CampusId | "">("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [createdUser, setCreatedUser] = useState<User | null>(null);

  const [selectedUser, setSelectedUser] = useState<User | null>(null);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [detailsError, setDetailsError] = useState<string | null>(null);
  const [editRole, setEditRole] = useState<UserRole>("student");
  const [editCampus, setEditCampus] = useState<CampusId | "">("");
  const [editActive, setEditActive] = useState(true);
  const [isUpdating, setIsUpdating] = useState(false);
  const [updateError, setUpdateError] = useState<string | null>(null);
  const [updateSuccess, setUpdateSuccess] = useState<string | null>(null);

  const loadUsers = useCallback(
    async (requestedPage: number, requestedFilters: AdminUserFilters) => {
      setLoading(true);
      setListError(null);

      try {
        const result = await listAdminUsers({
          ...requestedFilters,
          page: requestedPage,
          page_size: 10,
        });

        setUsers(result);
        setPage(result.page);
      } catch (error) {
        setListError(errorMessage(error, "Could not load user accounts."));
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  useEffect(() => {
    void loadUsers(1, {});
  }, [loadUsers]);

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const nextFilters: AdminUserFilters = {
      q: query.trim() || undefined,
      role: (roleFilter || undefined) as UserRole | undefined,
      campus_id: (campusFilter || undefined) as CampusId | undefined,
      is_active: activeFilter === "" ? undefined : activeFilter === "true",
    };

    setFilters(nextFilters);
    await loadUsers(1, nextFilters);
  }

  function clearFilters() {
    setQuery("");
    setRoleFilter("");
    setCampusFilter("");
    setActiveFilter("");
    setFilters({});
    void loadUsers(1, {});
  }

  async function handleCreateUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreateError(null);
    setCreatedUser(null);

    if (role === "librarian" && !campusId) {
      setCreateError("A campus must be assigned to a librarian.");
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
      await loadUsers(1, filters);
    } catch (error) {
      setCreateError(errorMessage(error, "The user could not be created. Please try again."));
    } finally {
      setIsSubmitting(false);
    }
  }

  async function openUserDetails(user: User) {
    setSelectedUser(user);
    setLoadingDetails(true);
    setDetailsError(null);
    setUpdateError(null);
    setUpdateSuccess(null);

    try {
      const result = await getAdminUser(user.id);
      setSelectedUser(result);
      setEditRole(result.role);
      setEditCampus(result.campus_id ?? "");
      setEditActive(result.is_active);
    } catch (error) {
      setDetailsError(errorMessage(error, "Could not load user details."));
      setEditRole(user.role);
      setEditCampus(user.campus_id ?? "");
      setEditActive(user.is_active);
    } finally {
      setLoadingDetails(false);
    }
  }

  async function handleUpdateUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!selectedUser) return;

    setUpdateError(null);
    setUpdateSuccess(null);

    if (editRole === "librarian" && !editCampus) {
      setUpdateError("A campus must be assigned to a librarian.");
      return;
    }

    setIsUpdating(true);

    try {
      const updated = await updateAdminUser(selectedUser.id, {
        role: editRole,
        campus_id: editCampus || null,
        is_active: editActive,
      });

      setSelectedUser(updated);
      setEditRole(updated.role);
      setEditCampus(updated.campus_id ?? "");
      setEditActive(updated.is_active);
      setUpdateSuccess("User account updated successfully.");
      await loadUsers(page, filters);
    } catch (error) {
      setUpdateError(errorMessage(error, "The user account could not be updated."));
    } finally {
      setIsUpdating(false);
    }
  }

  function openCreateForm() {
    setCreateError(null);
    setCreatedUser(null);
    setShowCreateForm(true);
  }

  return (
    <AppShell
      role="admin"
      title="Users"
      subtitle="Manage user accounts and their assigned roles across all campuses."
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

            {createError && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-danger-soft px-3 py-2 text-sm text-destructive"
              >
                {createError}
              </div>
            )}

            <div className="flex flex-wrap justify-end gap-2">
              <Btn
                type="button"
                variant="outline"
                disabled={isSubmitting}
                onClick={() => {
                  setShowCreateForm(false);
                  setCreateError(null);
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
          desc={`${users?.total ?? 0} account(s) registered in the distributed library system.`}
          right={
            <div className="flex items-center gap-2">
              <Badge tone="success">API connected</Badge>
              <Btn
                type="button"
                variant="outline"
                disabled={loading}
                onClick={() => void loadUsers(page, filters)}
              >
                <RefreshCw className="h-4 w-4" />
                Refresh
              </Btn>
            </div>
          }
        />

        <form
          onSubmit={handleSearch}
          className="grid gap-3 border-b p-5 md:grid-cols-2 xl:grid-cols-5"
        >
          <label className="text-sm xl:col-span-2">
            <span className="mb-1.5 block font-medium">Search</span>
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search by email…"
              className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
            />
          </label>

          <label className="text-sm">
            <span className="mb-1.5 block font-medium">Role</span>
            <select
              value={roleFilter}
              onChange={(event) => setRoleFilter(event.target.value)}
              className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
            >
              <option value="">All roles</option>
              <option value="student">Student</option>
              <option value="librarian">Librarian</option>
              <option value="admin">Administrator</option>
            </select>
          </label>

          <label className="text-sm">
            <span className="mb-1.5 block font-medium">Campus</span>
            <select
              value={campusFilter}
              onChange={(event) => setCampusFilter(event.target.value)}
              className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
            >
              <option value="">All campuses</option>
              <option value="A">Campus A</option>
              <option value="B">Campus B</option>
              <option value="C">Campus C</option>
            </select>
          </label>

          <label className="text-sm">
            <span className="mb-1.5 block font-medium">Account status</span>
            <select
              value={activeFilter}
              onChange={(event) => setActiveFilter(event.target.value)}
              className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
            >
              <option value="">All statuses</option>
              <option value="true">Active</option>
              <option value="false">Inactive</option>
            </select>
          </label>

          <div className="flex flex-wrap gap-2 md:col-span-2 xl:col-span-5">
            <Btn type="submit" disabled={loading}>
              <Search className="h-4 w-4" />
              Apply filters
            </Btn>
            <Btn type="button" variant="outline" disabled={loading} onClick={clearFilters}>
              Clear filters
            </Btn>
          </div>
        </form>

        {loading && (
          <div className="p-10 text-center text-sm text-muted-foreground">
            Loading user accounts…
          </div>
        )}

        {!loading && listError && (
          <div className="p-8 text-center">
            <p role="alert" className="text-sm text-destructive">
              {listError}
            </p>
            <Btn
              type="button"
              variant="outline"
              className="mt-3"
              onClick={() => void loadUsers(page, filters)}
            >
              Try again
            </Btn>
          </div>
        )}

        {!loading && !listError && users?.items.length === 0 && (
          <div className="flex flex-col items-center gap-3 p-10 text-center">
            <Users className="h-8 w-8 text-muted-foreground" />
            <div className="font-medium">No user accounts found</div>
            <p className="text-sm text-muted-foreground">Try changing or clearing the filters.</p>
          </div>
        )}

        {!loading && !listError && users && users.items.length > 0 && (
          <Table head={["Email", "Role", "Campus", "Status", "Created", ""]}>
            {users.items.map((user) => (
              <tr key={user.id}>
                <td className={td}>
                  <div className="font-medium">{user.email}</div>
                  <div className="mt-1 max-w-48 truncate text-xs text-muted-foreground">
                    {user.id}
                  </div>
                </td>
                <td className={td}>{roleLabels[user.role]}</td>
                <td className={td}>{formatCampus(user.campus_id)}</td>
                <td className={td}>
                  <Badge tone={user.is_active ? "success" : "danger"}>
                    {user.is_active ? "Active" : "Inactive"}
                  </Badge>
                </td>
                <td className={td}>{new Date(user.created_at).toLocaleDateString()}</td>
                <td className={td}>
                  <Btn type="button" variant="outline" onClick={() => void openUserDetails(user)}>
                    <Eye className="h-4 w-4" />
                    View
                  </Btn>
                </td>
              </tr>
            ))}
          </Table>
        )}

        {users && !loading && !listError && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t p-5">
            <span className="text-sm text-muted-foreground">
              {users.total} users · Page {users.page} of {Math.max(users.pages, 1)}
            </span>
            <div className="flex gap-2">
              <Btn
                type="button"
                variant="outline"
                disabled={page <= 1}
                onClick={() => void loadUsers(page - 1, filters)}
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </Btn>
              <Btn
                type="button"
                variant="outline"
                disabled={page >= users.pages}
                onClick={() => void loadUsers(page + 1, filters)}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Btn>
            </div>
          </div>
        )}
      </Card>

      {selectedUser && (
        <Card className="mt-6">
          <CardHeader
            title="User account details"
            desc="Review and update this account."
            right={
              <Btn
                type="button"
                variant="ghost"
                onClick={() => {
                  setSelectedUser(null);
                  setDetailsError(null);
                  setUpdateError(null);
                  setUpdateSuccess(null);
                }}
              >
                <X className="h-4 w-4" />
                Close
              </Btn>
            }
          />

          {loadingDetails ? (
            <div className="p-8 text-center text-sm text-muted-foreground">
              Loading user details…
            </div>
          ) : (
            <div className="grid gap-6 p-5 lg:grid-cols-2">
              <div className="space-y-3 text-sm">
                <div>
                  <div className="text-xs text-muted-foreground">Email</div>
                  <div className="font-medium">{selectedUser.email}</div>
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">User ID</div>
                  <div className="break-all font-mono text-xs">{selectedUser.id}</div>
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">Created</div>
                  <div>{new Date(selectedUser.created_at).toLocaleString()}</div>
                </div>
                <div>
                  <div className="text-xs text-muted-foreground">Current status</div>
                  <Badge tone={selectedUser.is_active ? "success" : "danger"}>
                    {selectedUser.is_active ? "Active" : "Inactive"}
                  </Badge>
                </div>
                {detailsError && (
                  <p role="alert" className="text-sm text-destructive">
                    {detailsError}
                  </p>
                )}
              </div>

              <form onSubmit={handleUpdateUser} className="space-y-4">
                <label className="block text-sm">
                  <span className="mb-1.5 block font-medium">Role</span>
                  <select
                    value={editRole}
                    onChange={(event) => setEditRole(event.target.value as UserRole)}
                    className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                  >
                    <option value="student">Student</option>
                    <option value="librarian">Librarian</option>
                    <option value="admin">Administrator</option>
                  </select>
                </label>

                <label className="block text-sm">
                  <span className="mb-1.5 block font-medium">
                    Campus {editRole === "librarian" ? "(required)" : ""}
                  </span>
                  <select
                    value={editCampus}
                    required={editRole === "librarian"}
                    onChange={(event) => setEditCampus(event.target.value as CampusId | "")}
                    className="w-full rounded-md border bg-card px-3 py-2.5 outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
                  >
                    <option value="">No campus assigned</option>
                    <option value="A">Campus A</option>
                    <option value="B">Campus B</option>
                    <option value="C">Campus C</option>
                  </select>
                </label>

                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={editActive}
                    onChange={(event) => setEditActive(event.target.checked)}
                    className="h-4 w-4 rounded border"
                  />
                  Account is active
                </label>

                {updateError && (
                  <p role="alert" className="text-sm text-destructive">
                    {updateError}
                  </p>
                )}
                {updateSuccess && (
                  <p role="status" className="text-sm text-success">
                    {updateSuccess}
                  </p>
                )}

                <Btn type="submit" disabled={isUpdating}>
                  <Save className="h-4 w-4" />
                  {isUpdating ? "Saving…" : "Save changes"}
                </Btn>
              </form>
            </div>
          )}
        </Card>
      )}
    </AppShell>
  );
}
