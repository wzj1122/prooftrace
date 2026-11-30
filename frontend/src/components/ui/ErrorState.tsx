import { RefreshCw } from "lucide-react";
import { Button } from "./Button";

export interface ErrorStateProps { title?: string; description?: string; error?: unknown; onRetry?: () => void; inline?: boolean; className?: string }
export function ErrorState({ title = "Something went wrong", description, error, onRetry, inline = false, className }: ErrorStateProps) {
  const message = description ?? (error instanceof Error ? error.message : undefined);
  return <section className={`error-state ${inline ? "inline" : ""} ${className ?? ""}`} role="alert"><div className="es-icon" aria-hidden="true">!</div><div><h3>{title}</h3>{message ? <p>{message}</p> : null}</div>{onRetry ? <Button size="sm" onClick={onRetry}><RefreshCw size={14} aria-hidden="true" />Retry</Button> : null}</section>;
}
