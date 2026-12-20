import { Check, ChevronDown } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { HexColorPicker } from "react-colorful";
import "./color-picker.css";

const COLORS = [
  ["Blue", "#5271d5"], ["Purple", "#9564c4"], ["Pink", "#c65d94"],
  ["Red", "#cf625c"], ["Orange", "#c78635"], ["Green", "#55895b"],
  ["Teal", "#348b8b"], ["Slate", "#748091"],
];

export function ColorPicker({ value, onChange, id }: {
  value: string; onChange: (value: string) => void; id: string;
}) {
  const [expanded, setExpanded] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const [hex, setHex] = useState(value.slice(1).toUpperCase());
  useEffect(() => setHex(value.slice(1).toUpperCase()), [value]);
  const valid = /^[0-9a-f]{6}$/i.test(hex);
  function choose(color: string) {
    setHex(color.slice(1).toUpperCase());
    onChange(color);
  }
  return (
    <div className="color-picker space-y-4">
      <div className="grid grid-cols-4 gap-2 sm:grid-cols-8" role="group" aria-label="Category colors">
        {COLORS.map(([name, color]) => (
          <button key={color} type="button" aria-label={name} title={name} aria-pressed={value.toLowerCase() === color}
            onClick={() => choose(color)}
            className="flex size-11 items-center justify-center justify-self-center rounded-full border-[3px] border-card outline outline-1 outline-transparent aria-pressed:outline-2 aria-pressed:outline-foreground hover:outline-input focus-visible:outline-2 focus-visible:outline-ring"
            style={{ backgroundColor: color }}>
            {value.toLowerCase() === color && <Check className="size-5 text-white" strokeWidth={3} />}
          </button>
        ))}
      </div>
      <button ref={trigger} id={id} type="button" aria-label="Custom color" aria-expanded={expanded} aria-controls={`${id}-panel`}
        onClick={() => setExpanded(!expanded)}
        className="flex min-h-11 w-full items-center gap-3 rounded-xl border border-input px-3 py-2 text-sm hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        <span className="size-7 shrink-0 rounded-full" style={{ backgroundColor: value }} />
        <span>Custom color</span>
        <span className="ml-auto text-xs uppercase text-muted-foreground">{value}</span>
        <ChevronDown className={`size-4 shrink-0 text-muted-foreground ${expanded ? "rotate-180" : ""}`} />
      </button>
      {expanded && (
        <div id={`${id}-panel`} role="region" aria-label="Custom color picker" className="space-y-4 rounded-xl bg-muted/40 p-3"
          onKeyDown={(event) => {
            if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); setExpanded(false); trigger.current?.focus(); }
          }}>
          <HexColorPicker color={value} onChange={choose} />
          <div className="flex items-center justify-between gap-3">
            <label htmlFor={`${id}-hex`} className="text-sm font-medium">Hex color</label>
            <div className="flex h-10 w-28 items-center rounded-lg border border-input bg-card px-3 focus-within:ring-2 focus-within:ring-ring">
              <span aria-hidden="true" className="text-muted-foreground">#</span>
              <input id={`${id}-hex`} value={hex} maxLength={7} spellCheck={false} autoComplete="off" required pattern="[0-9a-fA-F]{6}"
                aria-invalid={!valid || undefined} aria-describedby={!valid ? `${id}-error` : undefined}
                className="w-full min-w-0 bg-transparent pl-1 text-sm uppercase tabular-nums outline-none"
                onChange={(event) => {
                  const next = event.target.value.replace(/^#/, "").toUpperCase();
                  setHex(next);
                  if (/^[0-9a-f]{6}$/i.test(next)) onChange(`#${next.toLowerCase()}`);
                }} />
            </div>
          </div>
          {!valid && <p id={`${id}-error`} className="text-xs text-danger-foreground">Enter six hex digits, such as 5271D5.</p>}
          <button type="button" className="h-10 w-full rounded-lg bg-card text-sm font-medium hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            onClick={() => { setHex(value.slice(1).toUpperCase()); setExpanded(false); trigger.current?.focus(); }}>Done</button>
        </div>
      )}
    </div>
  );
}
