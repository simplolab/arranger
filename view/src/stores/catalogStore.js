import { defineStore } from "pinia";
import { client, API_ENDPOINTS, unwrapOperations } from "@/services/api";
import { compareByLastActivity, driftCounts, environmentStandStatus, environmentOwner, lastOperationMs, naturalNameCompare } from "@/utils/format";
import { operationsInWindow } from "@/utils/redFindingsJournal";
import { standTornDown } from "@/utils/standLamp";
import {
  lampOnlyStands,
  redEnvironments,
  redServicePairs,
  redServicesOnStands,
  redTestPairs,
} from "@/utils/redPairs";
import { isJobWorkload } from "@/utils/jobWorkload";
import { standIsOccupied } from "@/utils/standOccupied";
import {
  isExactOpsKind,
  parseOpsChangedFilter,
  parseOpsKindFilter,
  parseOpsScopeFilter,
  parseOpsStatusFilter,
  changeFilterVisible,
} from "@/utils/opsFilters";
import { DEFAULT_OPS_DAYS, calendarWindowStart, opsDaysParam, viewerTimezone } from "@/utils/opsDays";
import { usersDaysParam } from "@/utils/userDirectory";
import { environmentOpsSearch } from "@/utils/environmentOpsQuery";
import { stackOperationsSearch, stackTenantOperationsSearch } from "@/utils/stackPage";
import { ansibleHostOperationsSearch, ansibleInventoryOperationsSearch } from "@/utils/ansibleInventory";
import { SLOW_REFRESH_MS, liveFeeds } from "@/utils/liveFeeds";
import { anyStackRunning } from "@/utils/stackChange";
import { runLimited } from "@/utils/runLimited";
import { bulkSnapshotNames, mergeBulkSnapshots } from "@/utils/snapshotBulk";
import { staleSnapshots } from "@/utils/standChange";
import { linkedTaskError, terminalTask, validTaskOffset } from "@/utils/taskRunner";
import { FINISH_CUTS, finishCutQuery } from "@/utils/mutatingCounts";
import { opsApiFilters, pulseEnvironments } from "@/utils/opsPulseFilters";

/** The page calls it k8s; the event log, and so the API, calls it deployment. */
const API_KIND = {
  k8s: "deployment",
  build: "build",
  terraform: "terraform",
  ansible: "ansible",
  test: "test",
  manual: "manual",
};

/** Day buckets follow the viewer's clock, not the server's. */
function timezone() {
  return encodeURIComponent(viewerTimezone());
}

/** Tenant, environment, type, stack and inventory. Outcome chips are not part of it. */
function opsFilterSlice(state) {
  return {
    tenant: state.opsTenantFilter,
    environment: state.opsEnvFilter,
    kind: state.opsKindFilter,
    stack: state.opsStackFilter,
    inventory: state.opsInventoryFilter,
  };
}

/**
 * Totals of the four finish cuts, each asked of the operations feed with the
 * query its tile links to, so a tile and its list cannot disagree.
 */
async function finishTotals(days, filters = {}) {
  const names = Object.keys(FINISH_CUTS);
  const pages = await Promise.all(
    names.map((name) => {
      const query = new URLSearchParams({
        ...finishCutQuery(name, days, { limit: "1", ...filters }),
        tz: viewerTimezone(),
      });
      return client.get(`${API_ENDPOINTS.operations}?${query}`);
    })
  );
  return Object.fromEntries(
    names.map((name, i) => [name, unwrapOperations(pages[i]).total ?? 0])
  );
}

function k8sStateErrorMessage(err) {
  if (err?.status === 501) return "Cluster snapshot is not configured on this API";
  if (err?.status === 404) {
    const detail = err?.data?.detail;
    if (typeof detail === "string" && detail.startsWith("no k8s state index")) {
      return "No cluster snapshot for this environment";
    }
    return "This API does not serve cluster snapshots yet";
  }
  return err?.message || String(err);
}

/** One in-flight snapshot fetch per environment, so sidebar and page share it. */
const k8sStateInflight = new Map();

/** One pass over every k8s-state index, shared by Statistics and the sidebar filter. */
let snapshotPlacementsInflight = null;

/**
 * Stand snapshots read at once. One request per stand, a hundred of them, sent
 * together made the API answer everything else late; a few at a time keeps the
 * rest of the page quick and the whole pass only a little slower.
 */
const SNAPSHOT_CONCURRENCY = 8;

/**
 * An API that has `GET /k8s-states` answers every snapshot in one request. One
 * that has not (404) is remembered, so the page does not ask again every poll;
 * it reads stand by stand, as before.
 */
let bulkSnapshotsUnsupported = false;

async function fetchBulkSnapshots() {
  if (bulkSnapshotsUnsupported) return null;
  try {
    const body = await client.get(API_ENDPOINTS.k8sStates);
    return body && typeof body.environments === "object" && !Array.isArray(body.environments)
      ? body
      : null;
  } catch (err) {
    if (err?.status === 404) {
      bulkSnapshotsUnsupported = true;
      return null;
    }
    throw err;
  }
}
let cephClustersInflight = null;

/** Ignore a service fetch that the reader already navigated away from. */
let serviceSelectId = 0;
/** The Builds card on a service page looks this far back, apart from the list's window. */
const SERVICE_BUILDS_DAYS = 30;

/** Ignore a stack fetch that the reader already navigated away from. */
let stackSelectId = 0;

/** Ignore a tenant fetch that the reader already navigated away from. */
let stackTenantSelectId = 0;

/** Ignore a host fetch that the reader already navigated away from. */
let ansibleHostSelectId = 0;

/** Ignore a group fetch that the reader already navigated away from. */
let ansibleInventorySelectId = 0;

/** Ignore an environment ops fetch after the reader already picked another window. */
let environmentLoadId = 0;

/** Ignore a stand-feed page after the reader already picked another page or chip. */
let environmentFeedId = 0;

/** Ignore a task page after the reader already picked another page or status. */
let taskMonitorLoadId = 0;

/** Ignore an environments reload after the reader already picked another window. */
let pulseEnvironmentLoadId = 0;

/** Each stand's last apply or delete as of the last stand list, to see when it changes. */
let standSignatures = new Map();

/** One in-flight snapshot scan per service for Also deployed in. */
const deployedEnvsInflight = new Map();

/** How many snapshots still list each service. Catalog mapping is a different count. */
function countSnapshotServices(k8sStateByEnv, envNames) {
  const counts = {};
  for (const envName of envNames) {
    const services = k8sStateByEnv[envName]?.services || [];
    for (const row of services) {
      const name = row.service;
      if (!name) continue;
      counts[name] = (counts[name] || 0) + 1;
    }
  }
  return counts;
}

/** Enough for the service page when the name is on a snapshot but not in the catalog. */
function catalogStub(serviceName) {
  return {
    name: serviceName,
    description: null,
    service_type: null,
    pattern: null,
    class_name: null,
    environments: [],
    dependencies: [],
    repos: [],
  };
}

function envMatchesSidebarQuery(store, env, query) {
  if (!query) return true;
  if (env.name.toLowerCase().includes(query)) return true;
  if (env.tenant.toLowerCase().includes(query)) return true;
  if (environmentOwner(env).name.toLowerCase().includes(query)) return true;
  if (!store.snapshotsEnabled) {
    return store.services.some((service) =>
      service.environments?.includes(env.name) && service.name.toLowerCase().includes(query)
    );
  }
  return (store.liveK8sStateByEnv[env.name]?.services || []).some((row) =>
    String(row.service || "")
      .toLowerCase()
      .includes(query)
  );
}

/** Tenant → environment groups after All / With services and the sidebar filter. Unsorted. */
function filteredEnvironmentGroups(store) {
  const query = store.envQuery.trim().toLowerCase();
  // "With services" waits for the snapshots; until they arrive every stand stays listed.
  const occupiedOnly = store.snapshotsEnabled && store.envScope === "deployed" && store.snapshotPlacementsLoaded;

  return store.tenants
    .map((tenant) => {
      const environments = store.environments
        .filter((env) => env.tenant === tenant.name)
        .filter((env) => !occupiedOnly || store.standOccupied(env.name))
        .filter((env) => envMatchesSidebarQuery(store, env, query))
        .map((env) => ({
          ...env,
          lastOp: env.last_operation,
          serviceCount: env.service_count,
        }));

      return { tenant, environments };
    })
    .filter((row) => row.environments.length > 0);
}

/**
 * Environment-first model: tenants hold environments, an environment holds the
 * services deployed into it plus the operations that touched it.
 */
