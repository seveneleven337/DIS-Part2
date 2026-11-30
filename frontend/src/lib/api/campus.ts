import { apiRequest } from "@/lib/api/client";
import type { CampusId } from "@/lib/api/auth";

export type CopyStatus =
  | "AVAILABLE"
  | "LOANED"
  | "IN_TRANSIT"
  | "RESERVED"
  | "MAINTENANCE"
  | "LOST"
  | "WITHDRAWN"
  | "TRANSFERRED";

export type LoanStatus = "ACTIVE" | "RETURNED";

export interface CampusInfo {
  campus_id: string;
  service: string;
}

export interface PhysicalCopy {
  id: string;
  catalogue_book_id: string;
  barcode: string;
  status: CopyStatus;
  shelf_location: string | null;
  acquired_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CopyListResponse {
  items: PhysicalCopy[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface CopyListParams {
  page?: number;
  page_size?: number;
  status?: CopyStatus;
}

export interface CreateCopyRequest {
  catalogue_book_id: string;
  barcode?: string;
  shelf_location?: string;
  acquired_at?: string;
}

export interface UpdateCopyRequest {
  status?: CopyStatus;
  shelf_location?: string;
}

export interface AvailableCopy {
  copy_id: string;
  barcode: string;
  status: string;
  shelf_location: string | null;
}

export interface CampusAvailability {
  campus_id: string;
  authoritative: boolean;
  available: number;
  total: number;
  copies: AvailableCopy[];
  last_updated_at?: string | null;
}

export interface AvailabilityResponse {
  catalogue_book_id: string;
  campus_id: string;
  campuses: CampusAvailability[];
}

export interface Loan {
  id: string;
  user_id: string;
  copy_id: string;
  barcode: string;
  catalogue_book_id: string;
  loaned_at: string;
  due_at: string;
  returned_at: string | null;
  returned_at_campus: string | null;
  status: LoanStatus;
}

export interface LoanListResponse {
  items: Loan[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface LoanListParams {
  status?: LoanStatus;
  user_id?: string;
  page?: number;
  page_size?: number;
}

export interface BorrowRequest {
  barcode: string;
  user_id: string;
}

export interface ReturnRequest {
  barcode: string;
}

export interface RemoteReturnResponse {
  request_id: string;
  barcode: string;
  owner_campus: CampusId;
  returned_at: string;
  status: "FORWARDED" | "PENDING";
}

export type ReturnResponse = Loan | RemoteReturnResponse;

function campusPath(campusId: CampusId): string {
  return `/api/campuses/${campusId.toLowerCase()}`;
}

export async function getCampusInfo(campusId: CampusId): Promise<CampusInfo> {
  return apiRequest<CampusInfo>(`${campusPath(campusId)}/info`);
}

export async function listCopies(
  campusId: CampusId,
  params: CopyListParams = {},
): Promise<CopyListResponse> {
  const query = new URLSearchParams();

  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.page_size ?? 20));

  if (params.status) {
    query.set("status", params.status);
  }

  return apiRequest<CopyListResponse>(`${campusPath(campusId)}/copies?${query.toString()}`);
}

export async function createCopy(
  campusId: CampusId,
  payload: CreateCopyRequest,
): Promise<PhysicalCopy> {
  return apiRequest<PhysicalCopy>(`${campusPath(campusId)}/copies`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateCopy(
  campusId: CampusId,
  copyId: string,
  payload: UpdateCopyRequest,
): Promise<PhysicalCopy> {
  return apiRequest<PhysicalCopy>(`${campusPath(campusId)}/copies/${encodeURIComponent(copyId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getBookAvailability(catalogueBookId: string): Promise<AvailabilityResponse> {
  return apiRequest<AvailabilityResponse>(
    `/api/campuses/a/availability/${encodeURIComponent(catalogueBookId)}`,
  );
}

export async function listLoans(
  campusId: CampusId,
  params: LoanListParams = {},
): Promise<LoanListResponse> {
  const query = new URLSearchParams();

  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.page_size ?? 20));

  if (params.status) {
    query.set("status", params.status);
  }

  if (params.user_id) {
    query.set("user_id", params.user_id);
  }

  return apiRequest<LoanListResponse>(`${campusPath(campusId)}/loans?${query.toString()}`);
}

export async function listMyLoans(
  campusId: CampusId,
  params: Omit<LoanListParams, "user_id"> = {},
): Promise<LoanListResponse> {
  const query = new URLSearchParams();

  query.set("page", String(params.page ?? 1));
  query.set("page_size", String(params.page_size ?? 100));

  if (params.status) {
    query.set("status", params.status);
  }

  return apiRequest<LoanListResponse>(`${campusPath(campusId)}/loans/me?${query.toString()}`);
}

export async function borrowCopy(campusId: CampusId, payload: BorrowRequest): Promise<Loan> {
  return apiRequest<Loan>(`${campusPath(campusId)}/loans`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function returnCopy(
  campusId: CampusId,
  payload: ReturnRequest,
): Promise<ReturnResponse> {
  return apiRequest<ReturnResponse>(`${campusPath(campusId)}/returns`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
