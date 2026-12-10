import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import {
  FiAlertCircle,
  FiArrowRight,
  FiCheck,
  FiClock,
  FiPlus,
  FiSearch,
  FiX,
} from "react-icons/fi";
import { toast } from "sonner";
import { apiRequest, formatVnd } from "../api/client";
import { useStore } from "../context/StoreContext";
import { ProductImage } from "../components/ProductImage";
import { CopyIdButton } from "../components/CopyIdButton";

const CATEGORIES = ["Tất cả", "Bàn phím", "Âm thanh", "Lưu trữ", "Phụ kiện", "Màn hình", "Mạng"];

function ProductSkeleton() {
  return (
    <div className="overflow-hidden rounded-lg border border-zinc-200/90 bg-white dark:border-zinc-800 dark:bg-[#14161A]">
      <div className="animate-pulse">
        <div className="aspect-[4/3] w-full bg-[#EFECE6] dark:bg-zinc-800" />
        <div className="space-y-3 p-4">
          <div className="h-3 w-20 rounded bg-zinc-200 dark:bg-zinc-800" />
          <div className="h-4 w-3/4 rounded bg-zinc-200 dark:bg-zinc-800" />
          <div className="h-3 w-full rounded bg-zinc-100 dark:bg-zinc-800/70" />
          <div className="flex items-center justify-between pt-2">
            <div className="h-5 w-24 rounded bg-zinc-200 dark:bg-zinc-800" />
            <div className="h-8 w-24 rounded-md bg-zinc-200 dark:bg-zinc-800" />
          </div>
        </div>
      </div>
    </div>
  );
}

