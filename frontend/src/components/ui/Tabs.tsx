"use client";

import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";

export interface TabItem { value: string; label: string; disabled?: boolean }
export interface TabsProps {
  items: TabItem[];
  value: string;
  onValueChange: (value: string) => void;
  "aria-label": string;
  className?: string;
  children?: ReactNode;
}

export function Tabs({ items, value, onValueChange, "aria-label": ariaLabel, className, children }: TabsProps) {
  const id = useId();
  const ref = useRef<HTMLDivElement>(null);
  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % items.length;
    else if (event.key === "ArrowLeft") next = (index - 1 + items.length) % items.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = items.length - 1;
    else return;
    event.preventDefault();
    const direction = event.key === "ArrowLeft" || event.key === "End" ? -1 : 1;
    for (let step = 0; step < items.length; step++) {
      const candidate = (next + direction * step + items.length) % items.length;
      if (!items[candidate].disabled) {
        onValueChange(items[candidate].value);
        ref.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[candidate]?.focus();
        return;
      }
    }
  };
  return <><div ref={ref} className={`tabs ${className ?? ""}`} role="tablist" aria-label={ariaLabel}>{items.map((item, index) => <button key={item.value} id={`${id}-tab-${item.value}`} type="button" role="tab" aria-selected={item.value === value} aria-controls={`${id}-panel-${item.value}`} tabIndex={item.value === value ? 0 : -1} disabled={item.disabled} onClick={() => onValueChange(item.value)} onKeyDown={(event) => onKeyDown(event, index)}>{item.label}</button>)}</div>{items.map((item) => <div key={item.value} id={`${id}-panel-${item.value}`} role="tabpanel" aria-labelledby={`${id}-tab-${item.value}`} hidden={item.value !== value}>{item.value === value ? children : null}</div>)}</>;
}
