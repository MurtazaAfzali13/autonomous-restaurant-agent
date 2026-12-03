import { NextResponse } from "next/server";
import { supabase, getUserId } from "@/lib/cart-server";
import { validateCheckout } from "@/lib/checkout-validation";

export const dynamic = "force-dynamic";

/**
 * ثبت سفارش از سبد خرید ذخیره‌شده در دیتابیس.
 * - هویت از نشست سرور می‌آید (نه از body).
 * - قیمت‌ها و آیتم‌ها از دیتابیس خوانده می‌شوند؛ items/price ارسالی کلاینت نادیده گرفته می‌شود.
 * - تلفن/آدرس سمت سرور اعتبارسنجی می‌شود (۴۲۲ + errors برای هر فیلد).
 */
export async function POST(req: Request) {
  const userId = await getUserId();
  if (!userId) {
    return NextResponse.json({ success: false, error: "Unauthorized" }, { status: 401 });
  }

  const body = await req.json().catch(() => null);
  if (!body || typeof body !== "object") {
    return NextResponse.json({ success: false, error: "Invalid payload" }, { status: 400 });
  }

  const result = validateCheckout({
    phone: body.phone,
    address: body.address,
    note: body.note,
  });
  if (!result.ok) {
    return NextResponse.json({ success: false, errors: result.errors }, { status: 422 });
  }
  const { phone, address, note } = result.value;

  // نام و ایمیل از جدول users (قابل اعتماد)، نه از body
  const { data: user } = await supabase
    .from("users")
    .select("email, firstname, lastname")
    .eq("id", userId)
    .maybeSingle();
  if (!user?.email) {
    return NextResponse.json({ success: false, error: "User not found" }, { status: 401 });
  }
  const customerName = `${user.firstname ?? ""} ${user.lastname ?? ""}`.trim() || "Customer";

  // همان Postgres function اتمی که چت‌بات هم استفاده می‌کند: سفارش را از سبد فعال می‌سازد.
  const { data, error } = await supabase.rpc("create_order_from_cart", {
    p_user_id: userId,
    p_customer_name: customerName,
    p_customer_email: user.email,
  });

  if (error) {
    if (String(error.message).includes("empty_cart")) {
      return NextResponse.json({ success: false, error: "Your cart is empty." }, { status: 409 });
    }
    console.error("create_order_from_cart failed:", error);
    return NextResponse.json(
      { success: false, error: "Could not place your order. Please try again." },
      { status: 500 }
    );
  }

  const order = Array.isArray(data) ? data[0] : data;
  if (!order?.id) {
    console.error("create_order_from_cart returned no order:", data);
    return NextResponse.json(
      { success: false, error: "Could not place your order. Please try again." },
      { status: 500 }
    );
  }

  // سفارش ساخته شده؛ شکست ذخیره‌ی جزئیات نباید کاربر را به «ثبت نشد» برساند (فقط لاگ می‌شود).
  const { error: detailsError } = await supabase
    .from("orders")
    .update({ phone, delivery_address: address, delivery_note: note || null })
    .eq("id", order.id)
    .eq("user_id", userId);
  if (detailsError) {
    console.error(`order ${order.id} created but delivery details were not saved:`, detailsError);
  }

  return NextResponse.json({ success: true, orderId: order.id });
}
