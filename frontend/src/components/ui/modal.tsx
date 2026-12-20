import { X } from "lucide-react";
import { useEffect, useId, useRef, useState, useCallback, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { OverlayContainerContext } from "./overlay-container";
import { Button } from "./button";

export function Modal({ open, onClose, title, description, children }: {
  open: boolean; onClose: () => void; title: string; description?: string; children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [container, setContainer] = useState<HTMLDialogElement | null>(null);
  const attachDialog = useCallback((node: HTMLDialogElement | null) => {
    ref.current = node;
    setContainer(node);
  }, []);
  const titleId = useId();
  const descriptionId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || !open) return;
    const opener = document.activeElement as HTMLElement | null;
    dialog.showModal();
    return () => { dialog.close(); opener?.focus(); };
  }, [open]);
  return createPortal(
    <dialog ref={attachDialog} aria-labelledby={titleId} aria-describedby={description ? descriptionId : undefined}
      onCancel={(event) => { event.preventDefault(); onClose(); }}
      onClick={(event) => {
        const bounds = event.currentTarget.getBoundingClientRect();
        if (event.target === event.currentTarget && (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom)) onClose();
      }}
      className="m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-lg overflow-y-auto rounded-2xl bg-card p-5 text-foreground shadow-sheet backdrop:bg-black/50 sm:p-7">
      <header className="mb-6 flex items-start justify-between gap-3">
        <div><h2 id={titleId} className="text-xl font-semibold">{title}</h2>
          {description && <p id={descriptionId} className="mt-1 text-sm text-muted-foreground">{description}</p>}
        </div>
        <Button type="button" variant="ghost" size="icon" aria-label="Close" onClick={onClose}><X /></Button>
      </header>
      <OverlayContainerContext.Provider value={container}>{open && children}</OverlayContainerContext.Provider>
    </dialog>, document.body,
  );
}
