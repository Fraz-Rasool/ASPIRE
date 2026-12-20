"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useRef, useState } from "react";
import { manageScenario } from "@/app/(workspace)/scenarios/actions";
import { useHydrated } from "@/application/hooks/use-hydrated";
import {
  isActiveRun,
  resultFixtures,
  type FixtureId,
  type RunLink,
} from "@/domain/contracts/analysis";
import type { Scenario } from "@/domain/schemas/scenario";
import { Button } from "@/presentation/components/ui/button";
import { Notice } from "@/presentation/components/feedback/notice";

export function ScenarioActions({
  scenario,
  permanentDelete,
  detail = false,
  latestRun,
}: {
  scenario: Scenario;
  permanentDelete: boolean;
  detail?: boolean;
  latestRun?: RunLink;
}) {
  const router = useRouter();
  const hydrated = useHydrated();
  const warningId = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const openButton = useRef<HTMLButtonElement>(null);
  const cancelButton = useRef<HTMLButtonElement>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [fixture, setFixture] = useState<FixtureId>("standard");
  const startLock = useRef(false);
  const startKey = useRef<string>();
  const activeRun = latestRun && isActiveRun(latestRun) ? latestRun : undefined;
  const [error, setError] = useState("");

  async function act(operation: "duplicate" | "delete" | "run") {
    if (startLock.current) return;
    startLock.current = true;
    setBusy(true);
    setError("");
    try {
      if (operation === "run") startKey.current ??= crypto.randomUUID();
      const result = await manageScenario(
        scenario.id,
        operation,
        operation === "run" ? fixture : undefined,
        operation === "run" ? startKey.current : undefined,
      );
      if (!result.ok) {
        setError(result.message);
        return;
      }
      if (operation === "delete") {
        dialog.current?.close();
        if (detail) router.push("/scenarios");
        else router.refresh();
      } else if (operation === "duplicate" && result.id) {
        router.push(`/scenarios/${result.id}`);
      } else if (operation === "run" && result.id) {
        startKey.current = undefined;
        router.push(`/runs/${encodeURIComponent(result.id)}/live`);
      }
    } catch {
      setError("Could not reach the service. Please try again.");
    } finally {
      startLock.current = false;
      setBusy(false);
    }
  }

  const title = scenario.title || "Untitled draft";

  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap gap-2">
        <Button asChild size="small" variant="outline">
          <Link href={`/scenarios/${scenario.id}/edit`}>Edit</Link>
        </Button>
        <Button
          size="small"
          variant="outline"
          disabled={!hydrated || busy}
          onClick={() => void act("duplicate")}
        >
          Duplicate
        </Button>
        <Button
          ref={openButton}
          size="small"
          variant="ghost"
          className="text-destructive"
          disabled={!hydrated || busy}
          onClick={() => {
            setError("");
            dialog.current?.showModal();
            setDialogOpen(true);
            cancelButton.current?.focus();
          }}
        >
          {permanentDelete ? "Review deletion" : "Delete"}
        </Button>
        {activeRun && (
          <Button asChild size="small">
            <Link href={`/runs/${activeRun.runId}/live`}>Resume analysis</Link>
          </Button>
        )}
        {latestRun?.result && (
          <Button asChild size="small" variant="outline">
            <Link href={`/runs/${latestRun.runId}/results`}>View results</Link>
          </Button>
        )}
        {detail && !activeRun && (
          <Button size="small" disabled={!hydrated || busy} onClick={() => void act("run")}>
            {latestRun?.status === "failed" ? "Retry analysis" : "Run analysis"}
          </Button>
        )}
      </div>
      {detail && scenario.status === "Saved" && !activeRun && (
        <details className="text-sm text-muted-foreground">
          <summary className="cursor-pointer text-primary">Demo run settings</summary>
          <label className="mt-2 flex flex-wrap items-center gap-2">
            Development fixture
            <select
              className="rounded-lg border border-input bg-surface px-2 py-1.5"
              disabled={!hydrated || busy}
              value={fixture}
              onChange={(event) => setFixture(event.target.value as FixtureId)}
            >
              <option value="standard">Standard workflow</option>
              <option value="no-debate">No debate needed</option>
              <option value="three-rounds">Three debate rounds</option>
              <option value="limited">Limited evidence</option>
              <option value="retry">Stage retry succeeds</option>
              <option value="failed">Terminal failure</option>
              <option value="reconnect">Connection interruption</option>
              <optgroup label="Results overview">
                {Object.entries(resultFixtures).map(([id, label]) => (
                  <option value={id} key={id}>
                    {label}
                  </option>
                ))}
              </optgroup>
            </select>
          </label>
          <p className="mt-1">
            This demo uses timed fixtures and sends no business details to an analysis service.
          </p>
        </details>
      )}
      {busy && <p role="status">Working…</p>}
      {error && !dialogOpen && <Notice tone="error">{error}</Notice>}
      <dialog
        ref={dialog}
        aria-label={`Delete ${title}`}
        aria-describedby={warningId}
        className="w-[min(calc(100%-2rem),28rem)] rounded-2xl border border-border bg-card p-5 text-foreground shadow-menu backdrop:bg-black/55"
        onCancel={(event) => {
          if (busy) event.preventDefault();
        }}
        onClose={() => {
          setDialogOpen(false);
          openButton.current?.focus();
        }}
      >
        <h2 className="text-lg font-semibold">
          {permanentDelete ? "Permanently delete this scenario?" : "Delete scenario?"}
        </h2>
        <div id={warningId} className="my-3 grid gap-2">
          {permanentDelete ? (
            <>
              <p>
                Export any PDF reports you want to keep before deleting. This permanently deletes{" "}
                <strong>{title}</strong>, its analysis history and its reports from ASPIRE.
              </p>
              <p>PDFs already downloaded to your device remain there.</p>
            </>
          ) : (
            <p>
              <strong>{title}</strong> will be removed from your scenario list.
            </p>
          )}
        </div>
        {permanentDelete && !busy && (
          <Link href="/memory" className="text-sm font-medium text-primary underline">
            Open Memory to export reports
          </Link>
        )}
        {error && <Notice tone="error">{error}</Notice>}
        <div className="mt-4 flex flex-wrap justify-end gap-2">
          <Button
            ref={cancelButton}
            size="small"
            variant="outline"
            disabled={busy}
            onClick={() => dialog.current?.close()}
          >
            Cancel
          </Button>
          <Button
            size="small"
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            disabled={busy}
            onClick={() => void act("delete")}
          >
            {busy
              ? "Deleting…"
              : permanentDelete
                ? "Permanently delete scenario"
                : "Delete scenario"}
          </Button>
        </div>
      </dialog>
    </div>
  );
}
