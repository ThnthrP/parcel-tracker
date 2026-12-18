import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, getStatusSummary, listParcels } from "./api/client";
import { CreateParcelForm } from "./components/CreateParcelForm";
import { ParcelDetail } from "./components/ParcelDetail";
import { ParcelTable } from "./components/ParcelTable";
import { Toasts, type Toast } from "./components/Toasts";
import type { ParcelPage, ParcelStatus, StatusSummary } from "./types";
import { readListState, writeListState } from "./urlState";

const PAGE_SIZE = 10;
const SEARCH_DELAY_MS = 300;

export default function App() {
  const [initial] = useState(readListState); // from the address bar, once
  const [page, setPage] = useState(initial.page);
  const [statusFilter, setStatusFilter] = useState<ParcelStatus | "">(initial.status);
  const [searchInput, setSearchInput] = useState(initial.search); // what the user types
  const [search, setSearch] = useState(initial.search); // what is sent, after a short pause
  const [data, setData] = useState<ParcelPage | null>(null);
  const [summary, setSummary] = useState<StatusSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const toastId = useRef(0);

  const notify = useCallback((kind: Toast["kind"], message: string) => {
    const id = ++toastId.current;
    setToasts((t) => [...t, { id, kind, message }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), kind === "error" ? 6000 : 3500);
  }, []);

  const reload = () => setReloadKey((k) => k + 1);

  // Wait until the user stops typing before searching (one request, not one per key).
  useEffect(() => {
    if (searchInput === search) return;
    const timer = setTimeout(() => {
      setSearch(searchInput);
      setPage(1); // a new search starts from the first page
    }, SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [searchInput, search]);

  // Keep the address bar in step with the list.
  useEffect(() => {
    writeListState({ page, status: statusFilter, search });
  }, [page, statusFilter, search]);

  // Load the page and the status counts together. The AbortController drops an
  // older request if the user clicks faster than the API answers.
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    Promise.all([
      listParcels({ page, pageSize: PAGE_SIZE, status: statusFilter, search }, controller.signal),
      getStatusSummary(search, controller.signal),
    ])
      .then(([result, counts]) => {
        setSummary(counts);
        // Past the last page (e.g. an old link or the last item moved away): step back.
        if (result.total_pages > 0 && page > result.total_pages) {
          setPage(result.total_pages);
          return;
        }
        setData(result);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err instanceof ApiError ? err.message : "Could not load parcels.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [page, statusFilter, search, reloadKey]);

  return (
    <div className="app">
      <header className="header">
        <h1>📦 Parcel Tracker</h1>
        <a href="/api/docs" target="_blank" rel="noreferrer">
          API docs (Swagger)
        </a>
      </header>

      <main className="layout">
        <div className="side">
          <CreateParcelForm
            onCreated={(p) => {
              notify("success", `Parcel ${p.tracking_number} created.`);
              // Show the new parcel: clear filters and go to page 1 (newest first).
              setStatusFilter("");
              setSearchInput("");
              setSearch("");
              setPage(1);
              reload();
              setSelectedId(p.id);
            }}
            onError={(m) => notify("error", m)}
          />
          {selectedId !== null && (
            <ParcelDetail
              parcelId={selectedId}
              onClose={() => setSelectedId(null)}
              onUpdated={(p) => {
                notify("success", `Parcel ${p.tracking_number} is now ${p.status}.`);
                reload();
              }}
              onError={(m) => notify("error", m)}
            />
          )}
        </div>

        <ParcelTable
          data={data}
          summary={summary}
          loading={loading}
          error={error}
          statusFilter={statusFilter}
          search={searchInput}
          selectedId={selectedId}
          onStatusFilterChange={(s) => {
            setStatusFilter(s);
            setPage(1);
          }}
          onSearchChange={setSearchInput}
          onPageChange={setPage}
          onSelect={setSelectedId}
          onRetry={reload}
        />
      </main>

      <Toasts toasts={toasts} onClose={(id) => setToasts((t) => t.filter((x) => x.id !== id))} />
    </div>
  );
}
