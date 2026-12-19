/**
 * State of one event's dot in the operation log. A start event stays `running`
 * only while its operation is still running; once the operation has finished it
 * is `started`, a neutral dot.
 */
export function eventDotState(eventStatus, operationRunning) {
  if (eventStatus === "running" && !operationRunning) return "started";
  return eventStatus;
}
