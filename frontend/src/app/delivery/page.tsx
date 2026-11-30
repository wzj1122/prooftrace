"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { DeliveryPage } from "@/features/delivery/DeliveryPage";

function Delivery() {
  useSearchParams();
  return <DeliveryPage />;
}

export default function DeliveryRoute() {
  return <Suspense fallback={<main className="page-placeholder">正在加载交付台…</main>}><Delivery /></Suspense>;
}
