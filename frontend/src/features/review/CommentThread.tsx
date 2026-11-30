"use client";

import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, idempotencyKey } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useAuth } from "@/features/auth/AuthProvider";
import type { Comment, SourceAnchor } from "@/lib/types";
import { Avatar } from "@/components/ui/Avatar";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Textarea";
import { clearDraft, loadDraft, saveDraft } from "./drafts";

export function CommentThread({ issueId, canEdit = true, onAnchor, onTyping, typing, anchorRequest, authorLabel }: { issueId: string; canEdit?: boolean; onAnchor: (anchor: SourceAnchor) => void; onTyping?: () => void; typing?: string; anchorRequest?: SourceAnchor; authorLabel?: (id: string) => string }) {
  const { session } = useAuth();
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState(() => loadDraft(issueId));
  const [anchor, setAnchor] = useState<SourceAnchor | undefined>(() => anchorRequest ?? loadDraft(issueId).anchor);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const comments = useQuery({ queryKey: ["reviews", "comments", issueId], queryFn: () => apiRequest<{ items: Comment[] }>(`/issues/${issueId}/comments`), enabled: !!issueId });
  useEffect(() => { saveDraft(issueId, { body: draft.body, anchor }); }, [issueId, draft.body, anchor]);
  useEffect(() => {
    const el = bottom.current;
    const container = el?.closest<HTMLElement>(".issue-detail-scroll");
    if (!container) return;
    const nearBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 100;
    if (nearBottom) container.scrollTop = container.scrollHeight;
  }, [comments.data?.items.length]);
  const submit = async () => {
    if (!draft.body.trim()) return;
    setBusy(true); setError(null);
    try {
      await apiRequest<Comment>(`/issues/${issueId}/comments`, { method: "POST", headers: { "Idempotency-Key": idempotencyKey() }, body: { body: draft.body.trim(), anchor } });
      clearDraft(issueId); setDraft({ body: "" }); setAnchor(undefined);
      await queryClient.invalidateQueries({ queryKey: ["reviews", "comments", issueId] });
    } catch (cause) { setError(cause instanceof Error ? cause.message : "评论发送失败，草稿已保留。"); }
    finally { setBusy(false); }
  };
  return <section className="comment-thread" aria-label="评论流"><h3>评论</h3>{typing ? <p className="typing-indicator" aria-live="polite">{typing}</p> : null}<div className="comments-scroll">{comments.isLoading ? <p>正在加载评论…</p> : null}{comments.error ? <p className="inline-error" role="alert">评论加载失败：{comments.error instanceof Error ? comments.error.message : "请重试"}</p> : null}{!comments.data?.items.length && !comments.isLoading ? <p className="feature-empty compact">还没有评论，补充第一条证据或意见。</p> : null}{comments.data?.items.map((comment) => { const author = authorLabel ? authorLabel(comment.author_id) : comment.author_id === session?.user.id ? session.user.name : "成员"; return <article className="comment-item" key={comment.id}><span className="row gap-2"><Avatar name={author} size="sm" /><strong>{author}</strong></span><time className="text-xs t-secondary" dateTime={comment.created_at}>{formatDateTime(comment.created_at)}</time><p>{comment.body}</p>{comment.anchor ? <button type="button" className="anchor-chip" onClick={() => onAnchor(comment.anchor!)}>第 {comment.anchor.page_number} 页 · {comment.anchor.quote?.slice(0, 50) ?? "查看原文"}</button> : null}</article>; })}<div ref={bottom} /></div>
    {anchor ? <div className="anchor-chip">锚点：第 {anchor.page_number} 页 · {anchor.quote?.slice(0, 60) ?? "原文位置"}<button type="button" onClick={() => setAnchor(undefined)}>移除</button></div> : null}
    {canEdit ? <><label className="field"><span>添加评论</span><Textarea ref={input} value={draft.body} maxLength={5000} onChange={(event) => { setDraft({ body: event.target.value }); onTyping?.(); }} placeholder="输入评论；断线时草稿会保存在此浏览器" /></label><div className="row gap-2 mt-2"><span className="text-xs t-secondary grow" aria-live="polite">{draft.body ? "草稿已本地保存" : "无未发送草稿"}</span><Button variant="primary" size="sm" loading={busy} disabled={!draft.body.trim()} onClick={() => void submit()}>发送评论</Button></div>{error ? <p className="error-text" role="alert">{error}</p> : null}</> : <p className="text-xs t-secondary">只读成员不能发表评论。</p>}
  </section>;
}
