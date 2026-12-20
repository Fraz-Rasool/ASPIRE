import Script from "next/script";
import type { Metadata } from "next";
import type { ReactNode } from "react";
import "@fontsource-variable/inter";
import "@fontsource/instrument-serif/400.css";
import "@fontsource/instrument-serif/400-italic.css";
import { Theme } from "@/application/providers/theme";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "ASPIRE", template: "%s | ASPIRE" },
  description: "ASPIRE uses market evidence and four AI advisors to support business decisions.",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <Script id="aspire-appearance" strategy="beforeInteractive">
          {`(() => {
            try {
              const theme = localStorage.getItem('aspire-theme');
              const dark = theme === 'dark' || (theme === 'system' && matchMedia('(prefers-color-scheme: dark)').matches);
              const root = document.documentElement;
              root.classList.add(dark ? 'dark' : 'light');
              root.style.colorScheme = dark ? 'dark' : 'light';
            } catch {}
          })()`}
        </Script>
        <a className="skip-link" href="#main-content">
          Skip to main content
        </a>
        <Theme>{children}</Theme>
      </body>
    </html>
  );
}
