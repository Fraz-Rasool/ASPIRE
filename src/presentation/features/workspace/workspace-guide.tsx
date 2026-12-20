"use client";

import Link from "next/link";
import { useState, useSyncExternalStore } from "react";
import { useHydrated } from "@/application/hooks/use-hydrated";
import { Button } from "@/presentation/components/ui/button";

const preferenceKey = "aspire-workspace-guide-dismissed";
const subscribe = () => () => {};

function readDismissal() {
  try {
    return localStorage.getItem(preferenceKey) === "1";
  } catch {
    return false;
  }
}

export function WorkspaceGuide({ canCreate }: { canCreate: boolean }) {
  const hydrated = useHydrated();
  const [dismissed, setDismissed] = useState(false);
  const dismissedOnDevice = useSyncExternalStore(subscribe, readDismissal, () => false);

  function dismiss() {
    try {
      localStorage.setItem(preferenceKey, "1");
    } catch {
      // The current visit still respects the dismissal.
    }
    setDismissed(true);
  }

  return (
    <details className="desk-card my-4">
      <summary className="cursor-pointer font-semibold">Getting started</summary>
      <div className="mt-3 grid gap-3">
        <p>
          ASPIRE helps you evaluate a business decision. The CEO, Finance, Marketing, and Product
          agents examine your options from four perspectives. A result brings together a
          recommendation, its evidence, and its limits.
        </p>
        <p>
          Begin with a title and a short description of the decision. Add assumptions and
          constraints if they matter to the outcome.
        </p>
        <div className="flex flex-wrap gap-2">
          {canCreate && (
            <Button asChild size="small">
              <Link href="/scenarios/new">Create a scenario</Link>
            </Button>
          )}
          <Button asChild variant="outline" size="small">
            <Link href="/#example">View an example</Link>
          </Button>
          {!dismissed && !dismissedOnDevice && (
            <Button
              disabled={!hydrated}
              variant="ghost"
              size="small"
              onClick={(event) => {
                const disclosure = event.currentTarget.closest("details");
                if (disclosure) {
                  disclosure.open = false;
                  disclosure.querySelector("summary")?.focus();
                }
                dismiss();
              }}
            >
              Dismiss guide
            </Button>
          )}
        </div>
      </div>
    </details>
  );
}
