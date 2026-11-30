"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { WorkspacePage } from "@/features/workspace/WorkspacePage";

function Workspace() {
  useSearchParams();
  return <WorkspacePage />;
}

export default function WorkspaceRoute() {
  return <Suspense fallback={<main className="page-placeholder">正在加载证据工作台…</main>}><Workspace /></Suspense>;
}
