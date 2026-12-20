"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Menu, X, ArrowUpRight } from "lucide-react";
import { Brand } from "@/presentation/components/shared/brand";
import { ThemeSwitcher } from "@/presentation/components/ui/theme-switcher";

export function Navigation({ authenticated }: { authenticated: boolean }) {
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const head = useRef<HTMLElement>(null);
  useEffect(() => {
    const scroll = () => head.current?.toggleAttribute("data-scrolled", window.scrollY > 12);
    scroll();
    window.addEventListener("scroll", scroll, { passive: true });
    return () => window.removeEventListener("scroll", scroll);
  }, []);
  return (
    <header
      ref={head}
      className="landing-header"
      onKeyDown={(e) => {
        if (open && e.key === "Escape") {
          setOpen(false);
          trigger.current?.focus();
        }
      }}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false);
      }}
    >
      <div className="landing-width">
        <Brand />
        <button
          className="mobile-trigger"
          ref={trigger}
          aria-expanded={open}
          aria-controls="public-nav"
          aria-label="Navigation menu"
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
        <nav
          id="public-nav"
          data-open={open}
          aria-label="Main navigation"
          onClick={() => setOpen(false)}
        >
          <a href="#example">Platform</a>
          <a href="#how-it-works">How it works</a>
          <a href="#advisors">Agents</a>
          <a href="#faq">FAQ</a>
        </nav>
        <div className="landing-header-actions">
          <ThemeSwitcher />
          {!authenticated && <Link href="/sign-in">Sign in</Link>}
          <Link
            className="landing-button compact"
            href={authenticated ? "/dashboard" : "/register"}
          >
            {authenticated ? "Open dashboard" : "Get started"}{" "}
            <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        </div>
      </div>
    </header>
  );
}
