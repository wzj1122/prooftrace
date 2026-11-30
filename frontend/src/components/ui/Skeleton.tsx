import clsx from "clsx";
import type { HTMLAttributes } from "react";

export function Skeleton({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={clsx("skeleton", className)} aria-hidden="true" {...props} />;
}
