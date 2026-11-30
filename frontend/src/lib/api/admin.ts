import { apiRequest } from "@/lib/api/client";
import type { CampusId, User, UserRole } from "@/lib/api/auth";

export interface AdminUserCreateRequest {
  email: string;
  password: string;
  role: UserRole;
  campus_id?: CampusId | null;
}

export interface AdminUserUpdateRequest {
  role?: UserRole;
  campus_id?: CampusId | null;
  is_active?: boolean;
}

export interface AdminUserFilters {
  q?: string;
  role?: UserRole;
  campus_id?: CampusId;
  is_active?: boolean;
  page?: number;
  page_size?: number;
}

export interface AdminUserPage {
  items: User[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface AuditEntry {
  id: string;
  actor_id: string;
  action: string;
  target_user_id: string | null;
  details: Record<string, unknown> | null;
  at: string;
}

export interface AuditPage {
  items: AuditEntry[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export async function createAdminUser(payload: AdminUserCreateRequest): Promise<User> {
  return apiRequest<User>("/api/admin/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listAdminUsers(params: AdminUserFilters = {}): Promise<AdminUserPage> {
  const query = new URLSearchParams();

  if (params.q?.trim()) query.set("q", params.q.trim());
  if (params.role) query.set("role", params.role);
  if (params.campus_id) query.set("campus_id", params.campus_id);
  if (params.is_active !== undefined) {
    query.set("is_active", String(params.is_active));
  }

  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.page_size ?? 10));

  return apiRequest<AdminUserPage>(`/api/admin/users?${query.toString()}`);
}

export async function getAdminUser(userId: string): Promise<User> {
  return apiRequest<User>(`/api/admin/users/${encodeURIComponent(userId)}`);
}

export async function updateAdminUser(
  userId: string,
  payload: AdminUserUpdateRequest,
): Promise<User> {
  return apiRequest<User>(`/api/admin/users/${encodeURIComponent(userId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getAdminAudit(
  params: {
    page?: number;
    page_size?: number;
    user_id?: string;
  } = {},
): Promise<AuditPage> {
  const query = new URLSearchParams();

  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.page_size ?? 10));

  if (params.user_id?.trim()) {
    query.set("user_id", params.user_id.trim());
  }

  return apiRequest<AuditPage>(`/api/admin/audit?${query.toString()}`);
}
