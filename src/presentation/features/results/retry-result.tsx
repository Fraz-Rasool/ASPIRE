"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { Button } from "@/presentation/components/ui/button";

export function RetryResult({ reset }: { reset?: () => void }) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  return (
    <Button
      onClick={() =>
        startTransition(() => {
          router.refresh();
          reset?.();
        })
      }
      disabled={pending}
    >
      {pending ? "Checking for the result…" : "Retry result"}
    </Button>
  );
}
