import { PARCEL_STATUSES, type ParcelPage, type ParcelStatus, type StatusSummary } from "../types";
import { pageNumbers } from "../urlState";
import { formatDate } from "../utils";
import { StatusBadge } from "./StatusBadge";

interface Props {
  data: ParcelPage | null;
  summary: StatusSummary | null;
  loading: boolean;
  error: string | null;
  statusFilter: ParcelStatus | "";
  search: string;
  selectedId: number | null;
  onStatusFilterChange: (status: ParcelStatus | "") => void;
  onSearchChange: (search: string) => void;
  onPageChange: (page: number) => void;
  onSelect: (id: number) => void;
  onRetry: () => void;
}

export function ParcelTable(props: Props) {
  const { data, summary, loading, error, statusFilter, search, selectedId } = props;
  const page = data?.page ?? 1;
  const totalPages = data?.total_pages ?? 0;
  const hasFilter = statusFilter !== "" || search.trim() !== "";

  // Chips double as the status filter and show how many parcels each status has.
  const chips: { value: ParcelStatus | ""; label: string; count?: number }[] = [
    { value: "", label: "All", count: summary?.total },
    ...PARCEL_STATUSES.map((s) => ({ value: s, label: s, count: summary?.counts[s] })),
  ];

  return (
    <section className="card">
      <div className="toolbar">
        <h2>Parcels</h2>
        <input
          type="search"
          className="search"
          placeholder="Search tracking no., sender, receiver…"
          value={search}
          onChange={(e) => props.onSearchChange(e.target.value)}
          aria-label="Search parcels"
        />
      </div>

      <div className="chips" role="group" aria-label="Filter by status">
        {chips.map((c) => (
          <button
            key={c.value || "all"}
            className={`chip ${c.value ? `chip-${c.value.toLowerCase()}` : ""} ${statusFilter === c.value ? "active" : ""}`}
            aria-pressed={statusFilter === c.value}
            onClick={() => props.onStatusFilterChange(c.value)}
          >
            {c.label} <span className="chip-count">{c.count ?? "–"}</span>
          </button>
        ))}
        {hasFilter && (
          <button
            className="link clear"
            onClick={() => {
              props.onSearchChange("");
              props.onStatusFilterChange("");
            }}
          >
            Clear filters
          </button>
        )}
      </div>

      {error ? (
        <div className="state state-error">
          <p>{error}</p>
          <button className="btn" onClick={props.onRetry}>
            Try again
          </button>
        </div>
      ) : (
        <div className={`table-wrap ${loading ? "is-loading" : ""}`} aria-busy={loading}>
          {loading && <div className="loading-bar" />}
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Tracking no.</th>
                <th>Sender</th>
                <th>Receiver</th>
                <th>Destination</th>
                <th>Status</th>
                <th>Updated</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {data?.items.map((p) => (
                <tr key={p.id} className={p.id === selectedId ? "selected" : ""}>
                  <td>{p.id}</td>
                  <td className="mono">{p.tracking_number}</td>
                  <td>{p.sender_name}</td>
                  <td>{p.receiver_name}</td>
                  <td className="truncate" title={p.destination}>
                    {p.destination}
                  </td>
                  <td>
                    <StatusBadge status={p.status} />
                  </td>
                  <td className="nowrap">{formatDate(p.updated_at)}</td>
                  <td>
                    <button className="btn btn-small" onClick={() => props.onSelect(p.id)}>
                      {p.allowed_next_statuses.length ? "Update status" : "View"}
                    </button>
                  </td>
                </tr>
              ))}
              {data && data.items.length === 0 && (
                <tr>
                  <td colSpan={8} className="state">
                    {hasFilter ? "No parcels match these filters." : "No parcels yet. Create one with the form."}
                  </td>
                </tr>
              )}
              {!data && loading && (
                <tr>
                  <td colSpan={8} className="state">
                    Loading…
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}

      <div className="pagination">
        <span className="muted">
          {totalPages > 1 && `Page ${page} of ${totalPages} — `}
          {data?.total ?? 0} parcel{data?.total === 1 ? "" : "s"}
        </span>
        {totalPages > 1 && (
          <div className="pages">
            <button className="btn" disabled={loading || page <= 1} onClick={() => props.onPageChange(page - 1)}>
              ← Prev
            </button>
            {pageNumbers(page, totalPages).map((n, i) =>
              n === "…" ? (
                <span key={`gap-${i}`} className="muted">
                  …
                </span>
              ) : (
                <button
                  key={n}
                  className={`btn page-btn ${n === page ? "btn-primary" : ""}`}
                  aria-current={n === page ? "page" : undefined}
                  disabled={loading}
                  onClick={() => props.onPageChange(n)}
                >
                  {n}
                </button>
              ),
            )}
            <button
              className="btn"
              disabled={loading || page >= totalPages}
              onClick={() => props.onPageChange(page + 1)}
            >
              Next →
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
