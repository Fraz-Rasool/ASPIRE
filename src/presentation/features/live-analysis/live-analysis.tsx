"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowUpRight, CircleCheck, Clock3, Radio } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLiveAnalysis } from "@/application/hooks/use-live-analysis";
import {
  failureMessage,
  isActiveRun,
  stages,
  type AnalysisSnapshot,
} from "@/domain/contracts/analysis";
import type { StreamKind } from "@/infrastructure/api/analysis-client";
import { Button } from "@/presentation/components/ui/button";
import { Notice } from "@/presentation/components/feedback/notice";
import { AgentNetwork, EvidenceAndDebate, RunActivity, stateLabel, Workflow } from "./run-panels";
import "./live-analysis.css";

function Elapsed({ run }: { run: AnalysisSnapshot }) {
  const start = Date.parse(run.startedAt ?? run.createdAt);
  const [now, setNow] = useState(start);
  useEffect(() => {
    if (run.finishedAt) return;
    const tick = () => setNow(Date.now());
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [run.finishedAt]);
  const seconds = Math.max(
    0,
    Math.floor(((run.finishedAt ? Date.parse(run.finishedAt) : now) - start) / 1000),
  );
  return (
    <span className="run-elapsed">
      <Clock3 size={16} aria-hidden="true" />
      {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")} elapsed
    </span>
  );
}

export function LiveAnalysis({
  initial,
  stream,
}: {
  initial: AnalysisSnapshot;
  stream: StreamKind;
}) {
  const router = useRouter();
  const { run, access, connection, error, cancelling, cancel, reconnect } = useLiveAnalysis(
    initial,
    stream,
  );
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const stay = useRef<HTMLButtonElement>(null);
  const scenario = `/scenarios/${run.scenarioId}`;
  const results = `/runs/${run.runId}/results`;
  const active = isActiveRun(run);
  const resultReady = run.status === "completed" && Boolean(run.result);
  const current = stages.find(({ id }) => id === run.stage);
  const completed = stages.filter(({ id }) => run.stages[id].status === "completed").length;
  const connectionLabel = {
    connecting: "Connecting",
    live: stream === "demo" ? "Demo stream connected" : "Live connection",
    polling: "Checking every 5 seconds",
    offline: "Updates interrupted",
    closed: "Updates closed",
  };

  useEffect(() => {
    if (active) return;
    dialog.current?.close();
    if (!resultReady && run.status !== "failed") return;
    const timer = setTimeout(
      () => router.replace(resultReady ? results : scenario),
      resultReady ? 1600 : 4500,
    );
    return () => clearTimeout(timer);
  }, [active, resultReady, run.status, router, results, scenario]);

  if (!access) return <Notice>Your run is no longer available. Returning to the workspace.</Notice>;

  return (
    <div className="live-run">
      <header className="run-header">
        <nav aria-label="Analysis breadcrumb" className="run-breadcrumb">
          <Link href="/dashboard?view=live-runs">Live Runs</Link>
          <span aria-hidden="true">/</span>
          <Link href={scenario}>{run.title}</Link>
        </nav>
        <div className="run-heading">
          <div>
            <h1>Live analysis</h1>
            <p>{run.title}</p>
          </div>
          {active && run.cancellationSupported && (
            <Button
              size="small"
              variant="outline"
              ref={trigger}
              disabled={cancelling}
              onClick={() => {
                dialog.current?.showModal();
                stay.current?.focus();
              }}
            >
              Cancel analysis
            </Button>
          )}
        </div>
        <div className="run-header-states" role="status">
          <span className="run-tag" data-status={run.status}>
            {stateLabel[run.status]}
          </span>
          <span className="run-connection">
            <Radio size={16} aria-hidden="true" />
            {connectionLabel[connection]}
          </span>
          {(run.source === "demo" || run.fixture) && (
            <span className="run-tag">Development demo</span>
          )}
          {(connection === "polling" || connection === "offline") && (
            <button
              className="rounded px-1 text-xs font-semibold text-primary underline"
              onClick={reconnect}
            >
              Reconnect
            </button>
          )}
        </div>
      </header>
      {error && (
        <Notice tone="error">
          {error}{" "}
          {active && !cancelling && (
            <button className="ml-2 underline" onClick={reconnect}>
              Reconnect
            </button>
          )}
        </Notice>
      )}
      {run.status === "failed" && (
        <Notice tone="error">
          {current && `${current.label}. `}
          {failureMessage(run.failure)}{" "}
          <Link className="underline" href={scenario}>
            Return to scenario
          </Link>
        </Notice>
      )}
      {run.status === "cancelled" && (
        <Notice>
          Cancellation confirmed.{" "}
          <Link className="underline" href={scenario}>
            Return to your saved scenario
          </Link>
          .
        </Notice>
      )}
      {resultReady && (
        <Notice tone="success">
          The run is complete.{" "}
          <Link className="underline" href={results}>
            Open results overview
          </Link>
          .
        </Notice>
      )}
      {run.status === "completed" && !resultReady && (
        <Notice>Analysis finished. Checking whether the saved result is ready.</Notice>
      )}
      {active && !run.cancellationSupported && <p>Cancellation is awaiting backend support.</p>}

      <section className="run-progress" aria-labelledby="progress-heading">
        <div className="run-progress-main">
          <div>
            <p className="run-eyebrow">Current stage</p>
            <h2 id="progress-heading" aria-live="polite" aria-atomic="true">
              {resultReady ? "Analysis complete" : (current?.label ?? "Preparing the run")}
            </h2>
          </div>
          <Elapsed run={run} />
        </div>
        {active && current && <p className="run-stage-detail">{current.detail}</p>}
        <div className="run-meter" aria-hidden="true">
          {stages.map(({ id }) => (
            <span key={id} data-stage={run.stages[id].status} />
          ))}
        </div>
        <p className="run-progress-caption">
          <CircleCheck size={16} aria-hidden="true" />
          {completed} of 7 stages complete
          {active && run.source === "demo" && (
            <span>Leaving this page keeps the demo running.</span>
          )}
        </p>
      </section>
      <div className="run-grid">
        <div className="run-main">
          <AgentNetwork run={run} />
          <EvidenceAndDebate run={run} />
        </div>
        <Workflow run={run} />
        <aside className="run-feed">
          <RunActivity run={run} />
          <Link className="run-scenario-link" href={scenario}>
            Open scenario <ArrowUpRight size={16} aria-hidden="true" />
          </Link>
        </aside>
      </div>

      <dialog
        ref={dialog}
        aria-labelledby="cancel-analysis-title"
        className="run-cancel"
        onCancel={(event) => {
          if (cancelling) event.preventDefault();
        }}
        onClose={() => trigger.current?.focus()}
      >
        <h2 id="cancel-analysis-title">Cancel this analysis?</h2>
        <p>Your saved scenario stays available. The run stops when cancellation is confirmed.</p>
        {error && <Notice tone="error">{error}</Notice>}
        <div className="run-cancel-actions">
          <Button
            ref={stay}
            variant="outline"
            size="small"
            disabled={cancelling}
            onClick={() => dialog.current?.close()}
          >
            Continue analysis
          </Button>
          <Button
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            size="small"
            disabled={cancelling}
            onClick={() =>
              void cancel().then((confirmed) => {
                if (confirmed) dialog.current?.close();
              })
            }
          >
            {cancelling ? "Cancelling…" : "Confirm cancellation"}
          </Button>
        </div>
      </dialog>
    </div>
  );
}
