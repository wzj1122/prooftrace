import type { ReactNode } from "react";

export interface EmptyStateProps { title: string; description?: string; icon?: ReactNode; action?: ReactNode; className?: string }
export function EmptyState({ title, description, icon, action, className }: EmptyStateProps) {
  return <section className={`empty-state ${className ?? ""}`}><div className="es-icon" aria-hidden="true">{icon ?? "○"}</div><h3>{title}</h3>{description ? <p>{description}</p> : null}{action}</section>;
}
