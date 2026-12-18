// Mirrors the backend schemas (backend/app/schemas/parcel.py).

export const PARCEL_STATUSES = ["PENDING", "PACKED", "SHIPPED", "DELIVERED", "CANCELLED"] as const;
export type ParcelStatus = (typeof PARCEL_STATUSES)[number];

export interface Parcel {
  id: number;
  tracking_number: string;
  sender_name: string;
  receiver_name: string;
  destination: string;
  status: ParcelStatus;
  created_at: string;
  updated_at: string;
  /** Computed by the API from its status rules; the UI only shows these buttons. */
  allowed_next_statuses: ParcelStatus[];
}

export interface ParcelPage {
  items: Parcel[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ParcelInput {
  tracking_number: string;
  sender_name: string;
  receiver_name: string;
  destination: string;
}

export interface FieldError {
  field: string | null;
  message: string;
}

export interface StatusSummary {
  total: number;
  counts: Record<ParcelStatus, number>;
}
