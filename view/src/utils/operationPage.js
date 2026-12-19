/** The page of one operation. A hash names one of its events. */
export function operationPageTo(operationId, eventId) {
  const to = { name: "operation", params: { operationId: String(operationId) } };
  if (eventId) to.hash = `#${operationEventAnchor(eventId)}`;
  return to;
}

export function operationEventAnchor(eventId) {
  return `event-${eventId}`;
}
