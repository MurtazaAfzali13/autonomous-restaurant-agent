// lib/backend-client.ts  (فقط در کامپوننت‌های 'use client' استفاده شود)
import type {
  ChatApiResponse,
  ChatHistoryResponse,
  CheckoutDetails,
} from "@/components/chat-widget/types";

const BACKEND_URL = process.env.NEXT_PUBLIC_CHAT_API_URL ?? "http://127.0.0.1:8000";

let cached: { token: string; expiresAt: number } | null = null;

/** قبل از signOut() صدا بزنید تا توکن کاربر قبلی برای کاربر بعدی استفاده نشود. */
export function resetBackendToken() {
  cached = null;
}

async function getToken(forceRefresh = false): Promise<string> {
  if (!forceRefresh && cached && cached.expiresAt - Date.now() > 30_000) {
    return cached.token;
  }
  const res = await fetch("/api/chat-token", { cache: "no-store" });
  if (!res.ok) {
    cached = null;
    throw new Error(res.status === 401 ? "NOT_LOGGED_IN" : "TOKEN_ERROR");
  }
  const { token, expiresIn } = await res.json();
  cached = { token, expiresAt: Date.now() + expiresIn * 1000 };
  return token;
}

export async function backendFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const doFetch = async (token: string) =>
    fetch(`${BACKEND_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
        Authorization: `Bearer ${token}`,
      },
    });

  let res = await doFetch(await getToken());
  if (res.status === 401) {
    // احتمالاً منقضی شده؛ یک بار با توکن تازه تلاش کن
    res = await doFetch(await getToken(true));
  }
  return res;
}

export type ChatReply = ChatApiResponse;

export class DailyLimitError extends Error {}

/** خطای اعتبارسنجی فیلدهای فرم (۴۲۲ با detail.errors از بک‌اند). */
export class FieldValidationError extends Error {
  constructor(public errors: Record<string, string>) {
    super("VALIDATION");
  }
}

// detail در FastAPI گاهی رشته است و در خطای 422 آرایه‌ای از آبجکت‌ها؛ هر دو را به متن خوانا تبدیل می‌کنیم.
function detailToText(detail: unknown, status: number): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).join(".")}: ${d.msg ?? "invalid"}`)
      .join("; ");
  }
  return `Server error (${status})`;
}

async function readError(res: Response): Promise<string> {
  const body = await res.json().catch(() => null);
  return detailToText(body?.detail, res.status);
}

export async function sendChat(
  message: string,
  resume = false,
  details?: CheckoutDetails
): Promise<ChatReply> {
  // عمداً user_id / name / email نمی‌فرستیم؛ هویت از توکن است.
  const res = await backendFetch("/chat", {
    method: "POST",
    body: JSON.stringify({ message, resume, ...(details ? { details } : {}) }),
  });

  if (res.status === 429) throw new DailyLimitError((await res.json()).detail);

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    // ۴۲۲ ی خودِ ما: { detail: { errors: { phone: "...", address: "..." } } }
    const fieldErrors = body?.detail?.errors;
    if (res.status === 422 && fieldErrors && typeof fieldErrors === "object") {
      throw new FieldValidationError(fieldErrors as Record<string, string>);
    }
    throw new Error(detailToText(body?.detail, res.status));
  }
  return res.json();
}

/** گفتگوی ذخیره‌شده‌ی کاربر (برای ادامه‌ی گفتگو بعد از بستن تب یا ری‌استارت). */
export async function fetchHistory(): Promise<ChatHistoryResponse> {
  const res = await backendFetch("/chat/history");
  if (!res.ok) throw new Error(await readError(res));
  return res.json();
}

/** «گفتگوی جدید»: حافظه‌ی چت پاک می‌شود؛ سبد، رزرو و سهمیه‌ی روزانه دست‌نخورده می‌مانند. */
export async function deleteHistory(): Promise<void> {
  const res = await backendFetch("/chat/history", { method: "DELETE" });
  if (!res.ok) throw new Error(await readError(res));
}
