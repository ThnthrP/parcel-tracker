import { useState, type FormEvent } from "react";

import { ApiError, createParcel } from "../api/client";
import type { Parcel, ParcelInput } from "../types";

const EMPTY: ParcelInput = { tracking_number: "", sender_name: "", receiver_name: "", destination: "" };

const FIELDS: { name: keyof ParcelInput; label: string; placeholder: string }[] = [
  { name: "tracking_number", label: "Tracking number", placeholder: "TH1234567890" },
  { name: "sender_name", label: "Sender name", placeholder: "Somchai Jaidee" },
  { name: "receiver_name", label: "Receiver name", placeholder: "Suda Rakdee" },
  { name: "destination", label: "Destination", placeholder: "99/1 Sukhumvit Rd, Bangkok 10110" },
];

type Errors = Partial<Record<keyof ParcelInput, string>>;

function validate(values: ParcelInput): Errors {
  const errors: Errors = {};
  for (const { name, label } of FIELDS) {
    if (!values[name].trim()) errors[name] = `${label} is required`;
  }
  const tn = values.tracking_number.trim();
  if (tn && !/^[A-Za-z0-9-]{3,50}$/.test(tn)) {
    errors.tracking_number = "3–50 characters: letters, numbers or -";
  }
  return errors;
}

interface Props {
  onCreated: (parcel: Parcel) => void;
  onError: (message: string) => void;
}

export function CreateParcelForm({ onCreated, onError }: Props) {
  const [values, setValues] = useState<ParcelInput>(EMPTY);
  const [errors, setErrors] = useState<Errors>({});
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    // Checked here for quick feedback; the API checks again (source of truth).
    const clientErrors = validate(values);
    setErrors(clientErrors);
    if (Object.keys(clientErrors).length) return;

    setSubmitting(true);
    try {
      const parcel = await createParcel(values);
      setValues(EMPTY);
      onCreated(parcel);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.code === "DUPLICATE_TRACKING_NUMBER") {
          setErrors({ tracking_number: err.message });
        } else if (err.fieldErrors.length) {
          const serverErrors: Errors = {};
          for (const fe of err.fieldErrors) {
            if (fe.field) serverErrors[fe.field as keyof ParcelInput] = fe.message;
          }
          setErrors(serverErrors);
        }
        onError(err.message);
      } else {
        onError("Unexpected error while creating the parcel.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form className="card form" onSubmit={handleSubmit} noValidate>
      <h2>New parcel</h2>
      {FIELDS.map(({ name, label, placeholder }) => (
        <label key={name} className="field">
          <span>{label}</span>
          <input
            name={name}
            value={values[name]}
            placeholder={placeholder}
            disabled={submitting}
            aria-invalid={!!errors[name]}
            onChange={(e) => {
              setValues((v) => ({ ...v, [name]: e.target.value }));
              if (errors[name]) setErrors((er) => ({ ...er, [name]: undefined }));
            }}
          />
          {errors[name] && <small className="field-error">{errors[name]}</small>}
        </label>
      ))}
      <p className="hint">New parcels always start as PENDING.</p>
      <button type="submit" className="btn btn-primary" disabled={submitting}>
        {submitting ? "Creating…" : "Create parcel"}
      </button>
    </form>
  );
}
