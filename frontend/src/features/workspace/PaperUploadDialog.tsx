"use client";

import { useRef, useState } from "react";
import { Upload as UploadIcon } from "lucide-react";
import { apiRequest, apiUrl, idempotencyKey } from "@/lib/api";
import type { Paper } from "@/lib/types";
import { getStoredToken } from "@/lib/authStorage";
import { Button } from "@/components/ui/Button";
import { Modal } from "@/components/ui/Modal";

interface UploadTask { paper: Paper; upload: { url: string; method: "PUT"; headers: Record<string, string> } }
export function PaperUploadDialog({ open, onClose, projectId, onUploaded }: { open: boolean; onClose: () => void; projectId: string; onUploaded: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [progress, setProgress] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const choose = (incoming: FileList | null) => {
    if (!incoming) return;
    const valid = [...incoming].filter((file) => file.type === "application/pdf" && file.size <= 50 * 1024 * 1024);
    setFiles(valid);
    setError(valid.length === incoming.length ? null : "仅支持 50 MB 以内的 PDF；不符合的文件已移除。");
  };
  const upload = async () => {
    setError(null);
    try {
      for (const file of files) {
        setProgress((current) => ({ ...current, [file.name]: "创建上传任务" }));
        const key = idempotencyKey();
        const task = await apiRequest<UploadTask>("/projects/" + projectId + "/papers", { method: "POST", headers: { "Idempotency-Key": key }, body: { file_name: file.name, content_type: "application/pdf", size_bytes: file.size } });
        setProgress((current) => ({ ...current, [file.name]: "上传中" }));
        const token = getStoredToken();
        const response = await fetch(apiUrl(task.upload.url), { method: task.upload.method, headers: { ...task.upload.headers, ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: file });
        if (!response.ok) throw new Error(`${file.name} 上传失败（${response.status}），请重试。`);
        const uploadId = new URL(task.upload.url, window.location.origin).pathname.split("/").filter(Boolean).at(-1);
        if (!uploadId) throw new Error("上传响应缺少 uploadId，无法确认上传。");
        setProgress((current) => ({ ...current, [file.name]: "等待解析" }));
        await apiRequest(`/uploads/${uploadId}/complete`, { method: "POST", headers: { "Idempotency-Key": key } });
      }
      onUploaded();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "上传失败，请重试。"); }
  };
  return <Modal open={open} onClose={onClose} title="上传论文" description="支持多个 PDF，单个文件不超过 50 MB。上传完成后由服务端解析结构与原文位置。" footer={<><Button variant="ghost" onClick={onClose}>取消</Button><Button variant="primary" loading={Object.values(progress).includes("上传中")} disabled={!files.length} onClick={() => void upload()}>上传 {files.length ? `${files.length} 个文件` : "论文"}</Button></>}>
    <div className="upload-drop" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); choose(event.dataTransfer.files); }}><UploadIcon size={28} aria-hidden="true" /><p>拖拽 PDF 到这里，或选择文件</p><Button onClick={() => input.current?.click()}>选择 PDF</Button><input ref={input} className="sr-only" type="file" accept="application/pdf,.pdf" multiple onChange={(event) => choose(event.target.files)} /></div>
    {files.map((file) => <div className="upload-file" key={file.name}><span className="grow">{file.name}<small className="t-secondary">{(file.size / 1024 / 1024).toFixed(1)} MB</small></span><span className="text-xs" aria-live="polite">{progress[file.name] ?? "待上传"}</span></div>)}
    {error ? <p className="error-text" role="alert">{error}</p> : null}
  </Modal>;
}
