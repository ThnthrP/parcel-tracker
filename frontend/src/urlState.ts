import { PARCEL_STATUSES, type ParcelStatus } from "./types";

/** List state kept in the address bar (?status=PACKED&search=th&page=2),
 *  so refresh, back/forward and a shared link keep the same view. */
export interface ListState {
  page: number;
  status: ParcelStatus | "";
  search: string;
}

export function readListState(): ListState {
  const q = new URLSearchParams(window.location.search);
  const status = q.get("status") ?? "";
  const page = Number(q.get("page"));
  return {
    status: (PARCEL_STATUSES as readonly string[]).includes(status) ? (status as ParcelStatus) : "",
    search: q.get("search") ?? "",
    page: Number.isInteger(page) && page > 0 ? page : 1,
  };
}

export function writeListState({ page, status, search }: ListState): void {
  const q = new URLSearchParams();
  if (status) q.set("status", status);
  if (search.trim()) q.set("search", search.trim());
  if (page > 1) q.set("page", String(page));
  const url = `${window.location.pathname}${q.size ? `?${q}` : ""}`;
  // replaceState: typing in the search box should not add a history entry per key.
  window.history.replaceState(null, "", url);
}

/** Page buttons with gaps: 1 … 4 5 [6] 7 8 … 20 (same idea as getPageNumbers in MMS). */
export function pageNumbers(current: number, total: number): (number | "…")[] {
  const out: (number | "…")[] = [];
  let last = 0;
  for (let i = 1; i <= total; i++) {
    if (i !== 1 && i !== total && Math.abs(i - current) > 2) continue;
    if (last && i - last === 2) out.push(last + 1); // a gap of one page: show the page, not "…"
    else if (last && i - last > 2) out.push("…");
    out.push(i);
    last = i;
  }
  return out;
}
