const PATTERN = /[\][!&*~?@]/;

function limitElements(limit) {
  const text = String(limit ?? "").trim();
  if (!text || PATTERN.test(text)) return [];
  return text.split(/\s*[,:]\s*/);
}

/**
 * Whether one run names one host, the rule `GET /api/v1/operations?host=` applies.
 * Only the mock API needs it. An `ansible.run` names a host by an exact element of its
 * `--limit`; a group, `all`, an empty limit and a pattern name none. An
 * `ansible.accept-host` names the address it connected to, in any inventory.
 */
export function ansibleRunNamesHost(payload, inventory, host) {
  if (payload?.task === "ansible.accept-host") {
    return Boolean(host?.address) && payload.host === host.address;
  }
  if (payload?.cluster !== inventory) return false;
  const elements = limitElements(payload.limit);
  return elements.includes(host?.name) || (Boolean(host?.address) && elements.includes(host.address));
}
