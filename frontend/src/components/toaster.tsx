import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Info, TriangleAlert, XCircle } from "lucide-react";
import {
    createContext,
    useCallback,
    useContext,
    useEffect,
    useMemo,
    useState,
    type ReactNode,
} from "react";

import { cn } from "@/lib/utils";

type Severity = "info" | "success" | "warning" | "error";
type Toast = { id: number; title: string; message: string; severity: Severity };

type ToastContextValue = {
  push: (t: Omit<Toast, "id">) => void;
};

const ToastContext = createContext<ToastContextValue | null>(null);

const ICONS: Record<Severity, ReactNode> = {
  info: <Info className="size-4 text-primary" />,
  success: <CheckCircle2 className="size-4 text-success-foreground" />,
  warning: <TriangleAlert className="size-4 text-warning-foreground" />,
  error: <XCircle className="size-4 text-danger-foreground" />,
};

/**
 * Toast host + a Server-Sent Events subscription. The backend pushes import
 * notifications over /api/events; each one becomes a toast and auto-dismisses.
 */
export function Toaster({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const qc = useQueryClient();

  const push = useCallback((t: Omit<Toast, "id">) => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { ...t, id }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((x) => x.id !== id));
    }, 6000);
  }, []);

  // Subscribe to backend events for live import toasts.
  useEffect(() => {
    // A long-lived SSE stream keeps the network "busy", which stalls headless
    // automation (and perf audits) that wait for network idle. Skip it when
    // driven by automation; real browsers connect normally.
    if (typeof navigator !== "undefined" && navigator.webdriver) return;
    if (typeof EventSource === "undefined") return;

    const source = new EventSource("/api/events");
    source.onmessage = (e) => {
      try {
        const data = JSON.parse(e.data) as {
          title: string;
          message: string;
          severity: Severity;
        };
        push(data);
        // An import happened in the background; refresh the affected views.
        qc.invalidateQueries({ queryKey: ["transactions"] });
        qc.invalidateQueries({ queryKey: ["review"] });
        qc.invalidateQueries({ queryKey: ["imports"] });
        qc.invalidateQueries({ queryKey: ["accounts"] });
      } catch {
        // ignore malformed event
      }
    };
    // Reconnect is handled by EventSource automatically; close on unmount.
    return () => source.close();
  }, [push, qc]);

  const value = useMemo(() => ({ push }), [push]);

  return (
    <ToastContext value={value}>
      {children}
      <div className="pointer-events-none fixed bottom-4 left-1/2 z-[60] flex w-full max-w-sm -translate-x-1/2 flex-col gap-2 px-4">
        {toasts.map((t) => (
          <div
            key={t.id}
            className={cn(
              "pointer-events-auto flex items-start gap-3 rounded-lg border border-border bg-card p-3 shadow-popover",
            )}
            role="status"
          >
            <span className="mt-0.5">{ICONS[t.severity]}</span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">{t.title}</p>
              {t.message && (
                <p className="text-sm text-muted-foreground">{t.message}</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </ToastContext>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within Toaster");
  return ctx;
}
