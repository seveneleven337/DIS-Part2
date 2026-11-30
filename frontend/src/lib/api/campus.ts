import { apiRequest } from "@/lib/api/client";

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

export async function getBookAvailability(
  catalogueBookId: string,
): Promise<AvailabilityResponse> {
  return apiRequest<AvailabilityResponse>(
    `/api/campuses/a/availability/${encodeURIComponent(catalogueBookId)}`,
  );
}
