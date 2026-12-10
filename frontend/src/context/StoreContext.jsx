import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { onApiActivity } from "../api/client";

const StoreContext = createContext(null);

export function StoreProvider({ children }) {
  const [dark, setDark] = useState(() => {
    try {
      return localStorage.getItem("novatech-theme") === "dark";
    } catch {
      return false;
    }
  });
  const [cart, setCart] = useState([]);
  const [traces, setTraces] = useState([]);

  useEffect(() => {
    const root = document.documentElement;
    if (dark) {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    try {
      localStorage.setItem("novatech-theme", dark ? "dark" : "light");
    } catch {
      // ignore storage failure
    }
  }, [dark]);

  useEffect(() => {
    return onApiActivity((entry) => {
      setTraces((prev) => [entry, ...prev].slice(0, 30));
    });
  }, []);

  const addToCart = (product) => {
    setCart((prev) => {
      const existing = prev.find((item) => item.id === product.id);
      if (existing) {
        return prev.map((item) =>
          item.id === product.id ? { ...item, qty: item.qty + 1 } : item,
        );
      }
      return [...prev, { ...product, qty: 1 }];
    });
  };

  const updateQty = (productId, delta) => {
    setCart((prev) =>
      prev
        .map((item) =>
          item.id === productId ? { ...item, qty: item.qty + delta } : item,
        )
        .filter((item) => item.qty > 0),
    );
  };

  const clearCart = () => setCart([]);

  const cartCount = useMemo(
    () => cart.reduce((acc, item) => acc + item.qty, 0),
    [cart],
  );
  const cartSubtotal = useMemo(
    () => cart.reduce((acc, item) => acc + item.price * item.qty, 0),
    [cart],
  );

  const value = {
    dark,
    toggleDark: () => setDark((d) => !d),
    cart,
    cartCount,
    cartSubtotal,
    addToCart,
    updateQty,
    clearCart,
    traces,
  };

  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}

export function useStore() {
  const ctx = useContext(StoreContext);
  if (!ctx) throw new Error("useStore must be used inside StoreProvider");
  return ctx;
}
