import clsx from "clsx";

export interface AvatarProps { name: string; color?: string; size?: "sm" | "md" | "lg"; online?: boolean; className?: string }
export function Avatar({ name, color = "#355CFF", size = "md", online, className }: AvatarProps) {
  const initials = name.trim().split(/\s+/).map((part) => part[0]).join("").slice(0, 2).toUpperCase() || "?";
  return <span className={clsx("avatar", `avatar-${size}`, online && "online", className)} style={{ backgroundColor: color }} role="img" aria-label={name} title={name}>{initials}{online !== undefined ? <span className="dot" aria-hidden="true" /> : null}</span>;
}
