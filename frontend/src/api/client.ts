import type { FieldError, Parcel, ParcelInput, ParcelPage, ParcelStatus, StatusSummary } from "../types";

// "/api" is proxied to the backend by nginx (Docker) or by Vite (npm run dev).
const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "/api";

/** Error carrying the API's { code, message, errors } body. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fieldErrors: FieldError[] = [],
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<{ data: T; response: Response }> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the server. Check that the backend is running.");
  }

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      response.status,
      body?.code ?? "UNKNOWN_ERROR",
      body?.message ?? `Request failed (${response.status})`,
      body?.errors ?? [],
    );
  }
  return { data: body as T, response };
}

export async function listParcels(
  params: { page: number; pageSize: number; status?: ParcelStatus | ""; search?: string },
  signal?: AbortSignal,
): Promise<ParcelPage> {
  const query = new URLSearchParams({ page: String(params.page), page_size: String(params.pageSize) });
  if (params.status) query.set("status", params.status);
  if (params.search?.trim()) query.set("search", params.search.trim());
  return (await request<ParcelPage>(`/parcels?${query}`, { signal })).data;
}

/** Number of parcels per status for the filter chips (same search, no status filter). */
export async function getStatusSummary(search: string, signal?: AbortSignal): Promise<StatusSummary> {
  const query = new URLSearchParams();
  if (search.trim()) query.set("search", search.trim());
  return (await request<StatusSummary>(`/parcels/summary?${query}`, { signal })).data;
}

export async function getParcel(id: number): Promise<{ parcel: Parcel; cache: string | null }> {
  const { data, response } = await request<Parcel>(`/parcels/${id}`);
  return { parcel: data, cache: response.headers.get("X-Cache") };
}

export async function createParcel(input: ParcelInput): Promise<Parcel> {
  return (await request<Parcel>("/parcels", { method: "POST", body: JSON.stringify(input) })).data;
}

export async function updateParcelStatus(id: number, status: ParcelStatus): Promise<Parcel> {
  return (
    await request<Parcel>(`/parcels/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) })
  ).data;
}
