import Link from "next/link";
import { Button } from "@/presentation/components/ui/button";

export default function NotFound() {
  return (
    <main id="main-content" className="workspace-main">
      <h1>Page unavailable</h1>
      <p className="mb-6 mt-4 text-muted-foreground">Check the address or return to ASPIRE.</p>
      <Button asChild>
        <Link href="/">Back to ASPIRE</Link>
      </Button>
    </main>
  );
}
