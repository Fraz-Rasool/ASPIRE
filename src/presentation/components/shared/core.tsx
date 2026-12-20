"use client";

import { useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import { roles } from "@/domain/contracts/analysis";

export function Core({ compact = false }: { compact?: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [focus, setFocus] = useState<number | null>(null);
  const [paused, setPaused] = useState(false);
  const highlight = useRef<number | null>(null);
  useEffect(() => {
    const el = canvas.current;
    if (!el) return;
    let dispose: (() => void) | undefined;
    let mounted = true;
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry?.isIntersecting) return;
      observer.disconnect();
      void import("./draw-core").then(({ mountCore }) => {
        if (mounted) dispose = mountCore(el, compact, highlight);
      });
    });
    observer.observe(el);
    return () => {
      mounted = false;
      observer.disconnect();
      dispose?.();
    };
  }, [compact]);
  useEffect(() => {
    highlight.current = focus;
    canvas.current?.dispatchEvent(new Event("highlight"));
  }, [focus, paused]);
  return (
    <div className="ai-core" data-compact={compact}>
      <canvas data-paused={paused} ref={canvas} aria-hidden="true" />
      {!compact && (
        <>
          <div className="core-legend" role="group" aria-label="Highlight an agent stream">
            {roles.map(({ name }, i) => (
              <button
                key={name}
                aria-pressed={focus === i}
                onClick={() => setFocus(focus === i ? null : i)}
              >
                <i />
                {name}
              </button>
            ))}
          </div>
          <p aria-live="polite">{focus !== null && roles[focus]?.specialty}</p>
          <button
            type="button"
            className="core-motion"
            aria-label={paused ? "Resume animation" : "Pause animation"}
            onClick={() => setPaused(!paused)}
          >
            {paused ? (
              <Play size={15} aria-hidden="true" />
            ) : (
              <Pause size={15} aria-hidden="true" />
            )}
          </button>
        </>
      )}
    </div>
  );
}
