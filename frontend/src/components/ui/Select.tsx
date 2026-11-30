"use client";

import clsx from "clsx";
import { forwardRef, type SelectHTMLAttributes } from "react";

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement> & { invalid?: boolean }>(function Select({ className, invalid, children, ...props }, ref) {
  return <select ref={ref} className={clsx("select", invalid && "error", className)} aria-invalid={invalid || props["aria-invalid"]} {...props}>{children}</select>;
});
