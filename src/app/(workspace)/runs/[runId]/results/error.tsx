"use client";

import Link from "next/link";
import { Notice } from "@/presentation/components/feedback/notice";
import { RetryResult } from "@/presentation/features/results/retry-result";

export default function ResultsError({ reset }: { reset: () => void }) {
  return (
    <main id="main-content" className="workspace-main grid justify-items-start gap-4">
      <h1>Results unavailable</h1>
      <Notice tone="error">
        The saved result could not be loaded. Retry without starting another analysis.
      </Notice>
      <RetryResult reset={reset} />
      <Link href="/dashboard?view=results" className="underline">
        Back to results
      </Link>
    </main>
  );
}
