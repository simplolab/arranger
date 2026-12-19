/**
 * Settings an operator changes without rebuilding the image.
 *
 * nginx serves `/config.js` from its ConfigMap before the bundle loads, so the
 * thresholds can be configured at deployment time.
 * `vite dev` has no nginx, so the build-time VITE_* values stay as the fallback.
 */
import { authGateOn } from "@/utils/session";

const runtime = typeof window === "undefined" ? {} : window.__ARRANGER_VIEW__ || {};

function number(value, fallback) {
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback;
}

/** A catalog sync older than this is labelled Stale. */
export const SYNC_STALE_MINUTES = number(
  runtime.syncStaleMinutes ?? import.meta.env.VITE_SYNC_STALE_MINUTES,
  1440
);

/** How often the open page re-reads the feed. A hidden tab polls not at all. */
export const REFRESH_SECONDS = number(
  runtime.refreshSeconds ?? import.meta.env.VITE_REFRESH_SECONDS,
  30
);

/** How long the footer aphorism stays before the next one replaces it. */
export const APHORISM_SECONDS = number(
  runtime.aphorismSeconds ?? import.meta.env.VITE_APHORISM_SECONDS,
  180
);

/**
 * Half-built pages and filters, enabled per environment.
 *
 * An experiment lives in the same image as the rest of the UI, so switching a
 * stand onto it — or turning it off — is an apply, not a rebuild.
 */
function csvSet(value) {
  return new Set(
    String(value ?? "")
      .split(",")
      .map((name) => name.trim())
      .filter(Boolean)
  );
}

const EXPERIMENTS = csvSet(runtime.experiments ?? import.meta.env.VITE_EXPERIMENTS);

export function experimentEnabled(name) {
  return EXPERIMENTS.has(name);
}

/**
 * Environment names that can show vacant. Empty: nobody is marked.
 */
export const VACANT_TTL_ENVIRONMENTS = csvSet(
  runtime.vacantTtlEnvironments ?? import.meta.env.VITE_VACANT_TTL_ENVIRONMENTS
);

const VACANT_TTL_DAYS_MAX = 30;

function dayCount(value, fallback) {
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed >= 1 && parsed <= VACANT_TTL_DAYS_MAX
    ? parsed
    : fallback;
}

/** Idle days before vacant, when the environment has no `ttl` label. Cluster default 3. */
export const VACANT_TTL_DAYS = dayCount(
  runtime.vacantTtlDays ?? import.meta.env.VITE_VACANT_TTL_DAYS,
  3
);

const DEFAULT_GRAFANA_URL = "";

function httpUrl(value, fallback) {
  const text = String(value ?? "")
    .trim()
    .replace(/\/$/, "");
  return /^https?:\/\//i.test(text) ? text : fallback;
}

/** Grafana host for namespace dashboards and CodeBuild CloudWatch Explore. */
export const GRAFANA_URL = httpUrl(
  runtime.grafanaUrl ?? import.meta.env.VITE_GRAFANA_URL,
  DEFAULT_GRAFANA_URL
);

/**
 * Whether this stand asks who is signed in. Anything but `true` — including
 * a local `vite dev` page, where `/config.js` is empty — leaves the header
 * alone and does not call the login gate.
 */
export const KEYCLOAK_AUTH = authGateOn(
  runtime.keycloakAuth ?? import.meta.env.VITE_KEYCLOAK_AUTH
);
