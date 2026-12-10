import { useEffect, useState } from "react";
import { Link, NavLink, useNavigate, useSearchParams } from "react-router";
import { FiMoon, FiSearch, FiShoppingBag, FiSun, FiX } from "react-icons/fi";
import { useStore } from "../context/StoreContext";

export function Navbar() {
  const { dark, toggleDark, cartCount } = useStore();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const urlQuery = searchParams.get("q") || "";
  const [query, setQuery] = useState(urlQuery);

  useEffect(() => {
    setQuery(urlQuery);
  }, [urlQuery]);

  const handleSearch = (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    navigate(trimmed ? `/?q=${encodeURIComponent(trimmed)}` : "/");
  };

  const clearSearch = () => {
    setQuery("");
    navigate("/");
  };

  const navLinkClass = ({ isActive }) =>
    `border-b-2 py-5 text-sm font-medium transition-colors ${
      isActive
        ? "border-zinc-900 text-zinc-950 dark:border-zinc-100 dark:text-white"
        : "border-transparent text-zinc-500 hover:text-zinc-950 dark:text-zinc-400 dark:hover:text-white"
    }`;

  return (
    <>
      <div className="w-full bg-zinc-900 px-4 py-2 text-center text-xs text-zinc-200 dark:bg-zinc-950">
        Miễn phí vận chuyển nội thành cho đơn từ 1.000.000₫ · Nhập mã{" "}
        <span className="font-semibold text-white">NOVA10</span> giảm 10%
      </div>

      <header className="sticky top-0 z-30 w-full border-b border-zinc-200 bg-white/95 backdrop-blur-md dark:border-zinc-800 dark:bg-[#0C0D10]/95">
        <div className="flex h-16 w-full items-center justify-between gap-4 px-4 sm:px-8 lg:px-14">
          <div className="flex items-center gap-8">
            <Link to="/" className="flex items-center gap-2.5 shrink-0">
              <span className="flex h-8 w-8 items-center justify-center rounded-md bg-zinc-900 text-xs font-bold tracking-tighter text-white dark:bg-zinc-100 dark:text-zinc-900">
                NT
              </span>
              <span className="text-base font-bold tracking-tight text-zinc-950 dark:text-white">
                NOVATECH
              </span>
            </Link>

            <nav className="hidden items-center gap-6 md:flex">
              <NavLink to="/" end className={navLinkClass}>
                Sản phẩm
              </NavLink>
              <NavLink to="/orders" className={navLinkClass}>
                Tra cứu đơn
              </NavLink>
            </nav>
          </div>

          <form
            onSubmit={handleSearch}
            className="hidden max-w-md flex-1 sm:block"
          >
            <div className="relative">
              <FiSearch className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-zinc-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Tìm bàn phím, tai nghe, màn hình, SSD..."
                className="w-full rounded-lg border border-zinc-200 bg-[#FAF9F7] py-2 pr-9 pl-10 text-sm text-zinc-900 outline-none transition focus:border-zinc-900 focus:bg-white dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:focus:border-zinc-400"
              />
              {query && (
                <button
                  type="button"
                  onClick={clearSearch}
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-0.5 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
                  aria-label="Xóa tìm kiếm"
                >
                  <FiX className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </form>

          <div className="flex items-center gap-2.5 shrink-0">
            <NavLink
              to="/orders"
              className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-zinc-600 hover:bg-zinc-100 md:hidden dark:text-zinc-300"
            >
              Đơn hàng
            </NavLink>

            <NavLink
              to="/checkout"
              className={({ isActive }) =>
                `inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm font-medium transition ${
                  isActive
                    ? "border-zinc-900 bg-zinc-900 text-white dark:border-zinc-100 dark:bg-zinc-100 dark:text-zinc-900"
                    : "border-zinc-200 bg-white text-zinc-800 hover:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                }`
              }
            >
              <FiShoppingBag className="h-4 w-4" />
              <span className="hidden sm:inline">Giỏ hàng</span>
              {cartCount > 0 && (
                <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-[#D94E1F] px-1.5 text-[11px] font-semibold text-white tabular-nums">
                  {cartCount}
                </span>
              )}
            </NavLink>

            <button
              type="button"
              onClick={toggleDark}
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-zinc-200 bg-white text-zinc-600 transition-colors hover:border-zinc-400 hover:text-zinc-950 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
              aria-label="Chuyển giao diện sáng/tối"
            >
              {dark ? <FiSun className="h-4 w-4" /> : <FiMoon className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </header>
    </>
  );
}
