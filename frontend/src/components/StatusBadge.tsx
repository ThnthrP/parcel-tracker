import type { ParcelStatus } from "../types";

export function StatusBadge({ status }: { status: ParcelStatus }) {
  return <span className={`badge badge-${status.toLowerCase()}`}>{status}</span>;
}
