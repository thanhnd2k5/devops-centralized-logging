import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router";
import { Toaster } from "sonner";
import { StoreProvider } from "./context/StoreContext";
import { Navbar } from "./components/Navbar";
import { StorePage } from "./pages/StorePage";
import { CheckoutPage } from "./pages/CheckoutPage";
import { OrdersPage } from "./pages/OrdersPage";
import { OpsPage } from "./pages/OpsPage";

export default function App() {
  return (
    <StoreProvider>
      <BrowserRouter basename="/web">
        <div className="flex min-h-screen flex-col bg-[#FAF9F7] text-zinc-900 transition-colors dark:bg-[#0C0D10] dark:text-zinc-100">
          <Navbar />
          <main className="flex-1 pb-16">
            <Routes>
              <Route path="/" element={<StorePage />} />
              <Route path="/checkout" element={<CheckoutPage />} />
              <Route path="/orders" element={<OrdersPage />} />
              <Route path="/ops" element={<OpsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </main>
          <footer className="border-t border-zinc-200 bg-white py-6 text-xs text-zinc-500 dark:border-zinc-800 dark:bg-[#0C0D10] dark:text-zinc-400">
            <div className="flex w-full flex-col items-start justify-between gap-3 px-4 sm:flex-row sm:items-center sm:px-8 lg:px-14">
              <div>
                <span className="font-semibold text-zinc-800 dark:text-zinc-200">
                  © 2026 NovaTech Hardware
                </span>
                <span className="mx-2 text-zinc-300 dark:text-zinc-700">|</span>
                <span>Km10 Nguyễn Trãi, Hà Đông, Hà Nội · Bảo hành chính hãng 24 tháng</span>
              </div>
              <div className="flex items-center gap-4">
                <span>Hotline: 1900 6868</span>
                <Link
                  to="/ops"
                  className="text-zinc-500 underline decoration-zinc-300 underline-offset-4 transition hover:text-zinc-900 dark:hover:text-zinc-100"
                >
                  Trạng thái hệ thống
                </Link>
              </div>
            </div>
          </footer>
        </div>
        <Toaster position="bottom-right" richColors />
      </BrowserRouter>
    </StoreProvider>
  );
}
