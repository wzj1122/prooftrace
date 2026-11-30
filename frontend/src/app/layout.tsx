import type { Metadata } from "next";
import { QueryProvider } from "@/lib/queryProvider";
import { ToastProvider } from "@/components/ui/Toast";
import { AuthProvider } from "@/features/auth/AuthProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "ProofTrace · 科研证据台", template: "%s · ProofTrace" },
  description: "连接论文、证据、审稿问题与交付报告的科研证据工作台。",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="zh-CN"><body><QueryProvider><ToastProvider><AuthProvider>{children}</AuthProvider></ToastProvider></QueryProvider></body></html>;
}
