import { useCallback, useEffect, useState } from "react";

import { ApiError, getParcel, updateParcelStatus } from "../api/client";
import type { Parcel, ParcelStatus } from "../types";
import { formatDate } from "../utils";
import { StatusBadge } from "./StatusBadge";

interface Props {
  parcelId: number;
  onClose: () => void;
  onUpdated: (parcel: Parcel) => void;
  onError: (message: string) => void;
}

/** Shows one parcel (GET /parcels/:id, cached in Redis) and the buttons to change its status. */
export function ParcelDetail({ parcelId, onClose, onUpdated, onError }: Props) {
  const [parcel, setParcel] = useState<Parcel | null>(null);
  const [cache, setCache] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState<ParcelStatus | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const result = await getParcel(parcelId);
      setParcel(result.parcel);
      setCache(result.cache);
    } catch (err) {
      setLoadError(err instanceof ApiError ? err.message : "Could not load the parcel.");
    } finally {
      setLoading(false);
    }
  }, [parcelId]);

  useEffect(() => {
    setParcel(null);
    load();
  }, [load]);

  async function changeStatus(target: ParcelStatus) {
    if (!parcel) return;
    if (target === "CANCELLED" && !window.confirm(`Cancel parcel ${parcel.tracking_number}? This cannot be undone.`)) {
      return;
    }
    setSaving(target);
    try {
      const updated = await updateParcelStatus(parcel.id, target);
      setParcel(updated);
      setCache(null);
      onUpdated(updated);
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "Could not update the status.");
      // The status may have changed elsewhere; show the latest data.
      if (err instanceof ApiError && err.status === 409) load();
    } finally {
      setSaving(null);
    }
  }

  return (
    <aside className="card detail" aria-busy={loading}>
      <div className="toolbar">
        <h2>Parcel #{parcelId}</h2>
        <button className="btn btn-small" onClick={onClose} aria-label="Close details">
          Close
        </button>
      </div>

      {loading && !parcel && <p className="state">Loading…</p>}
      {loadError && (
        <div className="state state-error">
          <p>{loadError}</p>
          <button className="btn" onClick={load}>
            Try again
          </button>
        </div>
      )}

      {parcel && (
        <>
          <dl className="details">
            <dt>Tracking no.</dt>
            <dd className="mono">{parcel.tracking_number}</dd>
            <dt>Sender</dt>
            <dd>{parcel.sender_name}</dd>
            <dt>Receiver</dt>
            <dd>{parcel.receiver_name}</dd>
            <dt>Destination</dt>
            <dd>{parcel.destination}</dd>
            <dt>Status</dt>
            <dd>
              <StatusBadge status={parcel.status} />
            </dd>
            <dt>Created</dt>
            <dd>{formatDate(parcel.created_at)}</dd>
            <dt>Updated</dt>
            <dd>{formatDate(parcel.updated_at)}</dd>
          </dl>
          {cache && (
            <p className="hint" title="X-Cache header from GET /parcels/:id">
              Loaded from {cache === "HIT" ? "Redis cache (HIT)" : "PostgreSQL (cache MISS)"}{" "}
              <button className="link" onClick={load} disabled={loading}>
                reload
              </button>
            </p>
          )}

          <h3>Change status</h3>
          {parcel.allowed_next_statuses.length === 0 ? (
            <p className="hint">{parcel.status} is a final status. It can no longer change.</p>
          ) : (
            <div className="actions">
              {parcel.allowed_next_statuses.map((s) => (
                <button
                  key={s}
                  className={`btn ${s === "CANCELLED" ? "btn-danger" : "btn-primary"}`}
                  disabled={saving !== null}
                  onClick={() => changeStatus(s)}
                >
                  {saving === s ? "Saving…" : s === "CANCELLED" ? "Cancel parcel" : `Mark as ${s}`}
                </button>
              ))}
            </div>
          )}
        </>
      )}
    </aside>
  );
}
