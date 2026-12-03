// components/chat-widget/CheckoutConfirmCard.tsx
"use client";

import { useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import type { CheckoutDetails, CheckoutField, CheckoutInterruptData, FieldErrors } from "./types";

interface Props {
  data: CheckoutInterruptData;
  /** خطاهای فیلدها را برمی‌گرداند (اگر سرور رد کرد) یا null در موفقیت. */
  onConfirm: (details: CheckoutDetails) => Promise<FieldErrors | null>;
  onCancel: () => void;
  disabled?: boolean;
}

// برای تاییدیه‌های قدیمیِ مانده در checkpointer که فیلد ندارند
const DEFAULT_FIELDS: CheckoutField[] = [
  { name: "phone", label: "Phone number", type: "tel", required: true },
  { name: "address", label: "Delivery address", type: "textarea", required: true },
  { name: "note", label: "Note (optional)", type: "text", required: false },
];

const inputBase =
  "w-full rounded-lg border bg-white px-3 py-2 text-sm text-stone-800 placeholder:text-stone-400 focus:outline-none focus:ring-1 disabled:opacity-50";

export function CheckoutConfirmCard({ data, onConfirm, onCancel, disabled }: Props) {
  const items = data.summary.split("\n").filter(Boolean);
  const fields = data.fields?.length ? data.fields : DEFAULT_FIELDS;

  const [values, setValues] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<FieldErrors>({});

  const setValue = (name: string, value: string) => {
    setValues((p) => ({ ...p, [name]: value }));
    if (errors[name]) {
      setErrors((prev) => {
        const next = { ...prev };
        delete next[name];
        return next;
      });
    }
  };

  const submit = async () => {
    // فقط الزامی‌بودن اینجا چک می‌شود؛ اعتبار واقعی شماره/آدرس را سرور تعیین می‌کند.
    const local: FieldErrors = {};
    for (const f of fields) {
      if (f.required && !(values[f.name] ?? "").trim()) local[f.name] = "This field is required.";
    }
    if (Object.keys(local).length) {
      setErrors(local);
      return;
    }
    const serverErrors = await onConfirm({
      phone: (values.phone ?? "").trim(),
      address: (values.address ?? "").trim(),
      note: (values.note ?? "").trim(),
    });
    if (serverErrors) setErrors(serverErrors);
  };

  return (
    <div className="w-full max-w-[90%] rounded-2xl border border-orange-300 bg-white p-4 shadow-lg shadow-orange-900/10">
      <div className="mb-2 flex items-center gap-2 text-xs font-medium text-orange-600">
        <span className="h-1.5 w-1.5 rounded-full bg-orange-500" />
        Confirmation required to place order
      </div>

      <ul className="mb-3 space-y-1 text-sm text-stone-700">
        {items.map((line, idx) => (
          <li key={idx}>{line.replace(/^-\s*/, "")}</li>
        ))}
      </ul>

      <div className="mb-3 flex items-center justify-between border-t border-orange-100 pt-2 text-sm font-semibold text-stone-900">
        <span>Total</span>
        <span>${data.total}</span>
      </div>

      {/* Delivery details */}
      <div className="mb-4 space-y-3 border-t border-orange-100 pt-3">
        {fields.map((f) => {
          const err = errors[f.name];
          const cls = `${inputBase} ${
            err
              ? "border-red-400 focus:border-red-500 focus:ring-red-500"
              : "border-stone-300 focus:border-orange-400 focus:ring-orange-400"
          }`;
          const id = `checkout-${f.name}`;
          return (
            <div key={f.name}>
              <label htmlFor={id} className="mb-1 block text-xs font-medium text-stone-600">
                {f.label}
                {f.required && <span className="text-red-500"> *</span>}
              </label>
              {f.type === "textarea" ? (
                <textarea
                  id={id}
                  rows={2}
                  value={values[f.name] ?? ""}
                  onChange={(e) => setValue(f.name, e.target.value)}
                  disabled={disabled}
                  autoComplete="street-address"
                  placeholder="City, street, house number, landmark"
                  aria-invalid={!!err}
                  className={`${cls} resize-none`}
                />
              ) : (
                <input
                  id={id}
                  type={f.type}
                  dir="ltr"
                  value={values[f.name] ?? ""}
                  onChange={(e) => setValue(f.name, e.target.value)}
                  disabled={disabled}
                  autoComplete={f.type === "tel" ? "tel" : "off"}
                  placeholder={f.type === "tel" ? "+93 7X XXX XXXX" : ""}
                  aria-invalid={!!err}
                  className={cls}
                />
              )}
              {err && (
                <p role="alert" className="mt-1 text-xs text-red-600">
                  {err}
                </p>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex gap-2">
        <button
          onClick={() => void submit()}
          disabled={disabled}
          className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-500 px-3 py-2 text-sm font-medium text-white transition hover:bg-emerald-600 disabled:opacity-50"
        >
          <CheckCircle2 className="h-4 w-4" />
          Confirm & Submit
        </button>
        <button
          onClick={onCancel}
          disabled={disabled}
          className="flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-stone-300 px-3 py-2 text-sm font-medium text-stone-600 transition hover:bg-stone-100 disabled:opacity-50"
        >
          <XCircle className="h-4 w-4" />
          Cancel
        </button>
      </div>
    </div>
  );
}
