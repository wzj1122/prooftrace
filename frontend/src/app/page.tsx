"use client";

import { useEffect } from "react";

export default function HomePage() {
  useEffect(() => { window.location.replace("/workspace.html"); }, []);
  return <main className="page-placeholder"><div className="placeholder-card"><h1>ProofTrace</h1><p>正在进入证据工作台…</p></div></main>;
}
