"use client";

import { useId, useRef, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { IconButton } from "./IconButton";
import { useFocusTrap } from "./useFocusTrap";

export interface DrawerProps {
  open: boolean;
  title: string;
  description?: string;
  children: ReactNode;
  footer?: ReactNode;
  onClose: () => void;
  side?: "left" | "right";
  className?: string;
}

export function Drawer({ open, title, description, children, footer, onClose, side = "right", className }: DrawerProps) {
  const ref = useRef<HTMLDivElement>(null);
  const titleId = useId();
  const descriptionId = useId();
  useFocusTrap(open, ref, onClose);
  if (!open || typeof document === "undefined") return null;
  return createPortal(
    <div className={`drawer-overlay ${className ?? ""}`} onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div ref={ref} className={`drawer drawer-${side}`} role="dialog" aria-modal="true" aria-labelledby={titleId} aria-describedby={description ? descriptionId : undefined} tabIndex={-1}>
        <header className="modal-header"><h2 id={titleId}>{title}</h2><IconButton label="Close drawer" size="sm" onClick={onClose}><X aria-hidden="true" /></IconButton></header>
        <div className="modal-body">{description ? <p id={descriptionId} className="t-secondary">{description}</p> : null}{children}</div>
        {footer ? <footer className="modal-footer">{footer}</footer> : null}
      </div>
    </div>, document.body,
  );
}
