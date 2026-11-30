"use client";

import clsx from "clsx";
import { LoaderCircle } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
  fullWidth?: boolean;
  children: ReactNode;
}

export function Button({ variant = "secondary", size = "md", loading = false, fullWidth = false, className, children, disabled, type = "button", ...props }: ButtonProps) {
  return <button type={type} className={clsx("btn", `btn-${variant}`, `btn-${size}`, fullWidth && "btn-block", className)} disabled={disabled || loading} aria-busy={loading || undefined} {...props}>{loading ? <LoaderCircle className="spinner" aria-hidden="true" /> : null}{children}</button>;
}
