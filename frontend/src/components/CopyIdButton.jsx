import { useState } from "react";
import { FiCheck, FiCopy } from "react-icons/fi";
import { toast } from "sonner";

export function CopyIdButton({ requestId, compact = false, label = "" }) {
  const [copied, setCopied] = useState(false);
  if (!requestId) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(requestId);
      setCopied(true);
      toast.success(`Đã sao chép ${label || requestId}`);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      toast.error("Không thể sao chép tự động");
    }
  };

  return (
    <button
      type="button"
      onClick={handleCopy}
      className={`inline-flex items-center gap-1.5 rounded-md border border-zinc-200 bg-zinc-50 font-mono text-zinc-700 transition hover:border-zinc-400 hover:text-zinc-950 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:border-zinc-500 ${
        compact ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs"
      }`}
      title="Sao chép mã tra cứu (X-Request-ID)"
    >
      <span>{label || requestId}</span>
      {copied ? (
        <FiCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
      ) : (
        <FiCopy className="h-3.5 w-3.5 opacity-60" />
      )}
    </button>
  );
}