export const useCatalogStore = defineStore("catalog", {
  state: () => ({
    syncMeta: null,
    health: null,
    tenants: [],
    environments: [],
    services: [],
    servicesByEnv: {},
    opsByEnv: {},
    opsByEnvDays: {},
    envFeed: [],
    envFeedTotal: null,
    envFeedEnv: "",
    envFeedQuery: null,
    snapshotsEnabled: true,
    k8sStateByEnv: {},
    k8sStateErrors: {},
    k8sStateLoading: {},
    deployedEnvsByService: {},
    deployedEnvsLoading: {},
    deployedEnvsErrors: {},
    snapshotEnvCountByService: {},
    snapshotPlacementsLoaded: false,
    statsLoadedAt: 0,
    /** Newest image builds in the last 30 days, for the catalog service list. */
    catalogBuilds: [],
    catalogBuildsLoaded: false,
    serviceOperations: [],
    /** Builds of the open service in the last 30 days, whatever window the list is on. */
    serviceBuilds: [],
    stackOperations: [],
    /** Deploys and destroys across every stack of the open terraform tenant. */
    stackTenantOperations: [],
    ansibleHostOperations: [],
    ansibleInventoryOperations: [],
    serviceDetail: null,
    serviceCatalogMissing: false,
    operationDetail: null,
    focusedOperation: null,
    terraformStacks: [],
    redServices: null,
    redTests: null,
    redServicesVia: "",
    redTestsVia: "",
    redServicesAt: 0,
    redTestsAt: 0,
    liveSlowAt: 0,
    driftRun: null,
    driftStacks: [],
    driftAvailable: true,
    driftDaily: null,
    stands: null,
    /** False once the API said 404/501: the Stands tab is then not offered. */
    standStatsAvailable: true,
    /** Null until the first answer. An empty list is a real zero, not "still loading". */
    cephClusters: null,
    /** Users rubric: null until the first answer, then the rows for `usersDays`. Opens on today. */
    users: null,
    usersDays: DEFAULT_OPS_DAYS,
    /** Ansible inventories for the sidebar. Empty when the API has no such path yet. */
    ansibleInventories: [],
    secretKeys: [],
    /** True after GET /api/v1/secret-keys answered. A 404 leaves this false. */
    secretKeysLoaded: false,
    /** False once the API says it has no secret-keys path. */
    secretKeysAvailable: true,
    activity: null,
    inventory: null,
    /** Operation counts of the four finish cuts in `statsDays`, from the operations feed. */
    finishTotals: null,
    quality: null,
    delivery: null,
    statsDays: 30,
    /** All, or deployed (snapshot lists a service besides namespace). */
    envScope: "all",
    envQuery: "",
    pulseDays: 1,
    /** Days and filters of the pulse request in flight, so a stale answer is dropped. */
    pulseRequest: "",
    pulse: null,
    opsEnvFilter: "",
    opsTenantFilter: "",
    opsStatusFilter: "all",
    opsKindFilter: "all",
    opsStackFilter: "",
    opsInventoryFilter: "",
    opsScopeFilter: "",
    /** "" | "true" | "false". Only meaningful for Terraform + Mutating. */
    opsChangedFilter: "",
    opsCommandFilter: "",
    /** The journal's **by** name: one name as a row shows it, or empty for everyone. */
    opsByFilter: "",
    /** Names for the **by** menu, for the window `opsUsersDays` names. Null until the first answer. */
    opsUsers: null,
    opsUsersDays: null,
    opsDaysFilter: DEFAULT_OPS_DAYS,
    opsOffset: 0,
    opsPageSize: 15,
    manualIssuePageSize: 10,
    opsPage: [],
    opsTotal: null,
    auditStatusFilter: "all",
    auditCommandFilter: "",
    auditDaysFilter: DEFAULT_OPS_DAYS,
    auditOffset: 0,
    auditPageSize: 15,
    auditPage: [],
    auditTotal: null,
    auditInvocation: null,
    /** CLI audit rows read for the Error block of an open operation, by invocation id. */
    operationInvocations: {},
    operationInvocationErrors: {},
    /** Operation chains read for the Chain block of an open operation, by trace id; null when none exists. */
    traces: {},
    traceErrors: {},
    taskStatusFilter: "all",
    taskOffset: 0,
    taskPageSize: 15,
    taskPage: [],
    taskTotal: null,
    linkedTask: null,
    controlPlaneHealth: null,
    taskSchedules: [],
    taskResults: {},
    taskResultLoading: {},
    taskResultErrors: {},
    loading: {
      init: false,
      environment: false,
      serviceDetail: false,
      stackDetail: false,
      stackTenant: false,
      ansibleHost: false,
      ansibleInventory: false,
      operations: false,
      audit: false,
      taskRunner: false,
      taskSchedules: false,
      stats: false,
      snapshotPlacements: false,
    },
    errors: {
      init: null,
      live: null,
      environment: null,
      k8sState: null,
      serviceDetail: null,
      stackDetail: null,
      stackTenant: null,
      ansibleHost: null,
      ansibleInventory: null,
      operations: null,
      focusedOperation: null,
      audit: null,
      auditInvocation: null,
      taskRunnerHealth: null,
      taskRunnerTasks: null,
      linkedTask: null,
      taskSchedules: null,
      stats: null,
      snapshotPlacements: null,
      drift: null,
      redServices: null,
      redTests: null,
      driftStats: null,
      delivery: null,
      standStats: null,
      cephClusters: null,
      users: null,
      secretKeys: null,
      pulse: null,
    },
  }),

  getters: {
    /**
     * The cluster snapshots as the app shows them: a stand whose last apply or
     * delete was a successful delete lists no services, whatever the snapshot
     * still holds. Every reader of the snapshots goes through this.
     */
    liveK8sStateByEnv(state) {
      const gone = new Set(state.environments.filter(standTornDown).map((env) => env.name));
      if (!gone.size) return state.k8sStateByEnv;
      const out = { ...state.k8sStateByEnv };
      for (const name of gone) {
        if (out[name]) out[name] = { ...out[name], services: [] };
      }
      return out;
    },

    /** Red stands with no red service left; see `lampOnlyStands`. */
    lampOnlyStands(state) {
      const listed = new Set(
        redEnvironments(redServicesOnStands(state.redServices, this.liveK8sStateByEnv)).map(
          (row) => row.environment
        )
      );
      return lampOnlyStands(state.environments, (env) => environmentStandStatus(env, this), state.redServices, listed);
    },

    environmentByName: (state) => (name) => state.environments.find((e) => e.name === name),

    servicesForEnvironment: (state) => (name) =>
      state.servicesByEnv[name] ?? state.services.filter((service) => service.environments?.includes(name)),

    /** Services last applied on the stand, from the k8s-state index. */
    deployedServices() {
      return (name) => {
        const rows = this.liveK8sStateByEnv[name]?.services || [];
        return rows.slice().sort((a, b) => naturalNameCompare(a.service, b.service));
      };
    },

    serviceTypeByName: (state) => (name) =>
      state.services.find((service) => service.name === name)?.service_type || null,

    /** Snapshot names that are always-on apps (not catalog bootstrap jobs). */
    deployedApps() {
      return (name) =>
        this.deployedServices(name).filter(
          (row) => !isJobWorkload(this.serviceTypeByName(row.service), row.service)
        );
    },

    /** Snapshot names whose catalog type is a Job (tests, migrate, bootstrap). */
    deployedJobs() {
      return (name) =>
        this.deployedServices(name).filter((row) =>
          isJobWorkload(this.serviceTypeByName(row.service), row.service)
        );
    },

    /** Stands whose snapshot still lists this service. */
    snapshotEnvironments() {
      const gone = new Set(this.environments.filter(standTornDown).map((env) => env.name));
      return (name) => (this.deployedEnvsByService[name] || []).filter((env) => !gone.has(env));
    },

    operationsForEnvironment: (state) => (name) => state.opsByEnv[name] || [],

    /** Environments the API reports as touched by a recorded operation. */
    activeEnvNames: (state) =>
      new Set(state.environments.filter((env) => env.last_operation).map((env) => env.name)),

    /** Home page: newest last-operation first. */
    environmentRows() {
      return filteredEnvironmentGroups(this)
        .map((row) => ({
          ...row,
          environments: row.environments.slice().sort(compareByLastActivity),
        }))
        .sort((a, b) => {
          const newestA = Math.max(0, ...a.environments.map(lastOperationMs));
          const newestB = Math.max(0, ...b.environments.map(lastOperationMs));
          if (newestB !== newestA) return newestB - newestA;
          return naturalNameCompare(a.tenant.name, b.tenant.name);
        });
    },

    /** k8s sidebar: A–Z, so a name is always in the same place. */
    sidebarEnvironmentRows() {
      return filteredEnvironmentGroups(this)
        .map((row) => ({
          ...row,
          environments: row.environments.slice().sort((a, b) => naturalNameCompare(a.name, b.name)),
        }))
        .sort((a, b) => naturalNameCompare(a.tenant.name, b.tenant.name));
    },

    /**
     * True when the snapshot the app shows lists a service other than namespace.
     * A successful delete empties that view even if the stored index still lists services.
     */
    standOccupied() {
      return (envName) => {
        const known = Object.prototype.hasOwnProperty.call(this.k8sStateByEnv, envName);
        const index = known ? this.liveK8sStateByEnv[envName] : null;
        return standIsOccupied({
          known,
          services: index ? index.services || [] : null,
          missing: this.k8sStateErrors[envName] === "No cluster snapshot for this environment",
        });
      };
    },

    /** Tenant → terraform stacks, filtered by the same sidebar query. */
    stackRows(state) {
      const query = state.envQuery.trim().toLowerCase();
      const stacks = state.terraformStacks.filter((stack) => stack.is_active !== false);
      const tenantNames = new Set(state.tenants.map((tenant) => tenant.name).filter(Boolean));
      for (const stack of stacks) {
        for (const tenant of stack.deployed_in_tenants || []) tenantNames.add(tenant);
      }

      return [...tenantNames]
        .sort(naturalNameCompare)
        .map((name) => {
          const tenantStacks = stacks
            .filter((stack) => (stack.deployed_in_tenants || []).includes(name))
            .filter((stack) => {
              if (!query) return true;
              return (
                name.toLowerCase().includes(query) ||
                String(stack.id).toLowerCase().includes(query) ||
                String(stack.description || "").toLowerCase().includes(query) ||
                String(stack.category || "").toLowerCase().includes(query)
              );
            })
            .sort((a, b) => naturalNameCompare(a.id, b.id));
          return { tenant: name, stacks: tenantStacks };
        })
        .filter((row) => row.stacks.length > 0);
    },

    /** Counts of the latest nightly drift scan, zeroed when no scan is loaded. */
    driftSummary(state) {
      return driftCounts(state.driftRun);
    },

    /** Has a scan to show at all: an older API and an empty run both read false. */
    hasDriftScan(state) {
      return Boolean(state.driftAvailable && state.driftRun && this.driftSummary.scanned);
    },

    /** What the scan found for one stack in one tenant, or null. */
    driftForStack: (state) => (tenant, stack) =>
      state.driftStacks.find((row) => row.tenant === tenant && row.stack === stack) || null,

    /**
     * Stacks that need someone. Infra drift first — it is the incident.
     *
     * A skipped stack is not here: it is the same stack every night, for a
     * reason nobody can act on tonight, and it would sit at the top of a list
     * meant to be short.
     */
    driftFindings(state) {
      return state.driftStacks
        .filter((row) => !["clean", "skipped"].includes(row.drift_status))
        .slice()
        .sort((a, b) => {
          const weight = (row) => (row.infra_drift ? 0 : row.drift_status === "error" ? 2 : 1);
          const diff = weight(a) - weight(b);
          if (diff) return diff;
          const resources =
            (b.infra_drift_resources || 0) + (b.pending_change_resources || 0) -
            ((a.infra_drift_resources || 0) + (a.pending_change_resources || 0));
          if (resources) return resources;
          return naturalNameCompare(`${a.tenant}/${a.stack}`, `${b.tenant}/${b.stack}`);
        });
    },

    /**
     * Stacks the scan called clean, by name. Kept out of the findings list and
     * shown on request: "in sync" is worth being able to look up, but two
     * hundred of them would bury the three stacks that need someone.
     */
    driftClean(state) {
      return state.driftStacks
        .filter((row) => row.drift_status === "clean")
        .slice()
        .sort((a, b) =>
          naturalNameCompare(`${a.tenant}/${a.stack}`, `${b.tenant}/${b.stack}`)
        );
    },

    /** Stacks the scan holds out by name, shown with the clean ones. */
    driftSkipped(state) {
      return state.driftStacks
        .filter((row) => row.drift_status === "skipped")
        .slice()
        .sort((a, b) =>
          naturalNameCompare(`${a.tenant}/${a.stack}`, `${b.tenant}/${b.stack}`)
        );
    },

    /**
     * Running is current; failed and succeeded are what the API counted over
     * the window, so the tiles hold for thirty days and not only for as many
     * operations as the browser happened to download.
     */
    opsPulse(state) {
      const since = state.pulseDays === "all" ? 0 : calendarWindowStart(state.pulseDays);
      const environments = pulseEnvironments(state.environments, {
        tenant: state.opsTenantFilter,
        environment: state.opsEnvFilter,
      });
      return {
        running: state.pulse?.running || 0,
        failed: state.pulse?.failed || 0,
        succeeded: state.pulse?.succeeded || 0,
        readOnlySucceeded: state.pulse?.readOnlySucceeded || 0,
        readOnlyFailed: state.pulse?.readOnlyFailed || 0,
        envsActive: environments.filter((env) => lastOperationMs(env) >= since).length,
        envsTotal: environments.length,
      };
    },

    /**
     * `loading` while the counts for the chosen window have not answered,
     * including right after the switch, so the old window's numbers are not
     * shown under the new label. `unavailable` when that answer failed.
     */
    pulseState(state) {
      const filterKey = JSON.stringify(opsApiFilters(opsFilterSlice(state)));
      const sameFilters = state.pulse?.filterKey === filterKey;
      const current = sameFilters && state.pulse?.days === state.pulseDays;
      const runningKnown = sameFilters && Boolean(state.pulse);
      if (current) return { loading: false, unavailable: false, runningKnown: true };
      if (state.errors.pulse) return { loading: false, unavailable: true, runningKnown };
      return { loading: true, unavailable: false, runningKnown };
    },

    /** Manual chip alone is one row per Jira ticket. A Statistics cut keeps operations. */
    opsGroupsManualByIssue() {
      return isExactOpsKind(this.opsKindFilter, "manual") && !this.opsScopeFilter;
    },

    opsEffectivePageSize() {
      return this.opsGroupsManualByIssue ? this.manualIssuePageSize : this.opsPageSize;
    },

    opsPageItemCount() {
      if (!this.opsGroupsManualByIssue) return this.opsPage.length;
      return new Set(
        this.opsPage.map((row) => row.payload?.issue || row.operation_id)
      ).size;
    },

    opsPageFrom() {
      return this.opsPageItemCount ? this.opsOffset + 1 : 0;
    },

    opsPageTo() {
      return this.opsOffset + this.opsPageItemCount;
    },

    opsHasPrev() {
      return this.opsOffset > 0;
    },

    opsHasNext() {
      if (this.opsTotal !== null) return this.opsOffset + this.opsPageItemCount < this.opsTotal;
      return this.opsPageItemCount >= this.opsEffectivePageSize;
    },

    opsPageNumber() {
      return Math.floor(this.opsOffset / this.opsEffectivePageSize) + 1;
    },

    opsPageCount() {
      if (!this.opsTotal) return this.opsPageItemCount ? 1 : 0;
      return Math.ceil(this.opsTotal / this.opsEffectivePageSize);
    },

    auditPageFrom() {
      return this.auditPage.length ? this.auditOffset + 1 : 0;
    },

    auditPageTo() {
      return this.auditOffset + this.auditPage.length;
    },

    auditPageNumber() {
      return Math.floor(this.auditOffset / this.auditPageSize) + 1;
    },

    auditPageCount() {
      if (!this.auditTotal) return this.auditPage.length ? 1 : 0;
      return Math.ceil(this.auditTotal / this.auditPageSize);
    },

    taskPageFrom() {
      return this.taskPage.length ? this.taskOffset + 1 : 0;
    },

    taskPageTo() {
      return this.taskOffset + this.taskPage.length;
    },

    taskPageNumber() {
      return Math.floor(this.taskOffset / this.taskPageSize) + 1;
    },

    taskPageCount() {
      if (!this.taskTotal) return this.taskPage.length ? 1 : 0;
      return Math.ceil(this.taskTotal / this.taskPageSize);
    },
  },

  actions: {
    async initialize() {
      this.loading.init = true;
      this.errors.init = null;
      try {
        const [health, syncMeta, tenants, environments, services, stacks] = await Promise.all([
          client.get(API_ENDPOINTS.health),
          client.get(API_ENDPOINTS.syncMeta),
          client.get(API_ENDPOINTS.tenants),
          client.get(this.environmentsPath()),
          client.get(API_ENDPOINTS.services),
          client.get(API_ENDPOINTS.terraformStacks),
        ]);
        this.health = health;
        this.snapshotsEnabled = health.k8s_snapshots ?? this.snapshotsEnabled;
        this.syncMeta = syncMeta;
        this.tenants = tenants;
        this.environments = environments;
        this.services = services;
        this.terraformStacks = stacks;
        await Promise.all([
          this.loadPulse(),
          this.loadTerraformDrift(),
          this.loadRedServices(),
          this.loadRedTests(),
          this.loadAnsibleInventories(),
        ]);
        this.liveSlowAt = Date.now();
      } catch (err) {
        this.errors.init = err.message || String(err);
        throw err;
      } finally {
        this.loading.init = false;
      }
    },

    /**
     * The stand list alone, for the stand page while a change runs. One small
     * request, so the stand's lamp and its services move together.
     */
    async refreshEnvironments() {
      try {
        this.environments = await client.get(this.environmentsPath());
        this.noteStandChanges();
        this.errors.live = null;
      } catch (err) {
        this.errors.live = err.message || String(err);
      }
    },

    /**
     * The service list of a stand is a snapshot read earlier, so a deploy is not
     * on it until it is read again. Whenever the stand list arrives, re-read the
     * snapshot of each stand in memory whose last apply or delete has changed
     * since. No extra request while nothing changes, on any page.
     */
    noteStandChanges() {
      const loaded = new Set(Object.keys(this.k8sStateByEnv));
      const { signatures, reload } = staleSnapshots(standSignatures, this.environments, loaded);
      standSignatures = signatures;
      for (const name of reload) {
        // Its failure is kept on the stand's snapshot state, not swallowed here.
        this.loadEnvironmentK8sState(name, { silent: true, force: true });
      }
    },

    /** Reads the stack list again, silently, as the poll does. */
    async refreshStacks() {
      try {
        this.terraformStacks = await client.get(API_ENDPOINTS.terraformStacks);
      } catch (err) {
        this.errors.live = err.message || String(err);
      }
    },

    /**
     * Silent poll of what changes on its own: the catalog sync, the environment
     * statuses, and the shared feeds `liveFeeds` picks for the page on screen.
     *
     * No loading flags and no error banner — a page that is already on screen
     * should not blink or turn red because one tick lost the network. The next
     * tick is seconds away, and a persistent outage shows up as a sync age that
     * stops moving.
     */
    async refreshLive({ page = null, force = false } = {}) {
      const slowDue = Date.now() - this.liveSlowAt >= SLOW_REFRESH_MS;
      const feeds = liveFeeds(page, { force, slowDue, stacksRunning: anyStackRunning(this.terraformStacks) });
      const journal = page === "findings";
      try {
        const [syncMeta, environments, stacks] = await Promise.all([
          client.get(API_ENDPOINTS.syncMeta),
          client.get(this.environmentsPath()),
          feeds.stacks ? client.get(API_ENDPOINTS.terraformStacks) : null,
          feeds.pulse && this.loadPulse(),
          feeds.drift && this.loadTerraformDrift(),
          feeds.redServices && this.loadRedServices({ journal, force }),
          feeds.redTests && this.loadRedTests({ journal, force }),
          (force || slowDue) && this.loadAnsibleInventories(),
          feeds.snapshots &&
            this.snapshotPlacementsLoaded &&
            this.loadSnapshotPlacements({ silent: true, force: true }),
        ]);
        this.syncMeta = syncMeta;
        this.environments = environments;
        this.noteStandChanges();
        if (stacks) this.terraformStacks = stacks;
        if (force || slowDue) this.liveSlowAt = Date.now();
        this.errors.live = null;
      } catch (err) {
        // Keep the data we already have, but stop claiming it is current: a
        // frozen page that still says "Live" is worse than no page at all.
        this.errors.live = err.message || String(err);
      }
    },

    /**
     * The counts behind the tiles on the environments page.
     *
     * Asked of the API rather than added up locally: the window runs to ninety
     * days, and no page can hold that many operations. Diffs and generates are
     * left out, the same cut as Statistics.
     */
    async loadPulse(days = this.pulseDays) {
      this.pulseDays = days;
      const filters = opsApiFilters(opsFilterSlice(this));
      const filterKey = JSON.stringify(filters);
      const request = `${days}|${filterKey}`;
      this.pulseRequest = request;
      const running = new URLSearchParams({
        status: "running",
        limit: "1",
        days: "all",
        tz: viewerTimezone(),
        ...filters,
      });
      try {
        const [totals, runningPage] = await Promise.all([
          finishTotals(days, filters),
          client.get(`${API_ENDPOINTS.operations}?${running}`),
        ]);
        if (request !== this.pulseRequest) return;
        this.pulse = {
          succeeded: totals.succeededMutating,
          failed: totals.failedMutating,
          readOnlySucceeded: totals.succeededReadOnly,
          readOnlyFailed: totals.failedReadOnly,
          running: unwrapOperations(runningPage).total || 0,
          days,
          filterKey,
        };
        this.errors.pulse = null;
      } catch (err) {
        if (request === this.pulseRequest) this.errors.pulse = err.message || String(err);
      }
    },

    /**
     * The latest nightly terraform drift scan.
     *
     * Never fatal: an API that predates these paths answers 404/501, and the
     * card then says no scan data instead of taking the page down with it. A
     * real failure is kept in `errors.drift` and shown inside that card only.
     */
    /**
     * Environment+service pairs whose last mutating operation failed.
     *
     * Same degrade as the drift card: an API that predates the path answers
     * 404/501 and the list stays empty instead of taking Findings down.
     */
    async loadRedServices({ journal = false, force = false } = {}) {
      if (
        journal &&
        !force &&
        this.redServicesVia === "journal" &&
        Date.now() - this.redServicesAt < 120000
      ) {
        return;
      }
      try {
        const body = await client.get(API_ENDPOINTS.redServices);
        const items = unwrapOperations(body).items;
        await this.loadRedServiceSnapshots(items, { force });
        this.redServices = items;
        this.errors.redServices = null;
        this.redServicesVia = "api";
        this.redServicesAt = Date.now();
      } catch (err) {
        if (err.status !== 404 && err.status !== 501) {
          this.errors.redServices = err.message || String(err);
          return;
        }
        if (!journal) {
          if (this.redServicesVia !== "journal") this.redServices = null;
          return;
        }
        try {
          const ops = await operationsInWindow((endpoint) => client.get(endpoint), {
            kind: "deployment",
            scope: "mutating",
          });
          const pairs = redServicePairs(ops);
          await this.loadRedServiceSnapshots(pairs, { force });
          this.redServices = pairs;
          this.errors.redServices = null;
          this.redServicesVia = "journal";
          this.redServicesAt = Date.now();
        } catch (journalErr) {
          this.errors.redServices = journalErr.message || String(journalErr);
        }
      }
    },

    /**
     * Snapshots of the stands a red list names, loaded before the list is shown.
     * Findings keeps a name only while the stand still runs it; without the
     * snapshot the row would show, then vanish when another page loaded it.
     */
    async loadRedServiceSnapshots(pairs, { force = false } = {}) {
      const names = [...new Set((pairs || []).map((row) => row?.environment).filter(Boolean))];
      const needed = force
        ? names
        : names.filter((name) => !Object.prototype.hasOwnProperty.call(this.k8sStateByEnv, name));
      await Promise.all(needed.map((name) => this.loadEnvironmentK8sState(name, { silent: true })));
    },

    /** Same degrade as the service list: a missing path is filled from the feed. */
    async loadRedTests({ journal = false, force = false } = {}) {
      if (
        journal &&
        !force &&
        this.redTestsVia === "journal" &&
        Date.now() - this.redTestsAt < 120000
      ) {
        return;
      }
      try {
        const body = await client.get(API_ENDPOINTS.redTests);
        this.redTests = unwrapOperations(body).items;
        this.errors.redTests = null;
        this.redTestsVia = "api";
        this.redTestsAt = Date.now();
      } catch (err) {
        if (err.status !== 404 && err.status !== 501) {
          this.errors.redTests = err.message || String(err);
          return;
        }
        if (!journal) {
          if (this.redTestsVia !== "journal") this.redTests = null;
          return;
        }
        try {
          const ops = await operationsInWindow((endpoint) => client.get(endpoint), { kind: "test" });
          this.redTests = redTestPairs(ops);
          this.errors.redTests = null;
          this.redTestsVia = "journal";
          this.redTestsAt = Date.now();
        } catch (journalErr) {
          this.errors.redTests = journalErr.message || String(journalErr);
        }
      }
    },

    async loadTerraformDrift() {
      try {
        const [run, stacks] = await Promise.all([
          client.get(API_ENDPOINTS.terraformDriftRun),
          client.get(API_ENDPOINTS.terraformDriftStacks),
        ]);
        this.driftRun = run;
        this.driftStacks = unwrapOperations(stacks).items;
        this.driftAvailable = true;
        this.errors.drift = null;
      } catch (err) {
        this.driftRun = null;
        this.driftStacks = [];
        this.driftAvailable = false;
        this.errors.drift =
          err.status === 404 || err.status === 501 ? null : err.message || String(err);
      }
    },

    async loadStats(days = this.statsDays, { silent = false } = {}) {
      this.loading.stats = !silent;
      this.errors.stats = null;
      this.statsDays = days;
      // Not statistics: each keeps its own loading state, so a slow one does not
      // hold the statistics page back.
      void this.loadCephClusters();
      void this.loadSecretKeys();
      try {
        const [activity, quality, inventory, totals] = await Promise.all([
          client.get(`${API_ENDPOINTS.statsActivity}?days=${days}&tz=${timezone()}`),
          client.get(`${API_ENDPOINTS.statsQuality}?days=${days}&tz=${timezone()}`),
          client.get(`${API_ENDPOINTS.statsInventory}?days=${days}&tz=${timezone()}`),
          finishTotals(days),
          // Carries its own error slot, so an API without the drift history
          // costs its section and nothing else on the page.
          this.loadDriftStats(days),
          this.loadDeliveryStats(days),
          this.loadStandStats(days),
        ]);
        this.activity = activity;
        this.quality = quality;
        this.inventory = inventory;
        this.finishTotals = totals;
        this.statsLoadedAt = Date.now();
      } catch (err) {
        if (!silent) this.errors.stats = err.message || String(err);
      } finally {
        this.loading.stats = false;
      }
    },

    /**
     * The nightly drift scan day by day, for the statistics page.
     *
     * Degrades like `loadTerraformDrift`: an API that predates the path
     * answers 404/501 and the section says there is no history, instead of
     * turning the whole statistics page into an error.
     */
    async loadDeliveryStats(days = this.statsDays) {
      try {
        this.delivery = await client.get(
          `${API_ENDPOINTS.statsDelivery}?days=${days}&tz=${timezone()}`
        );
        this.errors.delivery = null;
      } catch (err) {
        this.delivery = null;
        this.errors.delivery = err.status === 404 ? null : err.message || String(err);
      }
    },

    async loadDriftStats(days = this.statsDays) {
      try {
        this.driftDaily = await client.get(
          `${API_ENDPOINTS.statsDrift}?days=${days}&tz=${timezone()}`
        );
        this.errors.driftStats = null;
      } catch (err) {
        this.driftDaily = null;
        this.errors.driftStats =
          err.status === 404 || err.status === 501 ? null : err.message || String(err);
      }
    },

    /**
     * The disposable stands for the Stands tab.
     *
     * 404/501 means the API has no stands to report (older build, or
     * `API_STAND_ENVIRONMENTS` unset) and the tab is withdrawn; any other
     * failure is shown inside the tab, not over the page.
     */
    async loadStandStats(days = this.statsDays) {
      try {
        this.stands = await client.get(
          `${API_ENDPOINTS.statsStands}?days=${days}&tz=${timezone()}`
        );
        this.standStatsAvailable = true;
        this.errors.standStats = null;
      } catch (err) {
        this.stands = null;
        this.standStatsAvailable = !(err.status === 404 || err.status === 501);
        this.errors.standStats = this.standStatsAvailable ? err.message || String(err) : null;
      }
    },

    /**
     * Sidebar inventories. A failure leaves the section out instead of failing the
     * page: the catalog table exists only after arranger migration 22 and a sync.
     */
    async loadAnsibleInventories() {
      try {
        this.ansibleInventories = await client.get(API_ENDPOINTS.ansibleInventories);
      } catch {
        this.ansibleInventories = [];
      }
    },

    /**
     * Live Ceph clusters for the catalog tab. The catalog asks on open; the
     * statistics poll asks again later. A missing path costs this list only.
     */
    async loadCephClusters() {
      if (cephClustersInflight) return cephClustersInflight;
      const run = (async () => {
        try {
          this.cephClusters = (await client.get(API_ENDPOINTS.cephClusters)) || [];
          this.errors.cephClusters = null;
        } catch (err) {
          if (this.cephClusters == null) this.cephClusters = [];
          this.errors.cephClusters =
            err.status === 404 || err.status === 501 ? null : err.message || String(err);
        }
      })();
      cephClustersInflight = run;
      try {
        await run;
      } finally {
        if (cephClustersInflight === run) cephClustersInflight = null;
      }
    },

    /**
     * Everyone who ran something, for the Users rubric. The window is the
     * rubric's own (all time by default); a failure stays inside the rubric.
     */
    async loadUsers(days = this.usersDays) {
      this.usersDays = days;
      try {
        const answer = await client.get(
          `${API_ENDPOINTS.users}?${usersDaysParam(days)}tz=${timezone()}`
        );
        if (this.usersDays !== days) return;
        this.users = answer?.items || [];
        this.errors.users = null;
      } catch (err) {
        if (this.usersDays !== days) return;
        if (this.users == null) this.users = [];
        this.errors.users = err.message || String(err);
      }
    },

    /**
     * Secret names and key names for the tenant rows. Own error slot: an API
     * without the endpoint (404/501) costs the Secrets group and nothing else.
     */
    async loadSecretKeys() {
      try {
        this.secretKeys = await client.get(API_ENDPOINTS.secretKeys);
        this.errors.secretKeys = null;
        this.secretKeysLoaded = true;
      } catch (err) {
        const missing = err.status === 404 || err.status === 501;
        this.secretKeys = [];
        this.secretKeysLoaded = true;
        this.secretKeysAvailable = !missing;
        this.errors.secretKeys = missing ? null : err.message || String(err);
      }
    },

    /**
     * Fill k8s-state for every stand that has an index, so the sidebar can
     * match a service name before anyone expands that stand. No-op when the
     * pass already ran or is running.
     */
    ensureSnapshotPlacements() {
      if (this.snapshotPlacementsLoaded) return Promise.resolve();
      if (snapshotPlacementsInflight) return snapshotPlacementsInflight;
      snapshotPlacementsInflight = this.loadSnapshotPlacements({ silent: true }).finally(
        () => {
          snapshotPlacementsInflight = null;
        }
      );
      return snapshotPlacementsInflight;
    },

    /**
     * Stands whose snapshot still lists each service. One pass over every
     * index, not one scan per catalog row — that would be hundreds of S3 walks.
     */
    /**
     * One feed of recent image builds. The catalog list attaches each to the
     * services that own that image. A failure leaves the column empty.
     */
    async loadCatalogBuilds() {
      try {
        const body = await client.get(
          `${API_ENDPOINTS.operations}?kind=build&days=30&limit=500&tz=${timezone()}`
        );
        this.catalogBuilds = unwrapOperations(body).items;
      } catch {
        this.catalogBuilds = [];
      } finally {
        this.catalogBuildsLoaded = true;
      }
    },

    async loadSnapshotPlacements({ silent = false, force = false } = {}) {
      if (!this.snapshotsEnabled) {
        this.snapshotPlacementsLoaded = true;
        return;
      }
      this.loading.snapshotPlacements = true;
      if (!silent) this.errors.snapshotPlacements = null;
      try {
        const bulk = await fetchBulkSnapshots();
        const names = bulk ? bulkSnapshotNames(bulk) : await client.get(API_ENDPOINTS.k8sStateIndexes);
        const envNames = Array.isArray(names) ? names : [];
        const targets = force
          ? envNames
          : envNames.filter((name) => !Object.prototype.hasOwnProperty.call(this.k8sStateByEnv, name));
        if (bulk) {
          const merged = mergeBulkSnapshots(
            { indexes: this.k8sStateByEnv, errors: this.k8sStateErrors },
            bulk,
            targets,
            (name) => k8sStateInflight.has(name)
          );
          this.k8sStateByEnv = merged.indexes;
          this.k8sStateErrors = merged.errors;
        } else if (targets.length) {
          await runLimited(targets, SNAPSHOT_CONCURRENCY, (name) =>
            this.loadEnvironmentK8sState(name, { silent: true, force })
          );
        }
        if (force) {
          const listed = new Set(envNames);
          const dropped = Object.keys(this.k8sStateByEnv).filter((name) => !listed.has(name));
          if (dropped.length) {
            const indexes = { ...this.k8sStateByEnv };
            const errors = { ...this.k8sStateErrors };
            for (const name of dropped) {
              indexes[name] = null;
              errors[name] = "No cluster snapshot for this environment";
            }
            this.k8sStateByEnv = indexes;
            this.k8sStateErrors = errors;
          }
        }
        this.snapshotEnvCountByService = countSnapshotServices(this.liveK8sStateByEnv, envNames);
        this.snapshotPlacementsLoaded = true;
        this.errors.snapshotPlacements = null;
      } catch (err) {
        if (!silent) this.errors.snapshotPlacements = k8sStateErrorMessage(err);
      } finally {
        this.loading.snapshotPlacements = false;
      }
    },

    /**
     * Environment ops and k8s snapshot, only if this stand is not already in
     * memory. Switching services on the same stand must not wait on another
     * thousand-row operations download.
     */
    async ensureEnvironmentLoaded(envName, { silent = false, days = "all" } = {}) {
      if (!envName) return;
      if (
        Object.prototype.hasOwnProperty.call(this.opsByEnv, envName) &&
        this.opsByEnvDays[envName] === days &&
        Object.prototype.hasOwnProperty.call(this.k8sStateByEnv, envName)
      ) {
        return;
      }
      await this.loadEnvironment(envName, { silent, days });
    },

    /**
     * One page of this stand's operations. Type chips travel as `kind`, so a
     * Tests page is the test runs in the window, not whatever fit in the
     * newest 500 rows of every type.
     */
    async loadEnvironmentFeed({
      envName,
      days = DEFAULT_OPS_DAYS,
      kind = "all",
      status = "all",
      page = 1,
      silent = false,
    } = {}) {
      if (!envName) return;
      const requestId = ++environmentFeedId;
      const previous = this.envFeedQuery;
      const sameWindow =
        previous &&
        previous.envName === envName &&
        previous.days === days &&
        previous.kind === kind &&
        previous.status === status;
      this.envFeedQuery = { envName, days, kind, status, page };
      if (!sameWindow) {
        this.envFeed = [];
        this.envFeedTotal = null;
        this.envFeedEnv = envName;
      }
      try {
        const search = environmentOpsSearch({
          touching: envName,
          days,
          kind,
          status,
          tz: viewerTimezone(),
          limit: this.opsPageSize,
          offset: Math.max(0, page - 1) * this.opsPageSize,
        });
        const body = unwrapOperations(await client.get(`${API_ENDPOINTS.operations}?${search}`));
        if (requestId !== environmentFeedId) return;
        this.envFeed = body.items;
        this.envFeedTotal = body.total ?? body.items.length;
        this.envFeedEnv = envName;
      } catch (err) {
        if (requestId !== environmentFeedId || silent) return;
        this.errors.environment = err.message || String(err);
      }
    },

    async reloadEnvironmentFeed({ silent = true } = {}) {
      if (!this.envFeedQuery) return;
      return this.loadEnvironmentFeed({ ...this.envFeedQuery, silent });
    },

    async loadEnvironment(envName, { silent = false, days = DEFAULT_OPS_DAYS, ops: includeOps = true } = {}) {
      const requestId = ++environmentLoadId;
      this.loading.environment = !silent;
      this.errors.environment = null;
      if (!silent) this.errors.k8sState = null;
      try {
        const [services, ops] = await Promise.all([
          client.get(`${API_ENDPOINTS.services}?environment=${encodeURIComponent(envName)}`),
          includeOps
            ? client.get(
                `${API_ENDPOINTS.operations}?touching=${encodeURIComponent(envName)}&limit=1000&days=${opsDaysParam(days)}&tz=${timezone()}`
              )
            : Promise.resolve(null),
          this.loadEnvironmentK8sState(envName, { silent }),
        ]);
        if (requestId !== environmentLoadId) return;
        this.servicesByEnv = { ...this.servicesByEnv, [envName]: services };
        if (includeOps) {
          this.opsByEnv = {
            ...this.opsByEnv,
            [envName]: unwrapOperations(ops).items,
          };
          this.opsByEnvDays = { ...this.opsByEnvDays, [envName]: days };
        }
      } catch (err) {
        if (requestId !== environmentLoadId || silent) return;
        this.errors.environment = err.message || String(err);
      } finally {
        if (requestId === environmentLoadId) this.loading.environment = false;
      }
    },

    async loadEnvironmentK8sState(envName, { silent = false, force = false } = {}) {
      if (!this.snapshotsEnabled) return;
      const pending = k8sStateInflight.get(envName);
      if (pending && !force) {
        await pending;
      } else {
        if (pending) await pending;
        this.k8sStateLoading = { ...this.k8sStateLoading, [envName]: true };
        const run = (async () => {
          try {
            const index = await client.get(API_ENDPOINTS.environmentK8sState(envName));
            this.k8sStateByEnv = { ...this.k8sStateByEnv, [envName]: index };
            this.k8sStateErrors = { ...this.k8sStateErrors, [envName]: null };
          } catch (err) {
            if (err?.status === 501) this.snapshotsEnabled = false;
            const message = this.snapshotsEnabled ? k8sStateErrorMessage(err) : null;
            this.k8sStateByEnv = { ...this.k8sStateByEnv, [envName]: null };
            this.k8sStateErrors = { ...this.k8sStateErrors, [envName]: message };
          } finally {
            this.k8sStateLoading = { ...this.k8sStateLoading, [envName]: false };
            k8sStateInflight.delete(envName);
          }
        })();
        k8sStateInflight.set(envName, run);
        await run;
      }
      if (!silent) this.errors.k8sState = this.k8sStateErrors[envName] || null;
    },

    /** Sidebar expand: fetch once, do not clobber the environment page error. */
    async ensureEnvironmentK8sState(envName) {
      if (!envName) return;
      if (Object.prototype.hasOwnProperty.call(this.k8sStateByEnv, envName)) return;
      await this.loadEnvironmentK8sState(envName, { silent: true });
    },

    /**
     * Stands whose k8s snapshot still lists this service. Catalog mapping is
     * "may live here"; this list is "was last applied here".
     */
    async loadServiceSnapshotEnvs(serviceName, { silent = false } = {}) {
      if (!serviceName) return;
      const cached = Object.prototype.hasOwnProperty.call(
        this.deployedEnvsByService,
        serviceName
      );
      if (cached && !silent) return;
      const pending = deployedEnvsInflight.get(serviceName);
      if (pending) {
        await pending;
        return;
      }
      if (!silent && !cached) {
        this.deployedEnvsLoading = { ...this.deployedEnvsLoading, [serviceName]: true };
        this.deployedEnvsErrors = { ...this.deployedEnvsErrors, [serviceName]: null };
      }
      const run = (async () => {
        try {
          const names = await client.get(
            `${API_ENDPOINTS.k8sStateIndexes}?service=${encodeURIComponent(serviceName)}`
          );
          this.deployedEnvsByService = {
            ...this.deployedEnvsByService,
            [serviceName]: Array.isArray(names)
              ? names.slice().sort(naturalNameCompare)
              : [],
          };
          this.deployedEnvsErrors = { ...this.deployedEnvsErrors, [serviceName]: null };
        } catch (err) {
          if (!cached) {
            this.deployedEnvsByService = {
              ...this.deployedEnvsByService,
              [serviceName]: [],
            };
          }
          if (!silent) {
            this.deployedEnvsErrors = {
              ...this.deployedEnvsErrors,
              [serviceName]: k8sStateErrorMessage(err),
            };
          }
        } finally {
          this.deployedEnvsLoading = { ...this.deployedEnvsLoading, [serviceName]: false };
          deployedEnvsInflight.delete(serviceName);
        }
      })();
      deployedEnvsInflight.set(serviceName, run);
      await run;
    },

    async selectService(serviceName, { silent = false, days = DEFAULT_OPS_DAYS, serviceOn = null, status = "all" } = {}) {
      const requestId = ++serviceSelectId;
      this.loading.serviceDetail = !silent;
      this.errors.serviceDetail = null;
      // A poll must not close an operation the reader has open, or blank the
      // panels the reader is looking at.
      if (!silent) {
        this.operationDetail = null;
        this.serviceOperations = [];
        this.serviceBuilds = [];
      }

      const stillCurrent = () => requestId === serviceSelectId;

      try {
        // Catalog row first. A parallel operations or k8s-state scan on a
        // single API worker would hold this cheap request in a queue, so the
        // header of even a small service (arranger-view-api) sat for seconds.
        // A 404 here is "not in the catalog", not "nothing to show": the name
        // can still be on a cluster snapshot.
        let detail;
        try {
          detail = await client.get(API_ENDPOINTS.service(serviceName));
          if (!stillCurrent()) return;
          this.serviceCatalogMissing = false;
        } catch (err) {
          if (!stillCurrent()) return;
          if (err.status !== 404) throw err;
          detail = catalogStub(serviceName);
          this.serviceCatalogMissing = true;
        }
        this.serviceDetail = detail;
        this.loading.serviceDetail = false;

        // Snapshot list after the header paints, so Also deployed in is real
        // stands without stalling the description. Do not await on a click.
        const snapshot = this.loadServiceSnapshotEnvs(serviceName, { silent });
        const opsQuery = new URLSearchParams({
          service: serviceName,
          limit: "1000",
          days: opsDaysParam(days),
          tz: viewerTimezone(),
        });
        if (serviceOn) opsQuery.set("service_on", serviceOn);
        if (status && status !== "all") opsQuery.set("status", status);
        // The Builds card is a 30-day card whatever window the list is on.
        const buildsQuery = new URLSearchParams({
          service: serviceName,
          kind: "build",
          limit: "1000",
          days: String(SERVICE_BUILDS_DAYS),
          tz: viewerTimezone(),
        });
        const [ops, builds] = await Promise.all([
          client.get(`${API_ENDPOINTS.operations}?${opsQuery}`),
          client.get(`${API_ENDPOINTS.operations}?${buildsQuery}`),
        ]);
        if (!stillCurrent()) return;
        this.serviceOperations = unwrapOperations(ops).items;
        this.serviceBuilds = unwrapOperations(builds).items;
        if (silent) await snapshot;
      } catch (err) {
        if (!stillCurrent() || silent) return;
        this.errors.serviceDetail = err.message || String(err);
        if (this.serviceDetail?.name !== serviceName) this.serviceDetail = null;
      } finally {
        if (stillCurrent()) this.loading.serviceDetail = false;
      }
    },

    /**
     * Terraform runs for one stack in one tenant. The catalog row is already
     * on `terraformStacks`; this only loads the journal beside it.
     */
    async selectStack(tenant, stackId, { silent = false, days = DEFAULT_OPS_DAYS, scope = "mutating", status = "all" } = {}) {
      const requestId = ++stackSelectId;
      this.loading.stackDetail = !silent;
      this.errors.stackDetail = null;
      if (!silent) {
        this.operationDetail = null;
        this.stackOperations = [];
      }
      const stillCurrent = () => requestId === stackSelectId;
      try {
        const query = stackOperationsSearch({
          tenant,
          stack: stackId,
          days,
          scope,
          status,
          tz: viewerTimezone(),
        });
        const ops = await client.get(`${API_ENDPOINTS.operations}?${query}`);
        if (!stillCurrent()) return;
        this.stackOperations = unwrapOperations(ops).items;
      } catch (err) {
        if (!stillCurrent() || silent) return;
        this.errors.stackDetail = err.message || String(err);
      } finally {
        if (stillCurrent()) this.loading.stackDetail = false;
      }
    },

    /**
     * Terraform runs across one tenant's stacks. The stack rows are already on
     * `terraformStacks`; this only loads the journal beside them.
     */
    async selectStackTenant(tenant, { silent = false, days = DEFAULT_OPS_DAYS, status = "all" } = {}) {
      const requestId = ++stackTenantSelectId;
      this.loading.stackTenant = !silent;
      this.errors.stackTenant = null;
      if (!silent) {
        this.operationDetail = null;
        this.stackTenantOperations = [];
      }
      const stillCurrent = () => requestId === stackTenantSelectId;
      try {
        const query = stackTenantOperationsSearch({
          tenant,
          days: opsDaysParam(days),
          status,
          tz: viewerTimezone(),
        });
        const ops = await client.get(`${API_ENDPOINTS.operations}?${query}`);
        if (!stillCurrent()) return;
        this.stackTenantOperations = unwrapOperations(ops).items;
      } catch (err) {
        if (!stillCurrent() || silent) return;
        this.errors.stackTenant = err.message || String(err);
      } finally {
        if (stillCurrent()) this.loading.stackTenant = false;
      }
    },

    /**
     * Ansible runs that name one host. The host row is already on
     * `ansibleInventories`; this only loads the journal beside it. A group run is
     * the inventory's and is not here.
     */
    async selectAnsibleHost(inventory, host, { silent = false, days = DEFAULT_OPS_DAYS, status = "all" } = {}) {
      const requestId = ++ansibleHostSelectId;
      this.loading.ansibleHost = !silent;
      this.errors.ansibleHost = null;
      if (!silent) {
        this.operationDetail = null;
        this.ansibleHostOperations = [];
      }
      const stillCurrent = () => requestId === ansibleHostSelectId;
      try {
        const query = ansibleHostOperationsSearch({
          inventory,
          host,
          days: opsDaysParam(days),
          status,
          tz: viewerTimezone(),
        });
        const ops = await client.get(`${API_ENDPOINTS.operations}?${query}`);
        if (!stillCurrent()) return;
        this.ansibleHostOperations = unwrapOperations(ops).items;
      } catch (err) {
        if (!stillCurrent() || silent) return;
        this.errors.ansibleHost = err.message || String(err);
      } finally {
        if (stillCurrent()) this.loading.ansibleHost = false;
      }
    },

    /**
     * Ansible runs against one inventory, the runs limited to one of its nodes
     * included. The group row is already on `ansibleInventories`; this only loads
     * the journal beside it.
     */
    async selectAnsibleInventory(inventory, { silent = false, days = DEFAULT_OPS_DAYS, status = "all" } = {}) {
      const requestId = ++ansibleInventorySelectId;
      this.loading.ansibleInventory = !silent;
      this.errors.ansibleInventory = null;
      if (!silent) {
        this.operationDetail = null;
        this.ansibleInventoryOperations = [];
      }
      const stillCurrent = () => requestId === ansibleInventorySelectId;
      try {
        const query = ansibleInventoryOperationsSearch({
          inventory,
          days: opsDaysParam(days),
          status,
          tz: viewerTimezone(),
        });
        const ops = await client.get(`${API_ENDPOINTS.operations}?${query}`);
        if (!stillCurrent()) return;
        this.ansibleInventoryOperations = unwrapOperations(ops).items;
      } catch (err) {
        if (!stillCurrent() || silent) return;
        this.errors.ansibleInventory = err.message || String(err);
      } finally {
        if (stillCurrent()) this.loading.ansibleInventory = false;
      }
    },

    /**
     * One page of the feed, counted and filtered by the API.
     *
     * Every filter travels with the request, so the count under it is the
     * journal's count and not the size of whatever window the page happened to
     * download. `touching` is this environment. Terraform names a tenant, so
     * it is not part of that filter.
     */
    async loadOperationsPage({ silent = false } = {}) {
      this.loading.operations = !silent;
      this.errors.operations = null;
      const query = new URLSearchParams({
        limit: String(this.opsEffectivePageSize),
        offset: String(this.opsOffset),
      });
      if (this.opsEnvFilter) query.set("touching", this.opsEnvFilter);
      else if (this.opsTenantFilter) query.set("tenant", this.opsTenantFilter);
      if (this.opsStatusFilter !== "all") query.set("status", this.opsStatusFilter);
      const apiKind = this.opsKindFilter
        .split(",")
        .map((id) => API_KIND[id])
        .filter(Boolean)
        .join(",");
      if (apiKind) query.set("kind", apiKind);
      if (this.opsGroupsManualByIssue) query.set("group_by", "issue");
      if (this.opsStackFilter) query.set("stack", this.opsStackFilter);
      if (this.opsInventoryFilter) query.set("inventory", this.opsInventoryFilter);
      if (this.opsScopeFilter) query.set("scope", this.opsScopeFilter);
      if (this.opsChangedFilter) query.set("changed", this.opsChangedFilter);
      if (this.opsCommandFilter) query.set("command", this.opsCommandFilter);
      if (this.opsByFilter) query.set("by", this.opsByFilter);
      query.set("days", this.opsDaysFilter === "all" ? "all" : String(this.opsDaysFilter || DEFAULT_OPS_DAYS));
      query.set("tz", viewerTimezone());

      try {
        const page = unwrapOperations(
          await client.get(`${API_ENDPOINTS.operations}?${query}`)
        );
        this.opsPage = page.items;
        this.opsTotal = page.total || 0;
      } catch (err) {
        if (!silent) this.errors.operations = err.message || String(err);
      } finally {
        this.loading.operations = false;
      }
    },

    async refreshOperations() {
      return this.loadOperationsPage();
    },

    async loadAuditPage({ silent = false } = {}) {
      this.loading.audit = !silent;
      this.errors.audit = null;
      const query = new URLSearchParams({
        limit: String(this.auditPageSize),
        offset: String(this.auditOffset),
      });
      if (this.auditStatusFilter !== "all") query.set("status", this.auditStatusFilter);
      if (this.auditCommandFilter) query.set("command", this.auditCommandFilter);
      if (this.auditDaysFilter !== "all") query.set("days", String(this.auditDaysFilter));
      query.set("tz", viewerTimezone());
      try {
        const page = unwrapOperations(
          await client.get(`${API_ENDPOINTS.taskInvocations}?${query}`)
        );
        this.auditPage = page.items;
        this.auditTotal = page.total;
      } catch (err) {
        if (!silent) this.errors.audit = err.message || String(err);
      } finally {
        this.loading.audit = false;
      }
    },

    setAuditFilters({ status, command, days }) {
      if (status !== undefined) this.auditStatusFilter = status;
      if (command !== undefined) this.auditCommandFilter = command;
      if (days !== undefined) this.auditDaysFilter = days;
      this.auditOffset = 0;
    },

    setAuditOffset(offset) {
      this.auditOffset = Math.max(0, offset);
    },

    async loadOperationInvocation(invocationId) {
      if (!invocationId || this.operationInvocations[invocationId]) return;
      try {
        const row = await client.get(API_ENDPOINTS.taskInvocation(invocationId));
        this.operationInvocations = { ...this.operationInvocations, [invocationId]: row };
        this.operationInvocationErrors = { ...this.operationInvocationErrors, [invocationId]: null };
      } catch (err) {
        // 404: the run left no audit row, which is an answer, not a failure.
        const missing = err.status === 404;
        this.operationInvocations = missing
          ? { ...this.operationInvocations, [invocationId]: { error: null } }
          : this.operationInvocations;
        this.operationInvocationErrors = {
          ...this.operationInvocationErrors,
          [invocationId]: missing ? null : err.message || String(err),
        };
      }
    },

    async loadTrace(traceId) {
      if (!traceId || traceId in this.traces) return;
      try {
        const chain = await client.get(API_ENDPOINTS.trace(traceId));
        this.traces = { ...this.traces, [traceId]: chain };
        this.traceErrors = { ...this.traceErrors, [traceId]: null };
      } catch (err) {
        // 404: nothing carries the trace yet, which is an answer, not a failure.
        const missing = err.status === 404;
        this.traces = missing ? { ...this.traces, [traceId]: null } : this.traces;
        this.traceErrors = {
          ...this.traceErrors,
          [traceId]: missing ? null : err.message || String(err),
        };
      }
    },

    async loadAuditInvocation(invocationId) {
      if (!invocationId) {
        this.auditInvocation = null;
        this.errors.auditInvocation = null;
        return;
      }
      this.errors.auditInvocation = null;
      try {
        this.auditInvocation = await client.get(API_ENDPOINTS.taskInvocation(invocationId));
      } catch (err) {
        this.auditInvocation = null;
        if (err.status === 404) {
          this.errors.auditInvocation =
            "No audit row for this id. It may be from before the link existed.";
        } else {
          this.errors.auditInvocation =
            err.message || "Could not load that audit row — check your connection";
        }
      }
    },

    async loadTaskSchedules({ silent = false } = {}) {
      if (!silent) this.loading.taskSchedules = true;
      try {
        const page = unwrapOperations(await client.get(API_ENDPOINTS.controlPlaneSchedules));
        this.taskSchedules = page.items;
        this.errors.taskSchedules = null;
      } catch (err) {
        const message = err?.status === 501
          ? "Control-plane schedule monitoring is not configured"
          : err?.message || "Could not load schedules";
        this.errors.taskSchedules = this.taskSchedules.length
          ? `Schedule list is stale: ${message}`
          : message;
      } finally {
        this.loading.taskSchedules = false;
      }
    },

    async loadTaskMonitor({ silent = false } = {}) {
      const loadId = ++taskMonitorLoadId;
      const requestedOffset = this.taskOffset;
      const requestedStatus = this.taskStatusFilter;
      if (!silent) this.loading.taskRunner = true;
      const query = new URLSearchParams({
        status: requestedStatus,
        limit: String(this.taskPageSize),
        offset: String(requestedOffset),
      });
      try {
        const [healthResult, tasksResult] = await Promise.allSettled([
          client.get(API_ENDPOINTS.controlPlaneHealth),
          client.get(`${API_ENDPOINTS.controlPlaneTasks}?${query}`),
        ]);
        if (loadId !== taskMonitorLoadId) return;

        if (healthResult.status === "fulfilled") {
          this.controlPlaneHealth = healthResult.value;
          this.errors.taskRunnerHealth = null;
        } else {
          this.controlPlaneHealth = null;
          const err = healthResult.reason;
          this.errors.taskRunnerHealth =
            err?.status === 501
              ? "Control-plane monitoring is not configured"
              : err?.message || "Could not load control-plane health";
        }

        if (tasksResult.status === "rejected") {
          const err = tasksResult.reason;
          const message =
            err?.status === 501
              ? "Control-plane monitoring is not configured"
              : err?.message || "Could not load retained tasks";
          this.errors.taskRunnerTasks = this.taskPage.length
            ? `Task list is stale: ${message}`
            : message;
          return;
        }

        const page = unwrapOperations(tasksResult.value);
        const validOffset =
          typeof page.total === "number"
            ? validTaskOffset(page.total, this.taskPageSize, requestedOffset)
            : requestedOffset;
        if (validOffset !== requestedOffset) {
          this.taskOffset = validOffset;
          await this.loadTaskMonitor({ silent });
          return;
        }
        this.taskPage = page.items;
        this.taskTotal = page.total;
        this.errors.taskRunnerTasks = null;
      } finally {
        if (loadId === taskMonitorLoadId) this.loading.taskRunner = false;
      }
      if (this.linkedTask && !terminalTask(this.linkedTask.status)) {
        await this.loadLinkedTask(this.linkedTask.id);
      }
    },

    async loadLinkedTask(taskId) {
      if (!taskId) {
        this.linkedTask = null;
        this.errors.linkedTask = null;
        return;
      }
      this.errors.linkedTask = null;
      try {
        this.linkedTask = await client.get(API_ENDPOINTS.controlPlaneTask(taskId));
        this.errors.linkedTask = null;
      } catch (err) {
        if (this.linkedTask?.id !== taskId) this.linkedTask = null;
        this.errors.linkedTask = linkedTaskError(err);
      }
    },

    setTaskFilters({ status }) {
      if (status !== undefined) this.taskStatusFilter = status;
      this.taskOffset = 0;
    },

    setTaskOffset(offset) {
      this.taskOffset = Math.max(0, offset);
    },

    async loadTaskResult(taskId) {
      if (this.taskResults[taskId] || this.taskResultLoading[taskId]) return;
      this.taskResultLoading[taskId] = true;
      delete this.taskResultErrors[taskId];
      try {
        this.taskResults[taskId] = await client.get(
          API_ENDPOINTS.controlPlaneResult(taskId)
        );
      } catch (err) {
        this.taskResultErrors[taskId] =
          err.message || "Could not load the retained task result";
      } finally {
        this.taskResultLoading[taskId] = false;
      }
    },

    async openOperation(operationId) {
      this.loading.operations = true;
      try {
        this.operationDetail = await client.get(API_ENDPOINTS.operation(operationId));
      } catch (err) {
        this.errors.operations = err.message || String(err);
      } finally {
        this.loading.operations = false;
      }
    },

    closeOperation() {
      this.operationDetail = null;
    },

    /** `?op=` on Operations. Separate from the feed error, same as an audit id. */
    async loadFocusedOperation(operationId) {
      if (!operationId) {
        const previous = this.focusedOperation?.operation_id;
        this.focusedOperation = null;
        this.errors.focusedOperation = null;
        if (previous && this.operationDetail?.operation_id === previous) this.operationDetail = null;
        return;
      }
      this.errors.focusedOperation = null;
      try {
        const body = await client.get(API_ENDPOINTS.operation(operationId));
        this.focusedOperation = body;
        this.operationDetail = body;
      } catch (err) {
        this.focusedOperation = null;
        if (err.status === 404) {
          this.errors.focusedOperation = "No operation for this id.";
        } else {
          this.errors.focusedOperation =
            err.message || "Could not load that operation — check your connection";
        }
      }
    },

    setEnvScope(scope) {
      this.envScope = scope === "all" ? "all" : "deployed";
      if (this.envScope === "deployed") return this.ensureSnapshotPlacements();
      return undefined;
    },

    /** Environment rows count their operations over the tiles' window. */
    environmentsPath(days = this.pulseDays) {
      // The API clamps the window to its statistics maximum, so "all" asks for the longest.
      return `${API_ENDPOINTS.environments}?days=${days === "all" ? 90 : days}`;
    },

    async setPulseDays(days) {
      const window = days === "all" || [7, 30, 90].includes(days) ? days : 1;
      const daysChanged = window !== this.pulseDays;
      await Promise.all([
        this.loadPulse(window),
        daysChanged ? this.replacePulseEnvironments(window) : null,
      ]);
    },

    /** Environment rows carry the last operation inside the tiles' window. */
    async replacePulseEnvironments(window) {
      const request = ++pulseEnvironmentLoadId;
      const environments = await client.get(this.environmentsPath(window));
      if (request !== pulseEnvironmentLoadId) return;
      this.environments = environments;
    },

    /**
     * The names the **by** menu offers: everyone who ran something in the
     * journal's window. Cached per window; a failure leaves the menu empty
     * and the journal itself unaffected.
     */
    async loadOpsUsers() {
      const days = this.opsDaysFilter;
      if (this.opsUsers && this.opsUsersDays === days) return;
      try {
        const answer = await client.get(
          `${API_ENDPOINTS.users}?${usersDaysParam(days)}tz=${timezone()}`
        );
        if (this.opsDaysFilter !== days) return;
        // A name with only CLI runs has no journal row for `by` to find: the menu leaves it out.
        this.opsUsers = (answer?.items || []).filter((user) => user.operations > 0);
        this.opsUsersDays = days;
      } catch {
        if (this.opsDaysFilter === days && this.opsUsers == null) this.opsUsers = [];
      }
    },

    setOpsFilters({ tenant, environment, status, kind, stack, inventory, scope, changed, days, command, by }) {
      if (tenant !== undefined) this.opsTenantFilter = tenant;
      if (environment !== undefined) this.opsEnvFilter = environment;
      if (status !== undefined) this.opsStatusFilter = parseOpsStatusFilter(status);
      if (kind !== undefined) this.opsKindFilter = parseOpsKindFilter(kind);
      if (stack !== undefined) this.opsStackFilter = stack;
      if (inventory !== undefined) this.opsInventoryFilter = inventory;
      if (scope !== undefined) this.opsScopeFilter = parseOpsScopeFilter(scope);
      if (changed !== undefined) this.opsChangedFilter = parseOpsChangedFilter(changed);
      if (!changeFilterVisible(this.opsKindFilter, this.opsScopeFilter)) this.opsChangedFilter = "";
      if (days !== undefined) this.opsDaysFilter = days;
      if (command !== undefined) this.opsCommandFilter = command;
      if (by !== undefined) this.opsByFilter = by;
      if (!isExactOpsKind(this.opsKindFilter, "terraform")) this.opsStackFilter = "";
      if (!isExactOpsKind(this.opsKindFilter, "ansible")) this.opsInventoryFilter = "";
      this.opsOffset = 0;
    },

    setOpsOffset(offset) {
      this.opsOffset = Math.max(0, offset);
    },
  },
});
