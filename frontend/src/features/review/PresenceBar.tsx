"use client";

import { Avatar } from "@/components/ui/Avatar";
import type { PresenceUser } from "./useReviewSocket";

export function PresenceBar({ users, typing }: { users: PresenceUser[]; typing: PresenceUser[] }) {
  return <div className="review-presence" aria-label="在线成员"><div className="presence">{users.filter((user) => user.online !== false).map((user) => <span key={user.user_id} title={user.name ? `${user.name}${user.issue_id ? " 正在查看问题" : " 在线"}` : user.user_id}><Avatar name={user.name ?? user.user_id.slice(0, 1)} online /><span className="sr-only">{user.name ?? user.user_id}</span></span>)}</div><span className="text-xs t-secondary" aria-live="polite">{typing.length ? `${typing.map((user) => user.name ?? user.user_id).join("、")} 正在输入…` : users.length ? `${users.filter((user) => user.online !== false).length} 人在线` : "暂无在线成员"}</span></div>;
}
