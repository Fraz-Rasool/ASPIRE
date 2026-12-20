"use client";

import { createContext, useContext, useEffect, useSyncExternalStore, type ReactNode } from "react";

const key = "aspire-theme";
const query = "(prefers-color-scheme: dark)";
const change = "aspire-theme-change";
let fallback: string | undefined;

function preference() {
  let value = fallback;
  try {
    value ??= localStorage.getItem(key) ?? undefined;
  } catch {
    /* Storage is optional. */
  }
  return value === "dark" || value === "system" ? value : "light";
}

function subscribe(refresh: () => void) {
  const media = matchMedia(query);
  media.addEventListener("change", refresh);
  window.addEventListener("storage", refresh);
  window.addEventListener(change, refresh);
  return () => {
    media.removeEventListener("change", refresh);
    window.removeEventListener("storage", refresh);
    window.removeEventListener(change, refresh);
  };
}

function setTheme(value: string) {
  if (!["light", "dark", "system"].includes(value)) return;
  try {
    localStorage.setItem(key, value);
    fallback = undefined;
  } catch {
    fallback = value;
  }
  window.dispatchEvent(new Event(change));
}

const Context = createContext({ theme: "light", resolvedTheme: "light", setTheme });
export const useTheme = () => useContext(Context);
const systemDark = () => matchMedia(query).matches;

export function Theme({ children }: { children: ReactNode }) {
  const theme = useSyncExternalStore(subscribe, preference, () => "light");
  const dark = useSyncExternalStore(subscribe, systemDark, () => false);
  const resolvedTheme = theme === "system" ? (dark ? "dark" : "light") : theme;
  useEffect(() => {
    // Keep the pre-hydration preference while React reconciles the server snapshot.
    if (theme !== preference() || (theme === "system" && dark !== systemDark())) return;
    const root = document.documentElement;
    root.classList.remove("light", "dark");
    root.classList.add(resolvedTheme);
    root.style.colorScheme = resolvedTheme;
  }, [theme, dark, resolvedTheme]);
  return <Context.Provider value={{ theme, resolvedTheme, setTheme }}>{children}</Context.Provider>;
}
