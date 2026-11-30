"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { ReviewPage } from "@/features/review/ReviewPage";

function Review() {
  useSearchParams();
  return <ReviewPage />;
}

export default function ReviewRoute() {
  return <Suspense fallback={<main className="page-placeholder">正在加载协作审稿室…</main>}><Review /></Suspense>;
}
