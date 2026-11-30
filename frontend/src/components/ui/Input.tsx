"use client";

import clsx from "clsx";
import { forwardRef, type InputHTMLAttributes } from "react";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { invalid?: boolean }>(function Input({ className, invalid, ...props }, ref) {
  return <input ref={ref} className={clsx("input", invalid && "error", className)} aria-invalid={invalid || props["aria-invalid"]} {...props} />;
});
