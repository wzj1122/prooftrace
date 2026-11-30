import type { CSSProperties } from "react";
import type { BoundingBox } from "@/lib/types";

export function highlightStyle(box: BoundingBox, pageWidth: number, pageHeight: number): CSSProperties {
  if (![box.x, box.y, box.width, box.height, pageWidth, pageHeight].every(Number.isFinite) || box.width <= 0 || box.height <= 0 || pageWidth <= 0 || pageHeight <= 0) return {};
  return { left: `${box.x / pageWidth * 100}%`, top: `${box.y / pageHeight * 100}%`, width: `${box.width / pageWidth * 100}%`, height: `${box.height / pageHeight * 100}%` };
}
