import type { ReactNode } from "react";
import { Brand } from "@/presentation/components/shared/brand";
import { ThemeSwitcher } from "@/presentation/components/ui/theme-switcher";
import { AgentArt } from "@/presentation/features/auth/agent-art";

export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="auth-layout">
      <div className="auth-side">
        <header className="auth-header">
          <Brand />
          <ThemeSwitcher />
        </header>
        <main id="main-content" tabIndex={-1} className="auth-main">
          {children}
        </main>
        <footer className="auth-footer">Business decision-support prototype</footer>
      </div>
      <AgentArt />
    </div>
  );
}
