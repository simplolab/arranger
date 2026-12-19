/** A concrete DNS name. Wildcards and bare IPs are not a page to open. */
const INGRESS_HOST =
  /^(?=.{1,253}$)(?=.*[a-z])[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/i;

/** Hostnames from an index row, in order, safe to put after `https://`. */
export function ingressHosts(values) {
  if (!Array.isArray(values)) return [];
  const out = [];
  for (const value of values) {
    if (typeof value !== "string") continue;
    const host = value.trim().toLowerCase().replace(/\.$/, "");
    if (!host || host.startsWith("*.") || !INGRESS_HOST.test(host)) continue;
    if (!out.includes(host)) out.push(host);
  }
  return out;
}

export function ingressHref(host) {
  return `https://${host}`;
}
