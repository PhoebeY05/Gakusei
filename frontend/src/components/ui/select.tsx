import { useOverlayContainer } from "./overlay-container";
import * as SelectPrimitive from "@radix-ui/react-select";
import { Check, ChevronDown, ChevronUp } from "lucide-react";
import type { ComponentPropsWithoutRef } from "react";

import { cn } from "@/lib/utils";

export type SelectOption = {
  value: string;
  label: string;
  disabled?: boolean;
};

export type SelectChangeEvent = { target: { value: string } };

type Props = Omit<
  ComponentPropsWithoutRef<typeof SelectPrimitive.Trigger>,
  "defaultValue" | "name" | "onChange" | "value"
> & {
  options: SelectOption[];
  placeholder?: string;
  value?: string;
  defaultValue?: string;
  name?: string;
  required?: boolean;
  onChange?: (event: SelectChangeEvent) => void;
};

export function Select({
  options,
  placeholder,
  className,
  value,
  defaultValue,
  name,
  required,
  disabled,
  onChange,
  ...triggerProps
}: Props) {
  const portalContainer = useOverlayContainer();
  const hasEmptyOption = options.some((option) => option.value === "");
  let emptyOptionValue = "__select_empty_option__";
  while (options.some((option) => option.value === emptyOptionValue)) {
    emptyOptionValue += "_";
  }

  const encodeValue = (optionValue?: string) =>
    optionValue === "" && hasEmptyOption ? emptyOptionValue : optionValue;
  const decodeValue = (optionValue: string) =>
    optionValue === emptyOptionValue ? "" : optionValue;

  return (
    <SelectPrimitive.Root
      value={encodeValue(value)}
      defaultValue={encodeValue(defaultValue)}
      name={name}
      required={required}
      disabled={disabled}
      onValueChange={(selectedValue) =>
        onChange?.({ target: { value: decodeValue(selectedValue) } })
      }
    >
      <SelectPrimitive.Trigger
        className={cn(
          "group ui-control inline-flex h-10 w-full items-center justify-between gap-3 rounded-md border border-input bg-card px-3 text-left text-base text-foreground transition-[border-color,background-color,box-shadow] duration-150 ease-standard md:text-sm",
          "hover:border-primary/60 hover:bg-muted/30",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
          "data-[state=open]:border-primary data-[state=open]:bg-accent/40",
          "data-[placeholder]:text-muted-foreground",
          "disabled:cursor-not-allowed disabled:opacity-50",
          className,
        )}
        disabled={disabled}
        {...triggerProps}
      >
        <span className="min-w-0 flex-1 truncate whitespace-nowrap">
          <SelectPrimitive.Value placeholder={placeholder} />
        </span>
        <SelectPrimitive.Icon asChild>
          <ChevronDown
            aria-hidden="true"
            className="size-4 shrink-0 text-muted-foreground transition-transform duration-150 ease-standard group-data-[state=open]:rotate-180"
          />
        </SelectPrimitive.Icon>
      </SelectPrimitive.Trigger>
      <SelectPrimitive.Portal container={portalContainer}>
        <SelectPrimitive.Content
          position="popper"
          sideOffset={6}
          align="start"
          className="z-50 max-h-[var(--radix-select-content-available-height)] min-w-[var(--radix-select-trigger-width)] origin-[var(--radix-select-content-transform-origin)] overflow-hidden rounded-lg border border-border bg-popover text-popover-foreground shadow-popover transition-[opacity,transform] duration-150 ease-standard data-[state=closed]:scale-95 data-[state=closed]:opacity-0 data-[state=open]:scale-100 data-[state=open]:opacity-100"
        >
          <SelectPrimitive.ScrollUpButton className="flex h-7 cursor-default items-center justify-center text-muted-foreground">
            <ChevronUp aria-hidden="true" className="size-4" />
          </SelectPrimitive.ScrollUpButton>
          <SelectPrimitive.Viewport className="max-h-[var(--radix-select-content-available-height)] overflow-y-auto p-1.5">
            {options.map((option) => {
              const itemValue = encodeValue(option.value);
              if (itemValue === undefined) return null;

              return (
                <SelectPrimitive.Item
                  key={option.value}
                  value={itemValue}
                  disabled={option.disabled}
                  className="relative flex min-h-9 w-full cursor-default select-none items-center rounded-md py-2 pl-3 pr-9 text-sm outline-none transition-colors focus:bg-accent focus:text-accent-foreground data-[disabled]:pointer-events-none data-[disabled]:opacity-50 data-[state=checked]:bg-accent data-[state=checked]:text-accent-foreground"
                >
                  <SelectPrimitive.ItemText>
                    {option.label}
                  </SelectPrimitive.ItemText>
                  <SelectPrimitive.ItemIndicator className="absolute right-2 flex size-4 items-center justify-center">
                    <Check aria-hidden="true" className="size-4" />
                  </SelectPrimitive.ItemIndicator>
                </SelectPrimitive.Item>
              );
            })}
          </SelectPrimitive.Viewport>
          <SelectPrimitive.ScrollDownButton className="flex h-7 cursor-default items-center justify-center text-muted-foreground">
            <ChevronDown aria-hidden="true" className="size-4" />
          </SelectPrimitive.ScrollDownButton>
        </SelectPrimitive.Content>
      </SelectPrimitive.Portal>
    </SelectPrimitive.Root>
  );
}
