// lib/checkout-validation.ts
// یک منبع واحد برای اعتبارسنجی: هم در فرم صفحه‌ی سبد (کلاینت) و هم در /api/order (سرور) استفاده می‌شود.
// سرور مرجع نهایی است؛ اعتبارسنجی کلاینت فقط برای تجربه‌ی بهتر کاربر است.
import { parsePhoneNumberFromString } from "libphonenumber-js/max";

export const DEFAULT_PHONE_REGION = "AF"; // شماره‌های بدون + با این کشور تفسیر می‌شوند

export interface CheckoutFormValues {
  phone: string;
  address: string;
  note: string;
}

export type CheckoutErrors = Partial<Record<keyof CheckoutFormValues, string>>;

export type CheckoutValidation =
  | { ok: true; value: CheckoutFormValues }
  | { ok: false; errors: CheckoutErrors };

export function validateCheckout(input: Partial<CheckoutFormValues>): CheckoutValidation {
  const errors: CheckoutErrors = {};

  const rawPhone = String(input.phone ?? "").trim();
  let phone = "";
  if (!rawPhone) {
    errors.phone = "Phone number is required.";
  } else {
    const parsed = parsePhoneNumberFromString(rawPhone, DEFAULT_PHONE_REGION);
    if (!parsed || !parsed.isValid()) {
      errors.phone = "Invalid phone number.";
    } else {
      phone = parsed.number; // E.164، مثلاً +93771234567
    }
  }

  const address = String(input.address ?? "").replace(/\s+/g, " ").trim();
  if (!address) errors.address = "Delivery address is required.";
  else if (address.length < 10) errors.address = "Please enter a complete address (at least 10 characters).";
  else if (address.length > 300) errors.address = "Address is too long (max 300 characters).";

  const note = String(input.note ?? "").trim();
  if (note.length > 200) errors.note = "Note must be at most 200 characters.";

  if (Object.keys(errors).length) return { ok: false, errors };
  return { ok: true, value: { phone, address, note } };
}
