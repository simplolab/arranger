/** Who is signed in, when the Keycloak gate is in front of this site. */

export const KEYCLOAK_ISSUER = globalThis.__ARRANGER_VIEW__?.keycloakIssuer || "";
export const KEYCLOAK_CLIENT_ID = "arranger-view";

/** Only the exact on flag. Missing, false, or a leftover placeholder stays off. */
export function authGateOn(value) {
  return value === true || value === "true";
}

/**
 * A profile is a JSON object with a name. HTML from nginx, and a body with
 * no name, are the gate being off.
 */
export function sessionFromUserinfo(body) {
  if (!body || typeof body !== "object" || Array.isArray(body)) return null;
  const name = [body.preferredUsername, body.user, body.email]
    .map((value) => (typeof value === "string" ? value.trim() : ""))
    .find(Boolean);
  if (!name) return null;
  const email = typeof body.email === "string" ? body.email.trim() : "";
  return { name, title: email && email !== name ? email : name };
}

/**
 * Clear the site cookie, end the Keycloak session, then open this stand's
 * login page. Keycloak only follows that return address when the client
 * lists it under Valid post logout redirect URIs.
 */
export function logoutHref({
  origin,
  issuer = KEYCLOAK_ISSUER,
  clientId = KEYCLOAK_CLIENT_ID,
}) {
  if (!issuer) return "/oauth2/sign_out";
  const returnTo = new URL("/oauth2/sign_in", origin);
  const endSession = new URL(
    `${String(issuer).replace(/\/$/, "")}/protocol/openid-connect/logout`,
  );
  endSession.searchParams.set("client_id", clientId);
  endSession.searchParams.set("post_logout_redirect_uri", returnTo.toString());
  const signOut = new URL("/oauth2/sign_out", origin);
  signOut.searchParams.set("rd", endSession.toString());
  return `${signOut.pathname}${signOut.search}`;
}

/** Dark enough for a white initial. Order is fixed so a name keeps its colour. */
export const PROFILE_COLORS = [
  "bg-slate-700",
  "bg-sky-700",
  "bg-indigo-700",
  "bg-violet-700",
  "bg-rose-700",
  "bg-orange-700",
  "bg-emerald-700",
  "bg-teal-700",
];

export function profileColor(name) {
  const text = String(name || "").trim().toLowerCase();
  let hash = 0;
  for (let i = 0; i < text.length; i += 1) {
    hash = (hash * 31 + text.charCodeAt(i)) >>> 0;
  }
  return PROFILE_COLORS[hash % PROFILE_COLORS.length];
}

export async function loadSession(fetchImpl = globalThis.fetch) {
  let response;
  try {
    response = await fetchImpl("/oauth2/userinfo", {
      headers: { accept: "application/json" },
      credentials: "same-origin",
    });
  } catch {
    return null;
  }
  if (!response?.ok) return null;
  const type = response.headers?.get?.("content-type") || "";
  if (!type.includes("application/json")) return null;
  try {
    return sessionFromUserinfo(await response.json());
  } catch {
    return null;
  }
}
