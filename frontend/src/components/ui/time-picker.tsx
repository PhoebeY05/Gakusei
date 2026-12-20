import { useOverlayContainer } from "./overlay-container";
import * as Popover from "@radix-ui/react-popover";
import { Clock3 } from "lucide-react";
import { useId, useRef, useState, type InputHTMLAttributes } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "value" | "onChange"> & {
  value: string;
  onValueChange: (value: string) => void;
};
const pad = (value: number) => String(value).padStart(2, "0");
const validTime = /^([01]\d|2[0-3]):[0-5]\d$/;

/** A 24-hour field with an accessible, themed hour and minute selector. */
export function TimePicker({ value, onValueChange, className, disabled, readOnly, ...props }: Props) {
  const portalContainer = useOverlayContainer();
  const pickerId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState("00:00");
  const [hour, minute] = draft.split(":");

  function changeOpen(next: boolean) {
    if (next) setDraft(validTime.test(value) ? value : "00:00");
    setOpen(next);
  }

  return (
    <Popover.Root open={open} onOpenChange={changeOpen}>
      <Popover.Anchor asChild>
        <div className={cn("relative w-full min-w-0", className)}>
          <Input {...props} ref={inputRef} type="text" inputMode="text"
            placeholder="HH:mm" maxLength={5} pattern="([01][0-9]|2[0-3]):[0-5][0-9]"
            title="Enter a time in 24-hour format, such as 14:30"
            value={value} disabled={disabled} readOnly={readOnly}
            onChange={(event) => onValueChange(event.target.value)}
            onKeyDown={(event) => {
              props.onKeyDown?.(event);
              if (event.altKey && event.key === "ArrowDown" && !disabled && !readOnly) {
                event.preventDefault();
                changeOpen(true);
              }
            }}
            className="h-11 min-w-0 rounded-xl pl-11 pr-3 tabular-nums"
          />
          <Popover.Trigger asChild>
            <button type="button" aria-label="Open time picker" disabled={disabled || readOnly}
              className="absolute inset-y-0 left-0 flex w-11 items-center justify-center rounded-l-xl text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50">
              <Clock3 className="size-4" />
            </button>
          </Popover.Trigger>
        </div>
      </Popover.Anchor>
      <Popover.Portal container={portalContainer}>
        <Popover.Content aria-label="Choose time" align="end" sideOffset={6} collisionPadding={8}
          className="z-[70] flex w-64 max-w-[calc(100vw-16px)] flex-col overflow-hidden rounded-2xl bg-card p-3 text-foreground shadow-sheet"
          style={{ maxHeight: "min(360px, var(--radix-popover-content-available-height))" }}
          onEscapeKeyDown={(event) => event.stopPropagation()}
          onCloseAutoFocus={(event) => { event.preventDefault(); inputRef.current?.focus(); }}
          onOpenAutoFocus={(event) => {
            event.preventDefault();
            requestAnimationFrame(() => {
              const selected = document.getElementById(`${pickerId}-hour-${hour}`);
              selected?.scrollIntoView({ block: "nearest" });
              selected?.focus({ preventScroll: true });
              document.getElementById(`${pickerId}-minute-${minute}`)?.scrollIntoView({ block: "nearest" });
            });
          }}>
          <div className="mb-2 flex shrink-0 items-center justify-between px-2">
            <span className="text-sm font-semibold">Choose time</span>
            <span className="text-xs text-muted-foreground">24-hour</span>
          </div>
          <div className="grid shrink-0 grid-cols-2 gap-3 pb-2 text-center text-xs text-muted-foreground">
            <span>Hour</span><span>Minute</span>
          </div>
          <div className="grid min-h-0 flex-1 grid-cols-2 gap-3">
            {(["hour", "minute"] as const).map((part) => (
              <div key={part} role="group" aria-label={part === "hour" ? "Hour" : "Minute"}
                className="min-h-0 overflow-y-auto overscroll-contain rounded-xl bg-muted/30 p-1">
                {Array.from({ length: part === "hour" ? 24 : 60 }, (_, i) => {
                  const number = pad(i);
                  const selected = number === (part === "hour" ? hour : minute);
                  return <button key={number} id={`${pickerId}-${part}-${number}`} type="button"
                    aria-label={`${part === "hour" ? "Hour" : "Minute"} ${number}`} aria-pressed={selected} tabIndex={selected ? 0 : -1}
                    className={cn("flex h-11 w-full items-center justify-center rounded-lg text-sm tabular-nums focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring", selected ? "bg-primary font-semibold text-primary-foreground" : "hover:bg-muted")}
                    onClick={() => setDraft(part === "hour" ? `${number}:${minute}` : `${hour}:${number}`)}
                    onKeyDown={(event) => {
                      if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
                      event.preventDefault();
                      const last = part === "hour" ? 23 : 59;
                      const next = event.key === "Home" ? 0 : event.key === "End" ? last : (i + (event.key === "ArrowDown" ? 1 : -1) + last + 1) % (last + 1);
                      document.getElementById(`${pickerId}-${part}-${pad(next)}`)?.focus();
                    }}>{number}</button>;
                })}
              </div>
            ))}
          </div>
          <div className="mt-3 flex shrink-0 items-center justify-between gap-3">
            <span className="pl-2 text-sm font-medium tabular-nums">{draft}</span>
            <Button type="button" size="sm" onClick={() => { onValueChange(draft); setOpen(false); }}>Apply</Button>
          </div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
