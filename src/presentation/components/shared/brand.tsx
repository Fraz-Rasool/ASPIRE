import Link from "next/link";
import { cn } from "@/lib/utils/cn";

export function BrandMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 44 44" fill="none" aria-hidden="true" className={cn("shrink-0", className)}>
      <path d="M22 4 41 37h-9.6L22 21 12.6 37H3L22 4Z" fill="currentColor" />
      <path d="m22 28 5.3 9H16.7l5.3-9Z" fill="currentColor" opacity=".56" />
      <circle cx="33.7" cy="10.3" r="3.2" fill="currentColor" opacity=".82" />
    </svg>
  );
}

export function Brand() {
  return (
    <Link
      href="/"
      aria-label="ASPIRE home"
      className="brand focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring"
    >
      <span className="brand-tile">
        <BrandMark className="size-5" />
      </span>
      <span>ASPIRE</span>
    </Link>
  );
}
