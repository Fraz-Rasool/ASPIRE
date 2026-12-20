import type { ReactNode } from "react";
import { Fingerprint, KeyRound, MailCheck, UserRoundPlus } from "lucide-react";
import Link from "next/link";

const icons = {
  signIn: Fingerprint,
  register: UserRoundPlus,
  password: KeyRound,
  email: MailCheck,
};

export function AuthFrame({
  kind,
  title,
  description,
  children,
  foot,
}: {
  kind: keyof typeof icons;
  title: string;
  description: string;
  children: ReactNode;
  foot?: ReactNode;
}) {
  const Icon = icons[kind];
  return (
    <section className="auth-frame" data-kind={kind} aria-labelledby="auth-title">
      <div className="auth-emblem">
        <Icon aria-hidden="true" size={22} strokeWidth={1.65} />
      </div>
      <h1 id="auth-title">{title}</h1>
      <p className="auth-description">{description}</p>
      {children}
      {foot && <div className="auth-switch">{foot}</div>}
    </section>
  );
}
export function AuthLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      prefetch={href.startsWith("/auth/callback?") ? false : undefined}
      className="auth-link"
    >
      {children}
    </Link>
  );
}
