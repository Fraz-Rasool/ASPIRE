import type { Metadata } from "next";
import { LandingPage } from "@/presentation/features/landing/landing";
import { readSession } from "@/application/use-cases/session";
import { getAuthNotice } from "@/application/use-cases/auth-notice";
import "./landing.css";

export const metadata: Metadata = {
  title: "ASPIRE | Evidence for business decisions",
  description:
    "Compare business options with evidence, four advisor perspectives, and an explanation you can examine.",
};

export default async function Home() {
  const session = await readSession("active");
  return (
    <LandingPage
      authenticated={Boolean(session)}
      message={(await getAuthNotice("signedOut")) ?? (await getAuthNotice("revocationUnconfirmed"))}
    />
  );
}
