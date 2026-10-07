/** Visitor-facing copy for failed dashboard loads. */

const WAKE_PATTERN =
  /failed to fetch|networkerror|load failed|network request failed|request failed \((502|503|504)\)/i;

export function visitorLoadMessage(error: unknown): string {
  const raw = error instanceof Error ? error.message : "";
  if (WAKE_PATTERN.test(raw)) {
    return "The service is waking up. Free hosts can take about a minute. Use Refresh to try again.";
  }
  return "This view could not be loaded. Use Refresh to try again.";
}
