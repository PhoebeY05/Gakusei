import { ChevronDown } from "lucide-react";
import type { SelectHTMLAttributes } from "react";

import { cn } from "@/lib/utils";

export type SelectOption = { value: string; label: string };

type Props = SelectHTMLAttributes<HTMLSelectElement> & {
  options: SelectOption[];
  placeholder?: string;
};

/**
 * Dropdown-first input: a styled native select. Native keeps keyboard and
 * screen-reader behaviour correct for free, and prevents invalid values by
 * construction (see the dropdown-first rule in DESIGN.md).
 */
export function Select({
  options,
  placeholder,
  className,
  ...props
}: Props) {
  return (
    <div className="relative">
      <select
        className={cn(
          "ui-control h-10 w-full appearance-none rounded-md border border-input bg-card px-3 pr-9 text-base md:text-sm",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
          "disabled:cursor-not-allowed disabled:opacity-50",
          className,
        )}
        {...props}
      >
        {placeholder !== undefined && (
          <option value="" disabled>
            {placeholder}
          </option>
        )}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <ChevronDown
        aria-hidden="true"
        className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground"
      />
    </div>
  );
}
