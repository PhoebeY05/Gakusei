import { useOverlayContainer } from "./overlay-container";
import { DayPicker } from "@daypicker/react";
import * as Popover from "@radix-ui/react-popover";
import { format, isValid, parseISO } from "date-fns";
import { CalendarDays } from "lucide-react";
import { useRef, useState, type InputHTMLAttributes } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import "@daypicker/react/style.css";
import "./date-picker.css";

type DatePickerProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "type" | "value" | "onChange" | "min" | "max"
> & {
  value: string;
  onValueChange: (value: string) => void;
  min?: string;
  max?: string;
};

function dateValue(value?: string) {
  if (!value) return undefined;
  const date = parseISO(value);
  return isValid(date) ? date : undefined;
}

/** A typed date field with an anchored, keyboard-accessible calendar. */
export function DatePicker({
  value, onValueChange, className, min, max, disabled, readOnly, ...props
}: DatePickerProps) {
  const portalContainer = useOverlayContainer();
  const inputRef = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [month, setMonth] = useState<Date>();
  const selected = dateValue(value);
  const earliest = dateValue(min);
  const latest = dateValue(max);
  const today = new Date();
  const todayValue = format(today, "yyyy-MM-dd");
  const todayAllowed = (!min || todayValue >= min) && (!max || todayValue <= max);

  function choose(date: Date | undefined) {
    onValueChange(date ? format(date, "yyyy-MM-dd") : "");
    setOpen(false);
  }

  return (
    <Popover.Root open={open} onOpenChange={(next) => {
      if (next) setMonth(selected ?? earliest ?? latest ?? today);
      setOpen(next);
    }}>
      <Popover.Anchor asChild>
        <div className={cn("relative w-full min-w-0 max-w-full", className)}>
          <Input
            {...props}
            ref={inputRef}
            type="date"
            value={value}
            min={min}
            max={max}
            disabled={disabled}
            readOnly={readOnly}
            onChange={(event) => onValueChange(event.target.value)}
            onKeyDown={(event) => {
              props.onKeyDown?.(event);
              if (event.altKey && event.key === "ArrowDown" && !disabled && !readOnly) {
                event.preventDefault();
                setMonth(selected ?? earliest ?? latest ?? today);
                setOpen(true);
              }
            }}
            className="date-picker-input h-11 min-w-0 rounded-xl pl-11 pr-3 tabular-nums aria-invalid:border-danger"
          />
          <Popover.Trigger asChild>
            <button
              type="button"
              aria-label="Open calendar"
              aria-describedby={props.id}
              disabled={disabled || readOnly}
              className="absolute inset-y-0 left-0 flex w-11 items-center justify-center rounded-l-xl text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50"
            >
              <CalendarDays className="size-4" />
            </button>
          </Popover.Trigger>
        </div>
      </Popover.Anchor>
      <Popover.Portal container={portalContainer}>
        <Popover.Content
          aria-label="Choose date"
          align="start"
          sideOffset={6}
          collisionPadding={8}
          className="date-picker-popover z-[70] flex flex-col overflow-hidden rounded-2xl bg-card p-3 sm:p-4 text-foreground shadow-sheet"
          onEscapeKeyDown={(event) => event.stopPropagation()}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            inputRef.current?.focus();
          }}
        >
          <div className="date-picker-calendar min-h-0 overflow-y-auto overscroll-contain">
          <DayPicker
            mode="single"
            required={props.required}
            selected={selected}
            onSelect={choose}
            month={month}
            onMonthChange={setMonth}
            captionLayout="label"
            navLayout="around"
            startMonth={earliest ?? new Date(Math.min(today.getFullYear() - 100, selected?.getFullYear() ?? today.getFullYear()), 0)}
            endMonth={latest ?? new Date(Math.max(today.getFullYear() + 20, selected?.getFullYear() ?? today.getFullYear()), 11)}
            disabled={[
              ...(earliest ? [{ before: earliest }] : []),
              ...(latest ? [{ after: latest }] : []),
            ]}
            fixedWeeks
            showOutsideDays
            weekStartsOn={1}
            autoFocus
          />
          </div>
          <div className="mt-3 flex shrink-0 justify-between border-t border-border pt-3">
            <Button type="button" variant="ghost" size="sm" disabled={!todayAllowed} onClick={() => choose(today)}>
              Today
            </Button>
            {!props.required && (
              <Button type="button" variant="ghost" size="sm" disabled={!value} onClick={() => choose(undefined)}>
                Clear
              </Button>
            )}
          </div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
