"use client";

import { useEffect, useId, useRef, useState } from "react";
import { FileDown } from "lucide-react";
import { Button } from "@/presentation/components/ui/button";
import { Notice } from "@/presentation/components/feedback/notice";
import { useReportDownload } from "@/application/hooks/use-report-download";
import { reportSections } from "@/domain/contracts/report";

export function ExportReport({
  runId,
  title,
  completedAt,
  limited,
  available,
  demo,
}: {
  runId: string;
  title: string;
  completedAt: string;
  limited: boolean;
  available: boolean;
  demo: boolean;
}) {
  const label = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  const { pending, message, download, cancel, clear } = useReportDownload(runId);
  useEffect(() => {
    if (open && !dialog.current?.open) dialog.current?.showModal();
  }, [open]);
  return (
    <>
      <Button
        ref={trigger}
        variant="outline"
        size="small"
        onClick={() => {
          clear();
          setOpen(true);
        }}
      >
        <FileDown size={16} aria-hidden="true" /> Export Report
      </Button>
      {open && (
        <dialog
          ref={dialog}
          aria-labelledby={label}
          onClose={() => {
            cancel();
            setOpen(false);
            trigger.current?.focus();
          }}
          className="m-auto max-h-[85dvh] w-[min(33rem,calc(100%-2rem))] overflow-y-auto rounded-2xl border border-border bg-card p-5 text-foreground shadow-menu backdrop:bg-foreground/35 sm:p-6"
        >
          <div className="grid gap-3">
            <h2 id={label} className="text-xl font-semibold">
              Export analysis report
            </h2>
            <p className="break-words">{title}</p>
            <p className="text-sm text-muted-foreground">
              Completed {completedAt.slice(0, 10)} UTC · Run {runId.slice(0, 8)} · PDF
            </p>
            {demo && (
              <p className="text-sm font-medium text-primary">
                Example report · Synthetic development analysis
              </p>
            )}
            <ul className="list-disc space-y-1 pl-5 text-sm">
              {reportSections.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
            {limited && (
              <Notice>
                Limited evidence applies to this run. The PDF includes the evidence limit and
                confidence cap.
              </Notice>
            )}
            {!available && (
              <Notice>
                PDF export is unavailable because the report service or historical scenario snapshot
                is missing.
              </Notice>
            )}
            {message && <Notice tone="error">{message}</Notice>}
            {pending && (
              <p role="status" className="text-sm text-muted-foreground">
                Preparing your PDF…
              </p>
            )}
            <div className="flex flex-wrap justify-end gap-2">
              <Button variant="outline" onClick={() => dialog.current?.close()}>
                Cancel
              </Button>
              <Button
                disabled={!available || pending}
                onClick={async () => {
                  if (await download()) dialog.current?.close();
                }}
              >
                Download PDF
              </Button>
            </div>
          </div>
        </dialog>
      )}
    </>
  );
}
