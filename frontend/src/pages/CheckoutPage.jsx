import { useState } from "react";
import { Link } from "react-router";
import {
  FiAlertTriangle,
  FiCheckCircle,
  FiCreditCard,
  FiLock,
  FiMinus,
  FiPlus,
  FiShoppingBag,
} from "react-icons/fi";
import { toast } from "sonner";
import { apiRequest, formatVnd } from "../api/client";
import { useStore } from "../context/StoreContext";
import { CopyIdButton } from "../components/CopyIdButton";

const PAYMENT_METHODS = [
  {
    id: "card_main",
    title: "Thẻ tín dụng / Ghi nợ quốc tế",
    desc: "Visa, Mastercard, JCB · Xác nhận tức thì",
  },
  {
    id: "cod_partner",
    title: "Giao hỏa tốc từ kho đối tác",
    desc: "Xác thực tồn kho liên kho trước khi đóng gói",
  },
  {
    id: "member_wallet",
    title: "Ví thành viên NovaPay",
    desc: "Thanh toán qua mã phiên tài khoản thành viên",
  },
  {
    id: "bank_gateway_b",
    title: "Cổng thanh toán Napas 24/7",
    desc: "Chuyển mạch liên ngân hàng nội địa",
  },
];

export function CheckoutPage() {
  const { cart, cartSubtotal, updateQty, clearCart } = useStore();
  const [customerName, setCustomerName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [cardNumber, setCardNumber] = useState("");
  const [promoCode, setPromoCode] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("card_main");
  const [walletToken, setWalletToken] = useState(
    "Bearer eyJhbGciOiJIUzI1NiJ9.secretDemoToken123-expired",
  );
  const [submitting, setSubmitting] = useState(false);
  const [orderResult, setOrderResult] = useState(null);

  const fillSavedAddress = () => {
    setCustomerName("Nguyễn Văn A");
    setEmail("nguyenvana.test@example.com");
    setPhone("0987654321");
    setAddress("Km10 Nguyễn Trãi, Hà Đông, Hà Nội");
    setCardNumber("4532-1111-2222-3333");
    toast.info("Đã áp dụng thông tin giao hàng mặc định");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (cart.length === 0) return;

    setSubmitting(true);
    setOrderResult(null);

    const headers = {};
    if (paymentMethod === "member_wallet" && walletToken.trim()) {
      headers.Authorization = walletToken.trim();
    }

    const res = await apiRequest("/api/orders", {
      method: "POST",
      headers,
      body: {
        customer_name: customerName,
        email,
        phone,
        address,
        card_number: cardNumber || "4532-1111-2222-3333",
        promo_code: promoCode,
        payment_method: paymentMethod,
        partner_check: paymentMethod === "cod_partner",
        strict_validation: true,
        amount: cartSubtotal,
        items: cart.map((item) => ({
          id: item.id,
          name: item.name,
          qty: item.qty,
          price: item.price,
        })),
      },
    });

    setSubmitting(false);

    if (res.ok) {
      setOrderResult({
        success: true,
        orderId: res.data?.order_id,
        amount: res.data?.amount ?? cartSubtotal,
        discountRate: res.data?.discount_rate ?? 0,
        customerName: customerName || "Khách lẻ",
        requestId: res.requestId,
        latencyMs: res.latencyMs,
      });
      clearCart();
      toast.success(`Đặt hàng thành công (${res.data?.order_id})`);
    } else {
      setOrderResult({
        success: false,
        status: res.status,
        orderId: res.data?.order_id,
        error: res.data?.error || "Không thể xử lý giao dịch thanh toán",
        requestId: res.requestId,
        latencyMs: res.latencyMs,
      });
      toast.error(res.data?.error || "Thanh toán chưa thành công");
    }
  };

  if (orderResult?.success) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 sm:px-6">
        <div className="rounded-xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-[#14161A]">
          <div className="flex items-center gap-3 text-emerald-600 dark:text-emerald-400">
            <FiCheckCircle className="h-7 w-7" />
            <div>
              <p className="text-xs font-medium uppercase tracking-wider">Xác nhận đặt hàng</p>
              <h1 className="text-xl font-semibold text-zinc-950 dark:text-white">
                Cảm ơn {orderResult.customerName}, đơn hàng đã được ghi nhận
              </h1>
            </div>
          </div>

          <div className="mt-6 space-y-3 rounded-lg border border-zinc-200/80 bg-[#FAF9F7] p-4 text-sm dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex justify-between">
              <span className="text-zinc-500">Mã đơn hàng</span>
              <span className="font-mono font-semibold text-zinc-950 dark:text-white">
                {orderResult.orderId}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-500">Tổng thanh toán</span>
              <span className="font-semibold tabular-nums text-zinc-950 dark:text-white">
                {formatVnd(orderResult.amount)}
                {orderResult.discountRate > 0
                  ? ` (đã giảm ${Math.round(orderResult.discountRate * 100)}%)`
                  : ""}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-500">Thời gian xử lý</span>
              <span className="font-mono text-zinc-700 tabular-nums dark:text-zinc-300">
                {orderResult.latencyMs} ms
              </span>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-zinc-200 pt-3 dark:border-zinc-800">
              <span className="text-zinc-500">Mã tra cứu hỗ trợ</span>
              <CopyIdButton requestId={orderResult.requestId} />
            </div>
          </div>

          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              to="/orders"
              className="rounded-lg bg-zinc-900 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
            >
              Xem lịch sử đơn hàng
            </Link>
            <Link
              to="/"
              className="rounded-lg border border-zinc-200 px-4 py-2.5 text-sm font-medium text-zinc-700 transition hover:border-zinc-400 dark:border-zinc-700 dark:text-zinc-200"
            >
              Tiếp tục mua sắm
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="w-full px-4 py-8 sm:px-8 lg:px-14">
      <div className="mb-6 flex flex-col justify-between gap-3 border-b border-zinc-200/80 pb-4 sm:flex-row sm:items-end dark:border-zinc-800">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Giỏ hàng & Thanh toán
          </h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            Kiểm tra danh sách sản phẩm và thông tin giao nhận trước khi xác nhận
          </p>
        </div>
        <Link
          to="/"
          className="text-sm font-medium text-zinc-600 underline decoration-zinc-300 underline-offset-4 hover:text-zinc-950 dark:text-zinc-300"
        >
          ← Quay lại cửa hàng
        </Link>
      </div>

      {orderResult && !orderResult.success && (
        <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50/90 p-4 text-rose-950 dark:border-rose-500/30 dark:bg-rose-950/30 dark:text-rose-100">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div className="flex items-start gap-3">
              <FiAlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
              <div>
                <p className="text-sm font-semibold">
                  Giao dịch chưa hoàn tất (HTTP {orderResult.status})
                </p>
                <p className="mt-0.5 text-xs opacity-90">
                  {orderResult.error}. Vui lòng chọn phương thức thanh toán khác hoặc liên hệ hỗ trợ kèm mã tra cứu.
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs opacity-80">Mã tra cứu:</span>
              <CopyIdButton requestId={orderResult.requestId} compact />
            </div>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Cart */}
        <section className="lg:col-span-5">
          <div className="rounded-xl border border-zinc-200/90 bg-white p-5 dark:border-zinc-800 dark:bg-[#14161A]">
            <h2 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-zinc-700 dark:text-zinc-200">
              <FiShoppingBag className="h-4 w-4" />
              <span>Đơn hàng ({cart.length} mặt hàng)</span>
            </h2>

            {cart.length === 0 ? (
              <div className="py-10 text-center">
                <p className="text-sm text-zinc-500 dark:text-zinc-400">
                  Giỏ hàng của bạn hiện đang trống.
                </p>
                <Link
                  to="/"
                  className="mt-4 inline-flex rounded-lg bg-zinc-900 px-4 py-2 text-xs font-medium text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
                >
                  Chọn sản phẩm
                </Link>
              </div>
            ) : (
              <div className="mt-4 divide-y divide-zinc-100 dark:divide-zinc-800">
                {cart.map((item) => (
                  <div key={item.id} className="flex items-center justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-zinc-950 dark:text-white">
                        {item.name}
                      </p>
                      <p className="text-xs text-zinc-500 tabular-nums dark:text-zinc-400">
                        {formatVnd(item.price)}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => updateQty(item.id, -1)}
                        className="flex h-7 w-7 items-center justify-center rounded-md border border-zinc-200 text-zinc-600 hover:bg-zinc-100 dark:border-zinc-700 dark:text-zinc-300"
                      >
                        <FiMinus className="h-3 w-3" />
                      </button>
                      <span className="w-6 text-center text-xs font-semibold tabular-nums">
                        {item.qty}
                      </span>
                      <button
                        type="button"
                        onClick={() => updateQty(item.id, 1)}
                        className="flex h-7 w-7 items-center justify-center rounded-md border border-zinc-200 text-zinc-600 hover:bg-zinc-100 dark:border-zinc-700 dark:text-zinc-300"
                      >
                        <FiPlus className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="mt-4 border-t border-zinc-100 pt-4 dark:border-zinc-800">
              <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                Mã ưu đãi (tùy chọn)
              </label>
              <input
                type="text"
                value={promoCode}
                onChange={(e) => setPromoCode(e.target.value)}
                placeholder="Ví dụ: NOVA10"
                className="mt-1.5 w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-2 text-sm uppercase outline-none focus:border-zinc-900 focus:bg-white dark:border-zinc-700 dark:bg-zinc-900"
              />
              <div className="mt-4 flex items-center justify-between text-base font-semibold text-zinc-950 tabular-nums dark:text-white">
                <span>Tạm tính</span>
                <span>{formatVnd(cartSubtotal)}</span>
              </div>
            </div>
          </div>
        </section>

        {/* Right: Customer & Payment */}
        <section className="lg:col-span-7">
          <form
            onSubmit={handleSubmit}
            className="rounded-xl border border-zinc-200/90 bg-white p-6 dark:border-zinc-800 dark:bg-[#14161A]"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wider text-zinc-700 dark:text-zinc-200">
                <FiCreditCard className="h-4 w-4" />
                <span>Thông tin giao hàng & Thanh toán</span>
              </h2>
              <button
                type="button"
                onClick={fillSavedAddress}
                className="text-xs font-medium text-[#D94E1F] underline decoration-[#D94E1F]/40 underline-offset-4 hover:text-[#b53d14]"
              >
                Dùng địa chỉ đã lưu
              </button>
            </div>

            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                  Họ và tên
                </label>
                <input
                  type="text"
                  value={customerName}
                  onChange={(e) => setCustomerName(e.target.value)}
                  placeholder="Nguyễn Văn A"
                  className="mt-1 w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-2 text-sm outline-none focus:border-zinc-900 focus:bg-white dark:border-zinc-700 dark:bg-zinc-900"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                  Số điện thoại
                </label>
                <input
                  type="text"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="0987654321"
                  className="mt-1 w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-2 text-sm outline-none focus:border-zinc-900 focus:bg-white dark:border-zinc-700 dark:bg-zinc-900"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                  Email nhận hóa đơn điện tử
                </label>
                <input
                  type="text"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@example.com"
                  className="mt-1 w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-2 text-sm outline-none focus:border-zinc-900 focus:bg-white dark:border-zinc-700 dark:bg-zinc-900"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                  Địa chỉ giao hàng
                </label>
                <input
                  type="text"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="Số nhà, tên đường, quận/huyện, tỉnh/thành phố"
                  className="mt-1 w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-2 text-sm outline-none focus:border-zinc-900 focus:bg-white dark:border-zinc-700 dark:bg-zinc-900"
                />
              </div>
            </div>

            <div className="mt-6">
              <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                Phương thức thanh toán
              </label>
              <div className="mt-2 grid gap-2.5 sm:grid-cols-2">
                {PAYMENT_METHODS.map((pm) => (
                  <label
                    key={pm.id}
                    className={`cursor-pointer rounded-lg border p-3 transition ${
                      paymentMethod === pm.id
                        ? "border-zinc-900 bg-zinc-50 dark:border-zinc-200 dark:bg-zinc-800/70"
                        : "border-zinc-200 hover:border-zinc-300 dark:border-zinc-700"
                    }`}
                  >
                    <div className="flex items-start gap-2.5">
                      <input
                        type="radio"
                        name="paymentMethod"
                        value={pm.id}
                        checked={paymentMethod === pm.id}
                        onChange={() => setPaymentMethod(pm.id)}
                        className="mt-0.5 accent-[#D94E1F]"
                      />
                      <div>
                        <span className="block text-xs font-semibold text-zinc-900 dark:text-white">
                          {pm.title}
                        </span>
                        <span className="mt-0.5 block text-[11px] text-zinc-500 dark:text-zinc-400">
                          {pm.desc}
                        </span>
                      </div>
                    </div>
                  </label>
                ))}
              </div>
            </div>

            {paymentMethod === "member_wallet" ? (
              <div className="mt-4">
                <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                  Mã phiên ví NovaPay
                </label>
                <input
                  type="text"
                  value={walletToken}
                  onChange={(e) => setWalletToken(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-2 font-mono text-xs outline-none focus:border-zinc-900 dark:border-zinc-700 dark:bg-zinc-900"
                />
              </div>
            ) : (
              <div className="mt-4">
                <label className="block text-xs font-medium text-zinc-600 dark:text-zinc-300">
                  Số thẻ thanh toán
                </label>
                <input
                  type="text"
                  value={cardNumber}
                  onChange={(e) => setCardNumber(e.target.value)}
                  placeholder="4532-1111-2222-3333"
                  className="mt-1 w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] px-3 py-2 font-mono text-sm outline-none focus:border-zinc-900 focus:bg-white dark:border-zinc-700 dark:bg-zinc-900"
                />
              </div>
            )}

            <div className="mt-6 flex flex-col items-center justify-between gap-3 border-t border-zinc-100 pt-4 sm:flex-row dark:border-zinc-800">
              <span className="inline-flex items-center gap-1.5 text-xs text-zinc-500 dark:text-zinc-400">
                <FiLock className="h-3.5 w-3.5 text-emerald-600" />
                <span>Giao dịch được mã hóa SSL 256-bit</span>
              </span>
              <button
                type="submit"
                disabled={submitting || cart.length === 0}
                className="w-full rounded-lg bg-zinc-900 px-6 py-2.5 text-sm font-medium text-white transition hover:bg-[#D94E1F] disabled:cursor-not-allowed disabled:opacity-45 sm:w-auto dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-[#D94E1F] dark:hover:text-white"
              >
                {submitting ? "Đang xử lý thanh toán..." : "Xác nhận đặt hàng"}
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}
