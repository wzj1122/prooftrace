"use client";

import { Avatar } from "@/components/ui/Avatar";
import type { PresenceUser } from "./useReviewSocket";

export function PresenceBar({ users, typing }: { users: PresenceUser[]; typing: PresenceUser[] }) {
  return <div className="review-presence" role="group" aria-label="在线成员"><div className="presence">{users.filter((user) => user.online !== false).map((user) => <span key={user.user_id} title={user.name ? `${user.name}${user.issue_id ? " 正在查看问题" : " 在线"}` : "成员"}><Avatar name={user.name ?? "成员"} online /><span className="sr-only">{user.name ?? "成员"}</span></span>)}</div><span className="text-xs t-secondary" aria-live="polite">{typing.length ? `${typing.map((user) => user.name ?? "成员").join("、")} 正在输入…` : users.length ? `${users.filter((user) => user.online !== false).length} 人在线` : "暂无在线成员"}</span></div>;
}
