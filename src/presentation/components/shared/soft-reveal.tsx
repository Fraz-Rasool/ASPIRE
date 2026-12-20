"use client";

import { useSyncExternalStore } from "react";
import BlurText from "@/presentation/components/react-bits/blur-text";

const query = "(prefers-reduced-motion: no-preference)";
const start = { opacity: 1, filter: "blur(3px)", y: 3 };
const end = [{ opacity: 1, filter: "blur(0px)", y: 0 }];

function subscribe(callback: () => void) {
  const media = window.matchMedia(query);
  media.addEventListener("change", callback);
  return () => media.removeEventListener("change", callback);
}

export function SoftReveal({ text }: { text: string }) {
  const animated = useSyncExternalStore(
    subscribe,
    () => window.matchMedia(query).matches,
    () => false,
  );
  return animated ? (
    <BlurText
      text={text}
      trigger="load"
      delay={43}
      stepDuration={0.38}
      animationFrom={start}
      animationTo={end}
    />
  ) : (
    <span>{text}</span>
  );
}
