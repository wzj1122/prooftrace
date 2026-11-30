"use client";

import clsx from "clsx";
import type { ButtonHTMLAttributes, ReactNode } from "react";

export interface IconButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  size?: "sm" | "md";
  selected?: boolean;
  danger?: boolean;
  children?: ReactNode;
}

export function IconButton({ label, size = "md", selected, danger, className, type = "button", children, ...props }: IconButtonProps) {
  return <button type={type} className={clsx("icon-btn", `icon-btn-${size}`, selected && "selected", danger && "danger", className)} aria-label={label} aria-pressed={selected} {...props}>{children}</button>;
}
