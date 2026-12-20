import { Plus } from "lucide-react";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { Button } from "@/components/ui/button";
import { QuickAdd } from "@/features/transactions/quick-add";

type QuickAddContextValue = { open: () => void };
const QuickAddContext = createContext<QuickAddContextValue | null>(null);

/**
 * Makes quick-add reachable from anywhere: a floating action button and the
 * ⌘K / Ctrl-K shortcut. Keeps the sheet mounted at the app root.
 */
export function QuickAddProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);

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

  const value = useMemo(() => ({ open: () => setOpen(true) }), []);
  const close = useCallback(() => setOpen(false), []);

  return (
    <QuickAddContext value={value}>
      {children}
      <Button
        onClick={() => setOpen(true)}
        size="icon"
        className="fixed bottom-6 right-6 z-40 size-12 rounded-full shadow-popover"
        aria-label="Add a transaction (Cmd+K)"
      >
        <Plus className="size-5" />
      </Button>
      <QuickAdd open={open} onClose={close} />
    </QuickAddContext>
  );
}

export function useQuickAdd(): QuickAddContextValue {
  const ctx = useContext(QuickAddContext);
  if (!ctx) throw new Error("useQuickAdd must be used within QuickAddProvider");
  return ctx;
}
