import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { QuickAdd } from "@/features/transactions/quick-add";

type QuickAddContextValue = {
  open: () => void;
  floatingActionHidden: boolean;
  setFloatingActionHidden: (hidden: boolean) => void;
};
const QuickAddContext = createContext<QuickAddContextValue | null>(null);

/**
 * Makes quick-add reachable from the app shell and the ⌘K / Ctrl-K shortcut.
 * Keeps the sheet mounted at the app root.
 */
export function QuickAddProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [floatingActionHidden, setFloatingActionHidden] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen(true);
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  const value = useMemo(
    () => ({
      open: () => setOpen(true),
      floatingActionHidden,
      setFloatingActionHidden,
    }),
    [floatingActionHidden],
  );
  const close = useCallback(() => setOpen(false), []);

  return (
    <QuickAddContext value={value}>
      {children}
      <QuickAdd open={open} onClose={close} />
    </QuickAddContext>
  );
}

export function useQuickAdd(): QuickAddContextValue {
  const ctx = useContext(QuickAddContext);
  if (!ctx) throw new Error("useQuickAdd must be used within QuickAddProvider");
  return ctx;
}
