import type { ReactNode } from "react";
import { AuthLayout } from "@/presentation/components/layout/auth-layout";

export default function Layout({ children }: { children: ReactNode }) {
  return <AuthLayout>{children}</AuthLayout>;
}
