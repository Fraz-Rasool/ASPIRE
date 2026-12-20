export const IDLE_MS = 60 * 60_000;
export const RECOVERY_MS = 10 * 60_000;
export const ATTEMPT_WINDOW_MS = 10 * 60_000;
export const MAX_ATTEMPTS = 5;
export const LOCKOUT_MS = 5 * 60_000;
export const RESEND_MS = 60_000;

const workspaceDestination = /^\/dashboard\?view=(?:scenarios|live-runs|results|memory)$/;
const scenarioDestination =
  /^\/scenarios(?:\/(?:new|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}(?:\/edit)?))?$/i;
const analysisDestination =
  /^\/runs\/[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\/(?:live|results(?:\/(?:agents|market-intel|details|confidence))?)$/;
const workspaceRunDestination =
  /^\/dashboard\?view=(?:live-runs|results)&run=[a-z0-9-]{1,64}#run-summary$/;

export function isWorkspaceDestination(value: unknown): value is string {
  return (
    typeof value === "string" &&
    value === value.trim() &&
    (value === "/dashboard" ||
      value === "/memory" ||
      value === "/settings" ||
      workspaceDestination.test(value) ||
      scenarioDestination.test(value) ||
      analysisDestination.test(value) ||
      workspaceRunDestination.test(value))
  );
}

export function safeDestination(value: unknown): string {
  return isWorkspaceDestination(value) ? value : "/dashboard";
}
