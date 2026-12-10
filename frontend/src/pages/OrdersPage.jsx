import { useEffect, useState } from "react";
import { Link } from "react-router";
import { FiRefreshCw } from "react-icons/fi";
import { apiRequest, formatVnd } from "../api/client";
import { CopyIdButton } from "../components/CopyIdButton";

export function OrdersPage() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [lastRequestId, setLastRequestId] = useState("");

  const fetchOrders = async () => {
    setLoading(true);
    const res = await apiRequest("/api/orders");
    if (res.ok && res.data?.orders) {
      setOrders(res.data.orders);
      setLastRequestId(res.requestId);
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchOrders();
  }, []);

  return (
    <div className="w-full px-4 py-8 sm:px-8 lg:px-14">
      <div className="flex flex-col justify-between gap-4 border-b border-zinc-200/80 pb-4 sm:flex-row sm:items-end dark:border-zinc-800">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Tra cứu Đơn hàng
          </h1>
          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
            Theo dõi trạng thái xử lý và mã tham chiếu hỗ trợ khách hàng
          </p>
        </div>

        <div className="flex items-center gap-2">
          {lastRequestId && <CopyIdButton requestId={lastRequestId} compact />}
          <button
            type="button"
            onClick={fetchOrders}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3.5 py-2 text-xs font-medium text-zinc-700 transition hover:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
          >
            <FiRefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Làm mới</span>
          </button>
        </div>
      </div>

      <div className="mt-6 overflow-hidden rounded-xl border border-zinc-200/90 bg-white dark:border-zinc-800 dark:bg-[#14161A]">
        {loading ? (
          <div className="divide-y divide-zinc-100 p-4 dark:divide-zinc-800">
            {[1, 2, 3, 4].map((row) => (
              <div key={row} className="flex animate-pulse items-center justify-between gap-4 py-3.5">
                <div className="h-4 w-24 rounded bg-zinc-200 dark:bg-zinc-800" />
                <div className="h-4 w-32 rounded bg-zinc-100 dark:bg-zinc-800/70" />
                <div className="h-4 w-28 rounded bg-zinc-100 dark:bg-zinc-800/70" />
                <div className="h-4 w-20 rounded bg-zinc-200 dark:bg-zinc-800" />
                <div className="h-6 w-36 rounded bg-zinc-100 dark:bg-zinc-800/70" />
              </div>
            ))}
          </div>
        ) : orders.length === 0 ? (
          <div className="p-12 text-center">
            <p className="text-sm text-zinc-500 dark:text-zinc-400">
              Chưa có đơn hàng nào được ghi nhận trong phiên này.
            </p>
            <Link
              to="/"
              className="mt-4 inline-flex rounded-lg bg-zinc-900 px-4 py-2 text-xs font-medium text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
            >
              Về trang sản phẩm
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 bg-[#FAF9F7] text-[11px] font-semibold uppercase tracking-wider text-zinc-500 dark:border-zinc-800 dark:bg-zinc-900/60 dark:text-zinc-400">
                <tr>
                  <th className="px-4 py-3">Mã đơn</th>
                  <th className="px-4 py-3">Khách hàng</th>
                  <th className="px-4 py-3">Thẻ thanh toán</th>
                  <th className="px-4 py-3">Tổng tiền</th>
                  <th className="px-4 py-3">Trạng thái</th>
                  <th className="px-4 py-3">Mã tra cứu</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {orders.map((ord) => (
                  <tr
                    key={`${ord.order_id}-${ord.request_id}`}
                    className="hover:bg-[#FAF9F7]/70 dark:hover:bg-zinc-900/40"
                  >
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-zinc-950 dark:text-white">
                      {ord.order_id}
                    </td>
                    <td className="px-4 py-3 text-zinc-700 dark:text-zinc-300">
                      {ord.customer_name}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-zinc-500 dark:text-zinc-400">
                      {ord.card_masked}
                    </td>
                    <td className="px-4 py-3 font-semibold tabular-nums text-zinc-950 dark:text-white">
                      {formatVnd(ord.amount)}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium ${
                          ord.status === "created"
                            ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                            : "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300"
                        }`}
                      >
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${
                            ord.status === "created" ? "bg-emerald-500" : "bg-rose-500"
                          }`}
                        />
                        {ord.status === "created" ? "Thành công" : "Gián đoạn"}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <CopyIdButton requestId={ord.request_id} compact />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