export function StorePage() {
  const { addToCart } = useStore();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const urlQuery = searchParams.get("q") || "";

  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState("Tất cả");
  const [mobileSearch, setMobileSearch] = useState(urlQuery);
  const [serverError, setServerError] = useState(null);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const loadCatalog = async (opts = {}) => {
    setLoading(true);
    setServerError(null);
    const params = new URLSearchParams();
    if (opts.q) params.set("q", opts.q);
    if (opts.category && opts.category !== "Tất cả") params.set("category", opts.category);
    if (opts.strict) params.set("strict", "1");

    const qs = params.toString();
    const res = await apiRequest(`/api/products${qs ? `?${qs}` : ""}`);
    if (res.ok && res.data?.products) {
      setProducts(res.data.products);
    } else {
      setProducts([]);
      setServerError({
        message: res.data?.error || "Không tìm thấy sản phẩm phù hợp",
        requestId: res.requestId,
      });
    }
    setLoading(false);
  };

  useEffect(() => {
    setMobileSearch(urlQuery);
    loadCatalog({
      q: urlQuery.trim(),
      strict: Boolean(urlQuery.trim()),
    });
  }, [urlQuery]);

  const filteredProducts = useMemo(() => {
    return products.filter(
      (item) => category === "Tất cả" || item.category === category,
    );
  }, [products, category]);

  const flagship = products.find((p) => p.id === "kb-keychron-k8") || products[0];

  const handleMobileSearchSubmit = (e) => {
    e.preventDefault();
    const trimmed = mobileSearch.trim();
    navigate(trimmed ? `/?q=${encodeURIComponent(trimmed)}` : "/");
  };

  const handleResetSearch = () => {
    setCategory("Tất cả");
    setMobileSearch("");
    if (urlQuery) {
      navigate("/");
    } else {
      loadCatalog();
    }
  };

  const handleInspectProduct = async (product) => {
    setDetailLoading(true);
    setSelectedProduct({ ...product, checking: true });
    const path = product.partner_warehouse
      ? `/api/products/${product.id}?stock_check=partner`
      : `/api/products/${product.id}`;
    const res = await apiRequest(path);
    setDetailLoading(false);
    if (res.ok && res.data?.product) {
      setSelectedProduct({
        ...res.data.product,
        partnerVerified: res.data.partner_verified,
        latencyMs: res.data.latency_ms ?? res.latencyMs,
        requestId: res.requestId,
        checking: false,
      });
    } else {
      toast.error(res.data?.error || "Không thể tải thông tin sản phẩm");
      setSelectedProduct(null);
    }
  };

  const handleAdd = (product) => {
    addToCart(product);
    toast.success(`Đã thêm "${product.name}" vào giỏ hàng`);
  };

  return (
    <div>
      {/* Full-Bleed Hardware Hero Banner */}
      <section className="relative w-full overflow-hidden bg-[#16181C]">
        <img
          src="/web/images/hero-desk-wide.jpg"
          alt="Không gian làm việc tối giản với bàn phím cơ và màn hình 4K"
          className="absolute inset-0 h-full w-full object-cover object-[84%_42%] sm:object-[92%_42%] lg:object-[100%_42%]"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-[#111316]/90 via-[#111316]/45 to-transparent lg:via-[#111316]/30" />

        <div className="relative z-10 flex min-h-[360px] w-full items-center px-4 py-12 sm:min-h-[410px] sm:px-8 lg:h-[440px] lg:px-14 xl:h-[450px]">
          <div className="max-w-xl space-y-4">
            <p className="font-mono text-[11px] font-medium uppercase tracking-[0.2em] text-zinc-300">
              Keychron · Sony · Dell · Samsung
            </p>
            <h1 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              Thiết bị máy tính &amp; bàn làm việc chính hãng
            </h1>
            <p className="text-sm leading-relaxed text-zinc-200 sm:text-base">
              Sẵn hàng tại kho Hà Nội · Bảo hành chính hãng 24 tháng · Giao nội thành trong 2 giờ.
            </p>
            <div className="flex flex-wrap items-center gap-4 pt-2">
              <a
                href="#catalog"
                className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-zinc-100"
              >
                <span>Xem sản phẩm</span>
                <FiArrowRight className="h-4 w-4" />
              </a>
              {flagship && (
                <button
                  type="button"
                  onClick={() => handleInspectProduct(flagship)}
                  className="text-sm font-medium text-zinc-200 underline decoration-white/40 underline-offset-4 transition hover:text-white"
                >
                  {flagship.name} ({formatVnd(flagship.price)})
                </button>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Catalog Section (Full Width) */}
      <div id="catalog" className="w-full px-4 py-8 sm:px-8 lg:px-14">
        {/* Category Filter Strip + Mobile Search */}
        <div className="flex flex-col justify-between gap-4 border-b border-zinc-200 pb-4 sm:flex-row sm:items-center dark:border-zinc-800">
          <div className="flex flex-wrap items-center gap-1.5">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                  category === cat
                    ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
                    : "text-zinc-600 hover:bg-zinc-200/60 hover:text-zinc-950 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-white"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <div className="flex items-center justify-between gap-3">
            {urlQuery && (
              <div className="flex items-center gap-2 text-xs text-zinc-600 dark:text-zinc-300">
                <span>
                  Kết quả cho &ldquo;<strong>{urlQuery}</strong>&rdquo;
                </span>
                <button
                  type="button"
                  onClick={handleResetSearch}
                  className="text-[#D94E1F] underline underline-offset-2"
                >
                  Xóa lọc
                </button>
              </div>
            )}
            <span className="text-xs text-zinc-500 tabular-nums dark:text-zinc-400">
              {filteredProducts.length} sản phẩm
            </span>
          </div>

          <form onSubmit={handleMobileSearchSubmit} className="flex gap-2 sm:hidden">
            <div className="relative flex-1">
              <FiSearch className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-zinc-400" />
              <input
                type="text"
                value={mobileSearch}
                onChange={(e) => setMobileSearch(e.target.value)}
                placeholder="Tìm sản phẩm..."
                className="w-full rounded-lg border border-zinc-200 bg-white py-2 pr-3 pl-9 text-sm outline-none dark:border-zinc-700 dark:bg-zinc-900"
              />
            </div>
            <button
              type="submit"
              className="rounded-lg bg-zinc-900 px-3.5 py-2 text-xs font-medium text-white dark:bg-zinc-100 dark:text-zinc-900"
            >
              Tìm
            </button>
          </form>
        </div>

        {/* Product Grid */}
        {loading ? (
          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <ProductSkeleton key={n} />
            ))}
          </div>
        ) : serverError || filteredProducts.length === 0 ? (
          <div className="mt-6 flex flex-col items-center justify-center rounded-lg border border-dashed border-zinc-300 bg-white p-12 text-center dark:border-zinc-700 dark:bg-[#14161A]">
            <FiAlertCircle className="h-8 w-8 text-[#D94E1F]" />
            <h3 className="mt-3 text-base font-semibold text-zinc-900 dark:text-white">
              {serverError?.message || "Không tìm thấy sản phẩm phù hợp"}
            </h3>
            <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
              Thử từ khóa khác hoặc quay lại toàn bộ danh mục sản phẩm.
            </p>
            {serverError?.requestId && (
              <div className="mt-3 flex items-center gap-2 text-xs text-zinc-500">
                <span>Mã tra cứu:</span>
                <CopyIdButton requestId={serverError.requestId} compact />
              </div>
            )}
            <button
              type="button"
              onClick={handleResetSearch}
              className="mt-4 rounded-lg bg-zinc-900 px-4 py-2 text-xs font-medium text-white transition hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
            >
              Xem tất cả sản phẩm
            </button>
          </div>
        ) : (
          <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {filteredProducts.map((product) => (
              <article
                key={product.id}
                className="group flex flex-col justify-between overflow-hidden rounded-lg border border-zinc-200/90 bg-white transition hover:border-zinc-300 hover:shadow-sm dark:border-zinc-800 dark:bg-[#14161A] dark:hover:border-zinc-700"
              >
                <div>
                  <button
                    type="button"
                    onClick={() => handleInspectProduct(product)}
                    className="block w-full border-b border-zinc-100 text-left dark:border-zinc-800"
                  >
                    <ProductImage
                      productId={product.id}
                      alt={product.name}
                      className="aspect-[4/3] w-full"
                      rounded="rounded-none"
                    />
                  </button>

                  <div className="p-4 pb-0">
                    <div className="flex items-center justify-between text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
                      <span className="uppercase tracking-wider">{product.category}</span>
                      <span
                        className={
                          product.partner_warehouse
                            ? "text-amber-700 dark:text-amber-400"
                            : "text-zinc-500 dark:text-zinc-400"
                        }
                      >
                        {product.partner_warehouse
                          ? `Kho đối tác · Còn ${product.stock}`
                          : `Còn ${product.stock}`}
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={() => handleInspectProduct(product)}
                      className="mt-1.5 block text-left text-base font-semibold text-zinc-950 transition group-hover:text-[#D94E1F] dark:text-white"
                    >
                      {product.name}
                    </button>

                    <p className="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">
                      {product.specs}
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between p-4 pt-4">
                  <span className="text-base font-semibold text-zinc-950 tabular-nums dark:text-white">
                    {formatVnd(product.price)}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleAdd(product)}
                    className="inline-flex h-8 items-center gap-1 rounded-md bg-zinc-900 px-3 text-xs font-medium text-white transition hover:bg-[#D94E1F] dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-[#D94E1F] dark:hover:text-white"
                  >
                    <FiPlus className="h-3.5 w-3.5" />
                    <span>Giỏ hàng</span>
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>

      {/* Product Detail Modal */}
      {selectedProduct && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/60 p-4 backdrop-blur-xs">
          <div className="w-full max-w-lg overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-2xl dark:border-zinc-800 dark:bg-[#14161A]">
            <div className="flex items-start justify-between gap-3 border-b border-zinc-100 px-6 py-4 dark:border-zinc-800">
              <div>
                <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
                  {selectedProduct.category}
                </span>
                <h3 className="text-lg font-semibold text-zinc-950 dark:text-white">
                  {selectedProduct.name}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedProduct(null)}
                className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800"
              >
                <FiX className="h-5 w-5" />
              </button>
            </div>

            <ProductImage
              productId={selectedProduct.id}
              alt={selectedProduct.name}
              className="aspect-[16/10] w-full"
              fit="contain"
              rounded="rounded-none"
            />

            <div className="p-6">
              <p className="text-sm text-zinc-600 dark:text-zinc-300">
                {selectedProduct.specs}
              </p>

              <div className="mt-4 rounded-lg border border-zinc-200/80 bg-[#FAF9F7] p-3 text-xs dark:border-zinc-800 dark:bg-zinc-900">
                {detailLoading || selectedProduct.checking ? (
                  <div className="flex items-center gap-2 text-amber-700 dark:text-amber-400">
                    <FiClock className="h-4 w-4 animate-spin" />
                    <span>
                      {selectedProduct.partner_warehouse
                        ? "Đang đồng bộ tồn kho từ kho đối tác..."
                        : "Đang kiểm tra tồn kho..."}
                    </span>
                  </div>
                ) : (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-emerald-700 dark:text-emerald-400">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <FiCheck className="h-4 w-4" />
                        {selectedProduct.partnerVerified
                          ? `Kho đối tác xác nhận sẵn hàng (${selectedProduct.stock} chiếc)`
                          : `Kho Hà Nội sẵn sàng (${selectedProduct.stock} chiếc)`}
                      </span>
                      <span className="font-mono text-zinc-500 tabular-nums">
                        {selectedProduct.latencyMs} ms
                      </span>
                    </div>
                    {selectedProduct.requestId && (
                      <div className="flex items-center justify-between border-t border-zinc-200/70 pt-2 text-zinc-500 dark:border-zinc-800">
                        <span>Mã truy vấn:</span>
                        <CopyIdButton requestId={selectedProduct.requestId} compact />
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="mt-5 flex items-center justify-between">
                <span className="text-xl font-semibold text-zinc-950 tabular-nums dark:text-white">
                  {formatVnd(selectedProduct.price)}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    handleAdd(selectedProduct);
                    setSelectedProduct(null);
                  }}
                  className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-[#D94E1F] dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-[#D94E1F] dark:hover:text-white"
                >
                  Thêm vào giỏ hàng
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
