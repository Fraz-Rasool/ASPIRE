"use client";

import Link from "next/link";
import { Notice } from "@/presentation/components/feedback/notice";
import { Button } from "@/presentation/components/ui/button";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <main id="main-content" className="workspace-main">
      <Notice tone="error">Something interrupted this page.</Notice>
      <h1>Let’s try again.</h1>
      <div className="mt-6 flex flex-wrap gap-3">
        <Button onClick={reset}>Try again</Button>
        <Button asChild variant="outline">
          <Link href="/">Back to ASPIRE</Link>
        </Button>
      </div>
    </main>
  );
}
