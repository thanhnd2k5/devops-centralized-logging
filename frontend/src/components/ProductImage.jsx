import { useState } from "react";

export function ProductImage({
  productId,
  alt,
  className = "h-48 w-full",
  fit = "cover",
  rounded = "rounded-lg",
}) {
  const [failed, setFailed] = useState(false);

  return (
    <div
      className={`relative overflow-hidden bg-[#F3F2EE] dark:bg-zinc-900 ${rounded} ${className}`}
    >
      {!failed ? (
        <img
          src={`/web/images/products/${productId}.jpg`}
          alt={alt}
          loading="lazy"
          onError={() => setFailed(true)}
          className={`h-full w-full ${fit === "contain" ? "object-contain p-3" : "object-cover"} object-center transition-transform duration-500 group-hover:scale-[1.03]`}
        />
      ) : (
        <div className="flex h-full w-full items-center justify-center text-xs font-medium text-zinc-400">
          {alt}
        </div>
      )}
    </div>
  );
}
