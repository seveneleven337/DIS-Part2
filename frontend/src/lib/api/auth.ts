import { apiRequest } from "@/lib/api/client";
import {
  clearAccessToken,
  setAccessToken,
} from "@/lib/auth/session";

export type CampusId = "A" | "B" | "C";

export type UserRole = "student" | "librarian" | "admin";

export interface User {
  id: string;
  email: string;
  role: UserRole;
  campus_id: CampusId | null;
  is_active: boolean;
  created_at: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
  user: User;
}

export interface RegisterRequest {
  email: string;
  password: string;
  campus_id?: CampusId | null;
}

export interface ProfileUpdateRequest {
  current_password: string;
  email?: string;
  new_password?: string;
}

export async function login(
  email: string,
  password: string,
): Promise<User> {
  const response = await apiRequest<LoginResponse>("/api/auth/login", {
    method: "POST",
    authenticated: false,
    body: JSON.stringify({ email, password }),
  });

  setAccessToken(response.access_token);

  return response.user;
}

export async function getCurrentUser(): Promise<User> {
  return apiRequest<User>("/api/auth/me");
}

export async function register(
  payload: RegisterRequest,
): Promise<User> {
  return apiRequest<User>("/api/auth/register", {
    method: "POST",
    authenticated: false,
    body: JSON.stringify(payload),
  });
}

export async function updateProfile(
  payload: ProfileUpdateRequest,
): Promise<User> {
  return apiRequest<User>("/api/auth/me", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function logout(): void {
  clearAccessToken();
}
