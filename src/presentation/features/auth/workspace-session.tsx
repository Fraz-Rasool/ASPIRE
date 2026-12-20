"use client";

import { useHydrated } from "@/application/hooks/use-hydrated";
import { LogOut } from "lucide-react";
import { useWorkspaceSession } from "@/application/hooks/use-workspace-session";
import { Button } from "@/presentation/components/ui/button";
import { AuthError } from "./feedback";

export function WorkspaceSession({ expiresAt }: { expiresAt: number }) {
  const hydrated = useHydrated();
  const { busy, error, signOut } = useWorkspaceSession(expiresAt);
  return (
    <div className="flex items-center gap-2">
      <Button variant="outline" size="small" onClick={signOut} disabled={!hydrated || busy}>
        <LogOut aria-hidden="true" className="size-4" /> {busy ? "Signing out…" : "Sign out"}
      </Button>
      <AuthError error={error} />
    </div>
  );
}
