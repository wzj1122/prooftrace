import clsx from "clsx";
import type { HTMLAttributes } from "react";

export type BadgeTone = "neutral" | "success" | "warning" | "danger" | "info" | "outline" | "supports" | "contradicts" | "qualifies" | "context" | "blocker" | "major" | "minor" | "suggestion";
export function Badge({ tone = "neutral", className, ...props }: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return <span className={clsx("badge", `badge-${tone}`, className)} {...props} />;
}
